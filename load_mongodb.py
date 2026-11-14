import json
import random
import sys
from datetime import datetime
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

random.seed(42)  # makes our random sample repeatable every time we run this

# ============================================
# STEP 1: Load the small files completely
# ============================================
try:
    with open("data/categories.json", "r") as f:
        categories = json.load(f)

    with open("data/products.json", "r") as f:
        products = json.load(f)

    with open("data/users.json", "r") as f:
        all_users = json.load(f)
except FileNotFoundError as e:
    print("ERROR: Could not find a required data file:", e.filename)
    print("Make sure you've run real_generator.py first, and that you're")
    print("running this script from inside the final_exam folder.")
    sys.exit(1)

print("Loaded", len(categories), "categories")
print("Loaded", len(products), "products")
print("Loaded", len(all_users), "users")


# ============================================
# STEP 2: Pick 1000 random users as our "representative subset"
# ============================================
sampled_users = random.sample(all_users, 1000)
print("Sampled", len(sampled_users), "users")

# Build a simple set of just the sampled users' IDs.
# A set works like a list, but checking "is this ID in here?" is much faster,
# which matters because we're about to check it 500,000 times (once per transaction).
sampled_user_ids = set()
for user in sampled_users:
    sampled_user_ids.add(user["user_id"])


# ============================================
# STEP 3: Load transactions, keep only ones for our sampled users
# ============================================
try:
    with open("data/transactions.json", "r") as f:
        all_transactions = json.load(f)
except FileNotFoundError:
    print("ERROR: Could not find transactions.json")
    print("Make sure you've run real_generator.py first to create it.")
    sys.exit(1)

print("Loaded", len(all_transactions), "total transactions")

sampled_transactions = []
for txn in all_transactions:
    if txn["user_id"] in sampled_user_ids:
        sampled_transactions.append(txn)

print("Kept", len(sampled_transactions), "transactions for our sampled users")


# ============================================
# STEP 4: Calculate each user's purchase summary
# (total spent, how many orders, date of their last order)
# ============================================
summary_by_user = {}  # will look like: { "user_000042": {total_spent, order_count, last_order_date} }

for txn in sampled_transactions:
    user_id = txn["user_id"]

    # If we haven't seen this user before, create their starting record
    if user_id not in summary_by_user:
        summary_by_user[user_id] = {
            "total_spent": 0,
            "order_count": 0,
            "last_order_date": None
        }

    # Add this transaction's amount to their running total
    summary_by_user[user_id]["total_spent"] += txn["total"]
    summary_by_user[user_id]["order_count"] += 1

    # Update their "last order date" if this transaction is more recent
    current_last_date = summary_by_user[user_id]["last_order_date"]
    if current_last_date is None or txn["timestamp"] > current_last_date:
        summary_by_user[user_id]["last_order_date"] = txn["timestamp"]


# ============================================
# STEP 5: A function that decides a user's tier from their summary
#
# NOTE: this is a PROVISIONAL, placeholder tier assignment, based only on this
# script's 1,000-user sample (recency + order count -> new/at_risk/active/high_value).
# It is NOT the tier model used anywhere else in this project. Run fix_tiers_v2.py
# right after this script: it recomputes tiers from the full 10,000-user population
# using percentile boundaries on order_count, and overwrites customer_tier for every
# sampled user with one of exactly three labels: inactive / active / high_value.
# Those three labels - and only those - are what every later script, the Spark
# integration, and the report actually use. If you query MongoDB after running
# load_mongodb.py but BEFORE fix_tiers_v2.py, you may see "new" or "at_risk" values
# here; that is expected and is corrected by the very next step in the pipeline.
# ============================================
def determine_tier(summary):
    if summary["order_count"] == 0:
        return "new"

    last_order_date = datetime.fromisoformat(summary["last_order_date"])
    days_since_last_order = (datetime.now() - last_order_date).days

    if days_since_last_order > 90:
        return "at_risk"
    elif summary["order_count"] >= 3 and days_since_last_order <= 30:
        return "high_value"
    else:
        return "active"


# ============================================
# STEP 6: Attach the summary + tier onto each sampled user
# ============================================
for user in sampled_users:
    user_id = user["user_id"]

    if user_id in summary_by_user:
        summary = summary_by_user[user_id]
    else:
        # This user has zero transactions
        summary = {"total_spent": 0, "order_count": 0, "last_order_date": None}

    user["purchase_summary"] = summary
    user["customer_tier"] = determine_tier(summary)


# ============================================
# STEP 7: Add a category_name onto each product
# ============================================
category_names = {}  # will look like: { "cat_007": "Johnson-Williams" }
for cat in categories:
    category_names[cat["category_id"]] = cat["name"]

for product in products:
    cat_id = product["category_id"]
    if cat_id in category_names:
        product["category_name"] = category_names[cat_id]
    else:
        product["category_name"] = "Unknown"


# ============================================
# STEP 8: Connect to MongoDB and insert everything
# ============================================
try:
    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    client.admin.command("ping")  # forces a real connection check, not just object creation
except ServerSelectionTimeoutError:
    print("ERROR: Could not connect to MongoDB at localhost:27017")
    print("Make sure the MongoDB Docker container is running:")
    print("  docker run -d --name mongo_auca -p 27017:27017 mongo:latest")
    print("If it's already running, check with: docker ps")
    sys.exit(1)

db = client["auca_ecommerce"]

try:
    # Clear old data first, so running this script twice doesn't create duplicates
    db.categories.delete_many({})
    db.products.delete_many({})
    db.users.delete_many({})
    db.transactions.delete_many({})

    db.categories.insert_many(categories)
    db.products.insert_many(products)
    db.users.insert_many(sampled_users)
    db.transactions.insert_many(sampled_transactions)
except Exception as e:
    print("ERROR while writing to MongoDB:", e)
    sys.exit(1)

print("Done! Data loaded into MongoDB:")
print("- categories:", db.categories.count_documents({}))
print("- products:", db.products.count_documents({}))
print("- users:", db.users.count_documents({}))
print("- transactions:", db.transactions.count_documents({}))
