import json
import happybase
from pymongo import MongoClient

# ============================================
# PART A: Export MongoDB data (customer tier + spend) for our 1000 sampled users
# ============================================
mongo_client = MongoClient("mongodb://localhost:27017/")
mongo_db = mongo_client["auca_ecommerce"]

mongo_export = []
for user in mongo_db.users.find({}):
    mongo_export.append({
        "user_id": user["user_id"],
        "customer_tier": user["customer_tier"],
        "total_spent": user["purchase_summary"]["total_spent"],
        "order_count": user["purchase_summary"]["order_count"]
    })

with open("data/mongo_users_export.json", "w") as f:
    json.dump(mongo_export, f)

print("Exported", len(mongo_export), "users from MongoDB")

# ============================================
# PART B: Export HBase data (session engagement stats) for the same users
# ============================================
connection = happybase.Connection("localhost", port=9090)
connection.open()
table = connection.table("sessions")

# Aggregate per user: how many sessions, total duration, how many converted
stats_by_user = {}

for row_key, data in table.scan():
    # row_key looks like "user_000042_8203456789" - split off the user_id part
    user_id = row_key.decode().rsplit("_", 1)[0]

    if user_id not in stats_by_user:
        stats_by_user[user_id] = {"session_count": 0, "total_duration": 0, "converted_count": 0}

    stats_by_user[user_id]["session_count"] += 1
    stats_by_user[user_id]["total_duration"] += int(data[b"page_info:duration_seconds"])
    if data[b"page_info:conversion_status"].decode() == "converted":
        stats_by_user[user_id]["converted_count"] += 1

hbase_export = []
for user_id, stats in stats_by_user.items():
    avg_duration = stats["total_duration"] / stats["session_count"]
    conversion_rate = stats["converted_count"] / stats["session_count"]
    hbase_export.append({
        "user_id": user_id,
        "session_count": stats["session_count"],
        "avg_duration_seconds": round(avg_duration, 1),
        "conversion_rate": round(conversion_rate, 3)
    })

with open("data/hbase_engagement_export.json", "w") as f:
    json.dump(hbase_export, f)

print("Exported engagement stats for", len(hbase_export), "users from HBase")
