from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

print("Connected! Databases available:", client.list_database_names())