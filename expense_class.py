import datetime

class Expense:

    currency = "INR"

    def __init__(self, amount, category, description) -> None:
        self.amount =  amount
        self.category = category
        self.description = description
        self.date_of_spend = datetime.datetime.now()

    def to_dict(self):
        return {
            "amount" : self.amount,
            "category" : self.category,
            "description" : self.description,
            "date": self.date_of_spend.isoformat()
        }
    def __str__(self):
        return f"{self.amount} {self.currency} for the category {self.category} is added at {self.date_of_spend}"

    @staticmethod
    def validate_amount(amount):
        return amount > 0
    
    @classmethod
    def currency_update(cls,new_currency):
        cls.currency = new_currency

