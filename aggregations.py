import sys
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

try:
    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
except ServerSelectionTimeoutError:
    print("ERROR: Could not connect to MongoDB at localhost:27017")
    print("Make sure the MongoDB Docker container is running (check with: docker ps)")
    print("and that you've run load_mongodb.py first to load the data.")
    sys.exit(1)

db = client["auca_ecommerce"]

if db.transactions.count_documents({}) == 0:
    print("ERROR: The transactions collection is empty.")
    print("Run load_mongodb.py first to load data before running these aggregations.")
    sys.exit(1)

# ======================================================
# PIPELINE 1: Revenue analytics - GROSS revenue by category
#
# NOTE: this sums each item's subtotal (quantity * unit_price), BEFORE the
# transaction-level discount is applied. It is gross merchandise revenue, not
# net revenue after discounts. Transactions carry subtotal/discount/total, but
# a discount applies to the whole transaction (possibly spanning several
# categories), so there is no single correct way to allocate it back down to
# one category - rather than invent an arbitrary allocation rule, this
# reports the gross figure and labels it as such everywhere it's used.
# ======================================================
# Step by step:
#  1. $unwind "items" -> turn each transaction's item list into separate rows
#     (one transaction with 3 items becomes 3 separate documents, each with 1 item)
#  2. $lookup -> join each item to its product (to find out its category_name)
#  3. $unwind "product_info" -> the lookup gives a list (even if just 1 match), flatten it
#  4. $group by category_name -> sum up revenue and quantity sold per category
#  5. $sort -> highest revenue category first

pipeline_revenue_by_category = [
    {"$unwind": "$items"},
    {
        "$lookup": {
            "from": "products",
            "localField": "items.product_id",
            "foreignField": "product_id",
            "as": "product_info"
        }
    },
    {"$unwind": "$product_info"},
    {
        "$group": {
            "_id": "$product_info.category_name",
            "total_revenue": {"$sum": "$items.subtotal"},
            "items_sold": {"$sum": "$items.quantity"}
        }
    },
    {"$sort": {"total_revenue": -1}}
]

print("=== PIPELINE 1: Revenue by Category ===")
results = list(db.transactions.aggregate(pipeline_revenue_by_category))
for row in results:
    print(f"{row['_id']:<40} revenue: {row['total_revenue']:>12,.2f}   items sold: {row['items_sold']}")

print("\nTotal categories with revenue:", len(results))


# ======================================================
# PIPELINE 2: User segmentation by customer_tier
# ======================================================
# Groups users by their tier, and shows average spending/order patterns per group.
# This both answers the "basic user segmentation" requirement AND proves our
# tier-fix actually created meaningfully different groups.

pipeline_segmentation = [
    {
        "$group": {
            "_id": "$customer_tier",
            "num_users": {"$sum": 1},
            "avg_total_spent": {"$avg": "$purchase_summary.total_spent"},
            "avg_order_count": {"$avg": "$purchase_summary.order_count"}
        }
    },
    {"$sort": {"avg_total_spent": -1}}
]

print("\n=== PIPELINE 2: User Segmentation by Tier ===")
results2 = list(db.users.aggregate(pipeline_segmentation))
for row in results2:
    print(f"{row['_id']:<15} users: {row['num_users']:<6} avg_spent: {row['avg_total_spent']:>10,.2f}   avg_orders: {row['avg_order_count']:.1f}")

# ======================================================
# Save both pipelines' results so generate_visualizations.py always
# charts whatever this run just computed, instead of a stale snapshot.
# ======================================================
import json

output = {
    "revenue_by_category": [
        {"category_name": row["_id"], "total_revenue": row["total_revenue"], "items_sold": row["items_sold"]}
        for row in results
    ],
    "tier_segmentation": [
        {
            "customer_tier": row["_id"],
            "num_users": row["num_users"],
            "avg_spent": row["avg_total_spent"],
            "avg_order_count": row["avg_order_count"]
        }
        for row in results2
    ]
}

with open("data/mongo_aggregations_results.json", "w") as f:
    json.dump(output, f, indent=2)

print("\nSaved mongo_aggregations_results.json")
