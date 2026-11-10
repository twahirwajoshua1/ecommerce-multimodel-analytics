from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

# Step 1: Get every user who has at least 1 order, along with their order_count
users_with_orders = []
for user in db.users.find({}):
    order_count = user["purchase_summary"]["order_count"]
    users_with_orders.append((user["user_id"], order_count))

# Step 2: Sort this list by order_count, smallest to largest
users_with_orders.sort(key=lambda pair: pair[1])

# Step 3: Split into three equal-sized groups
total_users = len(users_with_orders)
one_third = total_users // 3

# Step 4: Go through the sorted list and assign a tier based on position
for position in range(total_users):
    user_id = users_with_orders[position][0]

    if position < one_third:
        new_tier = "inactive"
    elif position < one_third * 2:
        new_tier = "active"
    else:
        new_tier = "high_value"

    db.users.update_one(
        {"user_id": user_id},
        {"$set": {"customer_tier": new_tier}}
    )

print("Done updating tiers!")
print("inactive:", db.users.count_documents({"customer_tier": "inactive"}))
print("active:", db.users.count_documents({"customer_tier": "active"}))
print("high_value:", db.users.count_documents({"customer_tier": "high_value"}))
