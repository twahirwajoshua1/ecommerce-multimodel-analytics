import json
from pymongo import MongoClient

# ============================================
# STEP 1: Load ALL users and ALL transactions (the full population, not just our sample)
# ============================================
with open("users.json", "r") as f:
    all_users = json.load(f)

with open("transactions.json", "r") as f:
    all_transactions = json.load(f)

print("Full population:", len(all_users), "users,", len(all_transactions), "transactions")

# ============================================
# STEP 2: Compute order_count and total_spent for EVERY user (all 10,000)
# ============================================
summary_by_user = {}

for txn in all_transactions:
    user_id = txn["user_id"]
    if user_id not in summary_by_user:
        summary_by_user[user_id] = {"total_spent": 0, "order_count": 0}
    summary_by_user[user_id]["total_spent"] += txn["total"]
    summary_by_user[user_id]["order_count"] += 1

# ============================================
# STEP 3: Check correlation between order_count (Frequency) and total_spent (Monetary)
# If they're highly correlated, using Frequency alone (as we did) is a reasonable
# simplification. If not, we'd be missing real signal by ignoring Monetary.
# ============================================
order_counts = []
total_spents = []
for user_id in summary_by_user:
    order_counts.append(summary_by_user[user_id]["order_count"])
    total_spents.append(summary_by_user[user_id]["total_spent"])

n = len(order_counts)
mean_f = sum(order_counts) / n
mean_m = sum(total_spents) / n

covariance = 0
var_f = 0
var_m = 0
for i in range(n):
    diff_f = order_counts[i] - mean_f
    diff_m = total_spents[i] - mean_m
    covariance += diff_f * diff_m
    var_f += diff_f * diff_f
    var_m += diff_m * diff_m

correlation = covariance / ((var_f ** 0.5) * (var_m ** 0.5))
print("\nCorrelation between order_count (Frequency) and total_spent (Monetary):", round(correlation, 3))
print("(Close to 1.0 means they move together almost identically - using Frequency alone is justified)")

# ============================================
# STEP 4: Find the TRUE population-wide tertile boundary VALUES
# (based on all 10,000 users, not just our 1,000-user sample)
# ============================================
sorted_counts = sorted(order_counts)
one_third_index = len(sorted_counts) // 3
two_third_index = (len(sorted_counts) // 3) * 2

lower_boundary = sorted_counts[one_third_index]
upper_boundary = sorted_counts[two_third_index]

print("\nPopulation-wide tertile boundaries for order_count:")
print("inactive:   order_count <", lower_boundary)
print("active:     order_count between", lower_boundary, "and", upper_boundary)
print("high_value: order_count >=", upper_boundary)

# ============================================
# STEP 5: Re-classify our 1,000 sampled users in MongoDB using these TRUE boundaries
# ============================================
client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

updated_count = 0
for user in db.users.find({}):
    user_id = user["user_id"]
    order_count = summary_by_user[user_id]["order_count"]

    if order_count < lower_boundary:
        new_tier = "inactive"
    elif order_count < upper_boundary:
        new_tier = "active"
    else:
        new_tier = "high_value"

    db.users.update_one({"user_id": user_id}, {"$set": {"customer_tier": new_tier}})
    updated_count += 1

print("\nUpdated", updated_count, "sampled users with population-correct tiers")
print("inactive:", db.users.count_documents({"customer_tier": "inactive"}))
print("active:", db.users.count_documents({"customer_tier": "active"}))
print("high_value:", db.users.count_documents({"customer_tier": "high_value"}))
