from expense_class import Expense
import json
import os
import datetime

# ------------------------------
# Expense Manager Class
# ------------------------------
class ExpenseManager:
    def __init__(self, filename="expenses.json"):
        self.__filename = filename       # Encapsulation: private variable
        self.expenses = []               # List of Expense objects
        self.load_expenses()             # Load from file if exists

    # Instance method - add expense
    def add_expense(self, expense: Expense):
        if Expense.validate_amount(expense.amount):  # Use static method for validation
            self.expenses.append(expense)
            self.save_expenses()         # Keep file in sync
        else:
            print("Invalid expense amount. Must be > 0.")

    # Instance method - list all expenses
    def list_expenses(self):
        if not self.expenses:
            print("No expenses recorded.")
        for exp in self.expenses:
            print(exp)

    # Instance method - total expenses
    def total_expenses(self):
        return sum(exp.amount for exp in self.expenses)

    # Encapsulation: saving to JSON file
    def save_expenses(self):
         try:
            data = [exp.to_dict() for exp in self.expenses]
            with open(self.__filename, "w") as f:
                json.dump(data, f, indent=4)
            print(f"✅ Saved {len(self.expenses)} expenses to {self.__filename}")  # DEBUG
         except Exception as e:
            print("❌ Error while saving:", e)

    # Encapsulation: loading from JSON file
    def load_expenses(self):
     if os.path.exists(self.__filename):
        with open(self.__filename, "r") as f:
            try:
                data = json.load(f)
                for item in data:
                    exp = Expense(item["amount"], item["category"], item["description"])
                    # Restore original datetime from string
                    exp.date_of_spend = datetime.datetime.fromisoformat(item["date"])
                    self.expenses.append(exp)
            except (json.JSONDecodeError, KeyError, ValueError):
                print("Warning: Corrupted expenses.json detected. Starting fresh.")
                self.expenses = []
