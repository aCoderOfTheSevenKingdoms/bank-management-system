import json
import random
import string
from pathlib import Path

class Bank:
    database = 'data.json'
    data = {} # stores user accounts temporarily

    # data stored in json file loaded to local data list to keep them as a buffer for fast updations in data
    # the updations will be synced to the main json file. 
    try: 
        if Path(database).exists():
            with open(database) as fs:
                loaded = json.load(fs)
                data = {
                    acc["account_number"]: acc for acc in loaded.get("accounts", [])
                }
        else:
            print("Data file not found") 
    except Exception as err:
        print(f"Data loading error: {err}")        

    @staticmethod
    def _update():
        payload = {
            "accounts": list(Bank.data.values())
        }
        with open(Bank.database, 'w', encoding = 'utf-8') as fs:
            json.dump(payload, fs)

    @staticmethod
    def _generate_account_number():
        alphabets = random.choices(string.ascii_letters, k = 3) # three random alphabets
        nums = random.choices(string.digits, k = 3) # three random numbers
        special_chars = random.choices("!@#$%^&*", k = 1)
        id = alphabets + nums + special_chars
        random.shuffle(id) # returns a list
        return "".join(id)

    def create_account(self):
        info = {
            "name": input("Enter your name: "),
            "age": int(input("Enter your age: ")),
            "email": input("Enter your email: "),
            "pin": input("Enter your ATM pin: "),
            "account_number": Bank._generate_account_number(), # 7-digit account number automatically generated
            "balance": 0
        }

        if info.age < 18:
            print("Account creation is restricted due to your age")
        elif len(info.pin) != 4:
            print("Pin must be exactly 4 digits")
        else: 
            print("Account has been created successfully")
            for key, val in info.items():
                print(f"{key} : {val}")
            print("Please note your account number") 

            Bank.data[info.account_number] = info # data inserted to temporary data dictionary   
            Bank._update()  # sync to data.json file
    
    def deposit_money(self):        
        acc_number = input("Enter your account number: ")
        pin = input("Enter pin: ")
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == pin:
            amount = int(input("Enter the deposit amount: "))
            if amount > 10000 and amount < 0:
                print("Invalid amount. Amount must be between 0 to 10000")
            else:
                Bank.data[acc_number]['balance'] += amount
                Bank._update()
                total_balance = Bank.data[acc_number]['balance']
                print(f"Amount deposited successfully. Total Balance: {total_balance}")
        else:
            print("Account not found")    

    def withdraw_money(self):
        acc_number = input("Enter your account number: ")
        pin = input("Enter your pin: ")
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == pin:
            amount = int(input("Enter amount: "))
            if Bank.data[acc_number]['balance'] < amount:
                print("Insufficient Balance")
            else:
                Bank.data[acc_number]['balance'] -= amount
                Bank._update()
                total_balance = Bank.data[acc_number]['balance']
                print(f"Amount withdrawn successfully. Balance left: {total_balance}")    
        else:
            print("Account not found")

    def show_kyc_details(self):
        acc_number = input("Enter your account number: ")
        pin = input("Enter your pin: ")      
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == pin:
            account_details = Bank.data[acc_number]
            print("Your account details are here: ")
            for key, val in account_details.items():
                print(f"{key}: {val}")
        else: 
            print("Account not found")   

    def update_kyc_details(self):
        # Only name and email can be updated
        acc_number = input("Enter your account number: ")
        pin = input("Enter your pin: ")     
        updatable_fields = ['name', 'email'] 
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == pin:
            print(f"You can only change these details: {", ".join(updatable_fields)}")
            print("Fill in the details for updation: ")
            new_data = Bank.data[acc_number].copy()
            for field in updatable_fields:
                if field in Bank.data[acc_number]:
                   text_input = input(f"Enter your {field}: ")
                   if len(text_input) > 0:
                       new_data[field] = text_input
            Bank.data[acc_number] = new_data
            Bank._update()       
            print(f"Details updated successfully: {Bank.data[acc_number]}")
        else:
            print("Account not found")  

    def reset_pin(self):
        acc_number = input("Enter account number: ")
        old_pin = input("Enter your old pin: ")
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == old_pin:
            new_pin = input("Enter new pin: ")
            Bank.data[acc_number]['pin'] = new_pin
            Bank._update()
            print("Pin reset successful")
        else:
            print("Account not found or wrong pin entered")  

    def close_account(self):
        acc_number = input("Enter account number: ")
        pin = input("Enter your pin: ")
        if acc_number in Bank.data and Bank.data[acc_number]['pin'] == pin:
            confirm = input("Press y if you actually want to delete your account or press n: ")
            if confirm in ('n', 'N'):
                pass
            elif confirm in ('y','Y'):
                del Bank.data[acc_number]  
                Bank._update()
                print("Account deleted successfully")
            else:
                pass             
        else:
            print("Account not found")    

user = Bank()

print("Press 1 for creating an account")
print("Press 2 to deposit money into your savings account")
print("Press 3 for withdrawing the money")
print("Press 4 for showing KYC details")
print("Press 5 for updating the details")
print("Press 6 for resetting your pin")
print("Press 7 for closing your account")

user_response = int(input("Your response: "))

match user_response:
    case 1:
        user.create_account()
    case 2:
        user.deposit_money()    
    case 3:
        user.withdraw_money()    
    case 4:
        user.show_kyc_details()    
    case 5: 
        user.update_kyc_details()   
    case 6:
        user.reset_pin()     
    case 7:
        user.close_account()    
    case _:
        print("Invalid Input")    