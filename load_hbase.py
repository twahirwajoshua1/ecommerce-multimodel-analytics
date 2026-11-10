import json
import happybase
from datetime import datetime
from pymongo import MongoClient

# ============================================
# STEP 1: Get the SAME 1,000 user_ids we already loaded into MongoDB
# (keeps our HBase subset consistent with our MongoDB subset)
# ============================================
mongo_client = MongoClient("mongodb://localhost:27017/")
mongo_db = mongo_client["auca_ecommerce"]

sampled_user_ids = set()
for user in mongo_db.users.find({}, {"user_id": 1}):
    sampled_user_ids.add(user["user_id"])

print("Reusing", len(sampled_user_ids), "users already sampled for MongoDB")

# ============================================
# STEP 2: Connect to HBase and create the "sessions" table
# Two column families, grouped by how the data is actually used together:
#   - page_info: the browsing journey itself (what/how long/outcome)
#   - device_geo: where/what device they used (rarely needed together with page_info)
# ============================================
connection = happybase.Connection("localhost", port=9090)
connection.open()

if b"sessions" not in connection.tables():
    connection.create_table(
        "sessions",
        {
            "page_info": dict(),
            "device_geo": dict()
        }
    )
    print("Created 'sessions' table with column families: page_info, device_geo")
else:
    print("'sessions' table already exists")

table = connection.table("sessions")

# ============================================
# STEP 3: A function to build our ROW KEY: user_id + REVERSE timestamp
# Reverse timestamp means a user's MOST RECENT session sorts FIRST,
# so retrieving "recent activity" is a fast, short scan instead of
# reading a user's entire history.
# ============================================
REVERSE_TS_MAX = 9999999999  # comfortably larger than any realistic Unix timestamp

def make_row_key(user_id, start_time_str):
    dt = datetime.fromisoformat(start_time_str)
    epoch_seconds = int(dt.timestamp())
    reversed_ts = REVERSE_TS_MAX - epoch_seconds
    return f"{user_id}_{reversed_ts:010d}"

# ============================================
# STEP 4: Go through all 20 session files, keep only our sampled users' sessions,
# and insert them into HBase
# ============================================
total_inserted = 0

for file_index in range(20):
    filename = f"sessions_{file_index}.json"
    print("Processing", filename, "...")

    with open(filename, "r") as f:
        sessions_chunk = json.load(f)

    batch = table.batch()
    for session in sessions_chunk:
        if session["user_id"] in sampled_user_ids:
            row_key = make_row_key(session["user_id"], session["start_time"])

            batch.put(row_key, {
                b"page_info:start_time": session["start_time"].encode(),
                b"page_info:end_time": session["end_time"].encode(),
                b"page_info:duration_seconds": str(session["duration_seconds"]).encode(),
                b"page_info:page_view_count": str(len(session["page_views"])).encode(),
                b"page_info:conversion_status": session["conversion_status"].encode(),
                b"page_info:viewed_products": ",".join(session["viewed_products"]).encode(),
                b"device_geo:city": session["geo_data"]["city"].encode(),
                b"device_geo:state": session["geo_data"]["state"].encode(),
                b"device_geo:country": session["geo_data"]["country"].encode(),
                b"device_geo:ip_address": session["geo_data"]["ip_address"].encode(),
                b"device_geo:device_type": session["device_profile"]["type"].encode(),
                b"device_geo:os": session["device_profile"]["os"].encode(),
                b"device_geo:browser": session["device_profile"]["browser"].encode(),
            })
            total_inserted += 1

    batch.send()

print("\nDone! Total sessions inserted into HBase:", total_inserted)
