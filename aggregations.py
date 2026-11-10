from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["auca_ecommerce"]

# ======================================================
# PIPELINE 1: Revenue analytics - total revenue by category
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
