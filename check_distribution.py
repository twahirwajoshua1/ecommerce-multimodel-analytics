from pymongo import MongoClient
from datetime import datetime

client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

days_list = []
order_count_list = []

for user in db.users.find({}):
    summary = user["purchase_summary"]
    if summary["order_count"] > 0:
        last_order = datetime.fromisoformat(summary["last_order_date"])
        days_since = (datetime.now() - last_order).days
        days_list.append(days_since)
        order_count_list.append(summary["order_count"])

days_list.sort()
order_count_list.sort()

print("days_since_last_order -> min:", days_list[0], " max:", days_list[-1])
print(days_list[0], days_list[250], days_list[500], days_list[750], days_list[-1])

print("\norder_count -> min:", order_count_list[0], " max:", order_count_list[-1])
print(order_count_list[0], order_count_list[250], order_count_list[500], order_count_list[750], order_count_list[-1])