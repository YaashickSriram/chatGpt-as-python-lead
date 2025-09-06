import json
import os
import datetime

filePath = "data.json"

############# Function to add the expense ###################

def addExpenses():
    try:
        # Take user input
        user_data_amnt = float(input("Enter the amount : "))
        user_data_ctgry = input("Enter the category : ")
        user_data_description = input("Enter the category description : ")
        user_data_date_time = datetime.datetime.now().strftime("%H:%M:%S %d-%m-%Y")

        # Load existing data if available
        data = []
        if os.path.exists(filePath):
            with open(filePath, "r") as file:
                try:
                    content = file.read().strip()
                    if content:  # File not empty
                        data = json.loads(content)
                except json.JSONDecodeError:
                    data = []  # Reset if file is corrupted

        # Generate sequential id
        def get_max_id():
            if not data:
                return 1
            else:
                max_id = max(exp["id"] for exp in data)
                return max_id + 1

        # Create expense entry
        user_data_dict = {
            "id": get_max_id(),
            "amount": user_data_amnt,
            "category": user_data_ctgry,
            "description": user_data_description,
            "date&time" : user_data_date_time
        }

        # Append and save
        data.append(user_data_dict)
        with open(filePath, "w") as file:
            json.dump(data, file, indent=4, default= str)

        print(f"Expense added successfully! (id={user_data_dict['id']})")

    except Exception as e:
        print("Error:", e)

########### Function to view the expenses ##############

def viewExpense():
    try:
        if os.path.exists(filePath):
            with open(filePath, "r") as view_expense:
                content = view_expense.read().strip()
                if content:
                    data = json.loads(content)
                    for exp in data:
                     print(f"ID: {exp['id']}, Amount: {exp['amount']}, Category: {exp['category']}, Description: {exp['description']}")
                else:
                    print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
                    return addExpenses()
        else:
            print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
            return addExpenses()
    except Exception as e:
        return e
            

########### Function to edit the expenses #############


def editExpense():
    try:
        if os.path.exists(filePath):
            with open(filePath, "r") as view_expense:
                content = view_expense.read().strip()
                if content:
                    viewExpense()
                    ask_id = int(input("Enter the ID of the expense to edit : "))
                else:
                    print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
                    return addExpenses()
        else:
            print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
            return addExpenses()
        print("\n")

        with open(filePath, "r") as read_expense:
          data = json.load(read_expense)

        for exp in data:
            if exp["id"] == ask_id:

                choice_of_modification = input("Select the data you need to modify - Amount, Category, Description : ")

                if(choice_of_modification == "Amount"):
                    updated_amount = float(input("Enter the amount to be updated : "))
                    exp['amount'] = updated_amount

                    with open(filePath, "w") as update_amount:
                        json.dump(data, update_amount, indent=4)

                    print(f"Amount {updated_amount} is updated to the expense with ID {ask_id}")
                
                if(choice_of_modification == "Category"):
                    updated_category = input("Enter the category to be updated : ")
                    exp['category'] = updated_category

                    with open(filePath, "w") as update_category:
                        json.dump(data, update_category, indent=4)

                    print(f"Category ' {updated_category} ' is updated to the expense with ID {ask_id}")
                
                if(choice_of_modification == "Description"):
                    updated_description = input("Enter the description to be updated : ")
                    exp['description'] = updated_description

                    with open(filePath, "w") as update_descr:
                        json.dump(data, update_descr, indent=4)

                    print(f"Description '{updated_description}' is updated to the expense with ID {ask_id}")

    except Exception as e:
        print("Error : ", e)

def deleteExpense():
     try:
        if os.path.exists(filePath):
            with open(filePath, "r") as view_expense:
                content = view_expense.read().strip()
                if content:
                    viewExpense()
                    ask_id = int(input("Enter the ID of the expense to edit : "))
                else:
                    print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
                    return addExpenses()
        else:
            print("The expenses sheet is empty.... Please add atleast one expense to proceed :")
            return addExpenses()
     except Exception as e:
        print("Error : ", e)

        print("\n")

        ask_id = int(input("Enter the expense id you need to delete : "))

        with open (filePath, "r") as delete_expense:
         data = json.load(delete_expense)
        try:
            for exp in data:
                if ask_id == exp['id']:
                    data.remove(exp)
                    # if ask_id != max(exp['id']):
                    #  data.insert(ask_id, f"The expense with {ask_id} is removed")
        except Exception as e:
            print("Error deleting the entry : ",e )

     with open (filePath, "w") as update_deletion:
        json.dump(data, update_deletion, indent=4)

        print(f"The expense entry of id : {ask_id} has been removed successfully.")