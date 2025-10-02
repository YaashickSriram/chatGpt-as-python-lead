from expense_class import Expense
from expense_manager import ExpenseManager

def print_menu():
    print("\n===== Expense Manager =====")
    print("1. Add Expense")
    print("2. List Expenses")
    print("3. Show Total Expenses")
    print("4. Change Currency")
    print("5. Exit")
    print("===========================")

def main():
    manager = ExpenseManager()

    while True:
        print_menu()
        choice = input("Enter your choice: ")

        if choice == "1":
            # Add Expense
            description = input("Enter description: ")
            amount = float(input("Enter amount: "))
            category = input("Enter category: ")
            exp = Expense(amount, category, description)
            manager.add_expense(exp)
            print("Expense added successfully!")

        elif choice == "2":
            # List Expenses
            print("\nAll Expenses:")
            manager.list_expenses()

        elif choice == "3":
            # Show Total
            total = manager.total_expenses()
            print(f"\nTotal Spent: {total} {Expense.currency}")

        elif choice == "4":
            # Change currency
            new_currency = input("Enter new currency (e.g., USD, INR): ")
            Expense.currency_update(new_currency)
            print(f"Currency changed to {new_currency}")

        elif choice == "5":
            print("Exiting... Goodbye!")
            break

        else:
            print("Invalid choice, please try again.")

if __name__ == "__main__":
    main()
