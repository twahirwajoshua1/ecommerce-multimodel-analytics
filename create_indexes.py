import sys
import time
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

try:
    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
except ServerSelectionTimeoutError:
    print("ERROR: Could not connect to MongoDB at localhost:27017")
    print("Make sure the MongoDB Docker container is running and load_mongodb.py has been run.")
    sys.exit(1)

db = client["auca_ecommerce"]

# ============================================
# Which indexes, and why each one:
# ============================================
# products.product_id - the revenue-by-category aggregation pipeline (aggregations.py)
#   does a $lookup from transactions.items.product_id to products.product_id for
#   EVERY item in EVERY transaction. Without an index, MongoDB has to scan the
#   whole products collection for each one of those lookups.
print("Creating index: products.product_id ...")
db.products.create_index("product_id")

# products.category_id - supports grouping/filtering products by category directly
print("Creating index: products.category_id ...")
db.products.create_index("category_id")

# users.user_id - supports the update_one(...) calls in fix_tiers_v2.py that look
# up one specific user by user_id to update their tier
print("Creating index: users.user_id ...")
db.users.create_index("user_id")

# users.customer_tier - supports the tier-segmentation aggregation pipeline's
# $group by customer_tier (and any direct "find all high_value users" query)
print("Creating index: users.customer_tier ...")
db.users.create_index("customer_tier")

# transactions.user_id - supports "find all transactions for this user" queries
print("Creating index: transactions.user_id ...")
db.transactions.create_index("user_id")

print("\nAll indexes created.")

# ============================================
# Evidence the indexes are actually being used:
# run one real query with .explain() before/after is not needed since indexes
# are already created above - instead we show the winning query plan uses
# an IXSCAN (index scan) rather than a COLLSCAN (full collection scan).
# ============================================
print("\n=== Verifying with explain(): finding one user by user_id ===")
explain_result = db.users.find({"user_id": "user_001824"}).explain()
winning_plan = explain_result["queryPlanner"]["winningPlan"]
print("Winning plan stage:", winning_plan.get("stage"))
if "inputStage" in winning_plan:
    print("Input stage:", winning_plan["inputStage"].get("stage"))

print("\n(IXSCAN = used the index we just created. COLLSCAN = scanned every")
print("document instead - if you see that, something above didn't take effect.)")

print("\nAll indexes on each collection now:")
for collection_name in ["products", "users", "transactions"]:
    print(collection_name, ":", list(db[collection_name].index_information().keys()))
