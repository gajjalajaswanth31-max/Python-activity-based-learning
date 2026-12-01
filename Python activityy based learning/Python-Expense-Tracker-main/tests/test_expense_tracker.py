import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from expense_tracker import (
    Expense,
    ExpenseError,
    filter_expenses,
    load_expenses,
    parse_amount,
    save_expenses,
    summarize_expenses,
    validate_month,
)


class ExpenseTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temporary_directory.name) / "expenses.json"

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_expenses_are_saved_and_loaded_with_decimal_amounts(self) -> None:
        expense = Expense.create("12.345", "Food", "Lunch", "2026-11-24")

        save_expenses(self.data_file, [expense])

        loaded = load_expenses(self.data_file)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].amount, "12.35")
        self.assertEqual(loaded[0].date, "2026-11-24")

    def test_month_filter_and_category_summary(self) -> None:
        expenses = [
            Expense.create("12.50", "Food", "Lunch", "2026-11-24"),
            Expense.create("8.25", "Travel", "Bus", "2026-11-05"),
            Expense.create("20.00", "Food", "Groceries", "2026-10-30"),
        ]

        november = filter_expenses(expenses, "2026-11")
        total, by_category = summarize_expenses(november)

        self.assertEqual(len(november), 2)
        self.assertEqual(total, Decimal("20.75"))
        self.assertEqual(by_category["Food"], Decimal("12.50"))
        self.assertEqual(by_category["Travel"], Decimal("8.25"))

    def test_rejects_non_positive_or_invalid_amounts(self) -> None:
        for value in ("0", "-2", "not-a-number", "NaN", "Infinity"):
            with self.subTest(value=value), self.assertRaises(ExpenseError):
                parse_amount(value)

    def test_rejects_invalid_month_and_corrupt_saved_data(self) -> None:
        with self.assertRaises(ExpenseError):
            validate_month("2026-13")

        self.data_file.write_text("{not json}", encoding="utf-8")
        with self.assertRaises(ExpenseError):
            load_expenses(self.data_file)


if __name__ == "__main__":
    unittest.main()
