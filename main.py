from expense_manager import addExpenses
from expense_manager import viewExpense
from expense_manager import editExpense
from expense_manager import deleteExpense

def main():
    while True:
        print("\n--- Expense Tracker ---")
        print("1. Add Expense")
        print("2. View Expense")
        print("3. Edit Expense")
        print("4. Delete Expense")
        print("5. Quit")

        choice = input("Enter your choice : ")
        if choice == "1":
            addExpenses()
        elif choice == "2":
            viewExpense()
        elif choice == "3":
            editExpense()
        elif choice == '4':
            deleteExpense()
        elif choice == "5":
            break
        else:
            print("Invalid choice try again...")

if __name__ == "__main__":
    main()