from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

# Find one user who actually has some orders (not a brand new user with zero)
one_user = db.users.find_one({"customer_tier": {"$ne": "new"}})
print(one_user)

# Count how many users fall into each tier
print("\nTier breakdown:")
for tier in ["new", "active", "high_value", "at_risk"]:
    count = db.users.count_documents({"customer_tier": tier})
    print(tier, ":", count)