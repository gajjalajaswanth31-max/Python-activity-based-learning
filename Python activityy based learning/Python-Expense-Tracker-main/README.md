# Python Expense Tracker

A beginner-friendly command-line expense tracker. It uses only Python's standard library and stores data in a local JSON file.

## Requirements

- Python 3.10 or newer

## Run it

From this folder, add an expense:

```powershell
python expense_tracker.py add --amount 12.50 --category Food --description "Lunch"
```

List expenses and show the total by category:

```powershell
python expense_tracker.py list
python expense_tracker.py summary
```

Filter by month, or delete an expense using the ID shown by `list`:

```powershell
python expense_tracker.py list --month 2026-11
python expense_tracker.py summary --month 2026-11
python expense_tracker.py delete 1234abcd
```

The default data file is `~/.python-expense-tracker/expenses.json`. To use another file, set `EXPENSE_TRACKER_DATA` or pass `--data-file PATH` before the command:

```powershell
python expense_tracker.py --data-file .\my-expenses.json add --amount 4.25 --category Travel --description "Bus fare"
```

## Run tests

```powershell
python -m unittest discover -s tests -v
```

This is a local demo tool; it does not connect to a bank or upload expense data.
