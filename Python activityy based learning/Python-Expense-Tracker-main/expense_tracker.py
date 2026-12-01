"""A small, local-first command-line expense tracker."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Sequence


CENT = Decimal("0.01")
DEFAULT_DATA_FILE = Path.home() / ".python-expense-tracker" / "expenses.json"


class ExpenseError(ValueError):
    """Raised when an expense or saved data is invalid."""


@dataclass(frozen=True)
class Expense:
    id: str
    date: str
    amount: str
    category: str
    description: str

    @classmethod
    def create(
        cls, amount: str, category: str, description: str, expense_date: str | None = None
    ) -> Expense:
        parsed_amount = parse_amount(amount)
        parsed_date = parse_date(expense_date or date.today().isoformat())
        clean_category = category.strip()
        clean_description = description.strip()
        if not clean_category:
            raise ExpenseError("Category cannot be empty.")
        if not clean_description:
            raise ExpenseError("Description cannot be empty.")

        return cls(
            id=uuid.uuid4().hex[:8],
            date=parsed_date.isoformat(),
            amount=f"{parsed_amount:.2f}",
            category=clean_category,
            description=clean_description,
        )

    @classmethod
    def from_record(cls, record: object) -> Expense:
        if not isinstance(record, dict):
            raise ExpenseError("Saved expense data must contain JSON objects.")
        try:
            expense = cls(
                id=str(record["id"]),
                date=parse_date(str(record["date"])).isoformat(),
                amount=f"{parse_amount(str(record['amount'])):.2f}",
                category=str(record["category"]).strip(),
                description=str(record["description"]).strip(),
            )
        except KeyError as exc:
            raise ExpenseError(f"Saved expense is missing the {exc.args[0]!r} field.") from exc

        if not expense.category or not expense.description:
            raise ExpenseError("Saved expenses need a category and description.")
        return expense


def parse_amount(value: str) -> Decimal:
    try:
        amount = Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ExpenseError("Amount must be a valid number, such as 12.50.") from None
    if not amount.is_finite() or amount <= 0:
        raise ExpenseError("Amount must be greater than zero.")
    return amount


def parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ExpenseError("Date must use YYYY-MM-DD format and be a real date.") from None


def validate_month(value: str | None) -> str | None:
    if value is None:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}", value):
        raise ExpenseError("Month must use YYYY-MM format, such as 2026-11.")
    try:
        datetime.strptime(value, "%Y-%m")
    except ValueError:
        raise ExpenseError("Month must be a real calendar month.") from None
    return value


def load_expenses(path: Path) -> list[Expense]:
    try:
        raw_data = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise ExpenseError(f"Could not read {path}: {exc}") from exc

    try:
        records = json.loads(raw_data)
    except json.JSONDecodeError as exc:
        raise ExpenseError(f"Saved expense data is not valid JSON: {exc.msg}.") from exc
    if not isinstance(records, list):
        raise ExpenseError("Saved expense data must be a JSON list.")
    return [Expense.from_record(record) for record in records]


def save_expenses(path: Path, expenses: list[Expense]) -> None:
    temporary_path: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump([asdict(expense) for expense in expenses], temporary_file, indent=2)
            temporary_file.write("\n")
        os.replace(temporary_path, path)
    except OSError as exc:
        raise ExpenseError(f"Could not save expenses to {path}: {exc}") from exc
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def filter_expenses(expenses: list[Expense], month: str | None = None) -> list[Expense]:
    selected_month = validate_month(month)
    if selected_month is None:
        return sorted(expenses, key=lambda expense: (expense.date, expense.id), reverse=True)
    return sorted(
        (expense for expense in expenses if expense.date.startswith(selected_month)),
        key=lambda expense: (expense.date, expense.id),
        reverse=True,
    )


def summarize_expenses(expenses: list[Expense]) -> tuple[Decimal, dict[str, Decimal]]:
    by_category: dict[str, Decimal] = {}
    for expense in expenses:
        category = expense.category
        by_category[category] = by_category.get(category, Decimal("0.00")) + Decimal(
            expense.amount
        )
    total = sum(by_category.values(), Decimal("0.00"))
    return total, by_category


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Track your expenses locally from the command line."
    )
    parser.add_argument(
        "--data-file",
        type=Path,
        default=Path(os.environ.get("EXPENSE_TRACKER_DATA", DEFAULT_DATA_FILE)),
        help="JSON file for expenses (default: ~/.python-expense-tracker/expenses.json).",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add_command = commands.add_parser("add", help="Record a new expense.")
    add_command.add_argument("--amount", required=True, help="Positive amount, for example 12.50.")
    add_command.add_argument("--category", required=True, help="Expense category.")
    add_command.add_argument("--description", required=True, help="Short description.")
    add_command.add_argument("--date", dest="expense_date", help="Date in YYYY-MM-DD format.")

    list_command = commands.add_parser("list", help="List saved expenses.")
    list_command.add_argument("--month", help="Only show expenses in YYYY-MM format.")

    summary_command = commands.add_parser("summary", help="Show totals by category.")
    summary_command.add_argument("--month", help="Only summarize expenses in YYYY-MM format.")

    delete_command = commands.add_parser("delete", help="Delete an expense by its ID.")
    delete_command.add_argument("id", help="The 8-character expense ID shown by list.")
    return parser


def print_expenses(expenses: list[Expense]) -> None:
    if not expenses:
        print("No expenses found.")
        return

    print(f"{'ID':8}  {'DATE':10}  {'AMOUNT':>10}  {'CATEGORY':16}  DESCRIPTION")
    print("-" * 74)
    for expense in expenses:
        print(
            f"{expense.id:8}  {expense.date:10}  {expense.amount:>10}  "
            f"{expense.category[:16]:16}  {expense.description}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = create_parser()
    arguments = parser.parse_args(argv)
    data_file = arguments.data_file.expanduser()

    try:
        expenses = load_expenses(data_file)
        if arguments.command == "add":
            expense = Expense.create(
                arguments.amount,
                arguments.category,
                arguments.description,
                arguments.expense_date,
            )
            expenses.append(expense)
            save_expenses(data_file, expenses)
            print(f"Added {expense.amount} for {expense.description} (ID: {expense.id}).")
        elif arguments.command == "list":
            print_expenses(filter_expenses(expenses, arguments.month))
        elif arguments.command == "summary":
            selected = filter_expenses(expenses, arguments.month)
            total, by_category = summarize_expenses(selected)
            if not selected:
                print("No expenses found.")
            else:
                title = f"Expense summary ({arguments.month})" if arguments.month else "Expense summary"
                print(title)
                for category, amount in sorted(by_category.items()):
                    print(f"  {category}: {amount:.2f}")
                print(f"  Total: {total:.2f}")
        elif arguments.command == "delete":
            remaining = [expense for expense in expenses if expense.id != arguments.id]
            if len(remaining) == len(expenses):
                raise ExpenseError(f"No expense found with ID {arguments.id!r}.")
            save_expenses(data_file, remaining)
            print(f"Deleted expense {arguments.id}.")
    except ExpenseError as exc:
        parser.error(str(exc))

    return 0


if __name__ == "__main__":
    sys.exit(main())
