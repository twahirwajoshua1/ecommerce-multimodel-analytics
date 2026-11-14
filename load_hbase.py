import json
import sys
import happybase
from datetime import datetime
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError

# ============================================
# STEP 1: Get the SAME 1,000 user_ids we already loaded into MongoDB
# (keeps our HBase subset consistent with our MongoDB subset)
# ============================================
try:
    mongo_client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    mongo_client.admin.command("ping")
except ServerSelectionTimeoutError:
    print("ERROR: Could not connect to MongoDB at localhost:27017")
    print("This script reuses the user sample already loaded into MongoDB,")
    print("so run load_mongodb.py first and make sure the MongoDB container is running.")
    sys.exit(1)

mongo_db = mongo_client["auca_ecommerce"]

sampled_user_ids = set()
for user in mongo_db.users.find({}, {"user_id": 1}):
    sampled_user_ids.add(user["user_id"])

if len(sampled_user_ids) == 0:
    print("ERROR: Found 0 users in MongoDB's users collection.")
    print("Run load_mongodb.py first so there's a sample to reuse here.")
    sys.exit(1)

print("Reusing", len(sampled_user_ids), "users already sampled for MongoDB")

# ============================================
# STEP 2: Connect to HBase and create the "sessions" table
# Two column families, grouped by how the data is actually used together:
#   - page_info: the browsing journey itself (what/how long/outcome)
#   - device_geo: where/what device they used (rarely needed together with page_info)
# ============================================
try:
    connection = happybase.Connection("localhost", port=9090)
    connection.open()
except Exception as e:
    print("ERROR: Could not connect to HBase at localhost:9090 (" + str(e) + ")")
    print("Make sure the HBase Docker container is running:")
    print("  docker run -d --name hbase_auca -p 2181:2181 -p 16010:16010 -p 9090:9090 harisekhon/hbase")
    print("If it's already running, check with: docker ps")
    sys.exit(1)

# The Thrift socket connecting above can succeed even when HBase itself isn't
# healthy yet (e.g. the Master hasn't registered with ZooKeeper). That failure
# shows up on the FIRST actual HBase operation, not on connection.open(), so it
# needs its own try/except rather than relying on the one above.
try:
    existing_tables = connection.tables()
    if b"sessions" not in existing_tables:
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
except Exception as e:
    print("ERROR: Connected to HBase, but the request to list/create tables failed (" + str(e) + ")")
    print("This usually means the HBase container is up but not fully healthy yet")
    print("(e.g. the Master hasn't registered with ZooKeeper). Try:")
    print("  docker ps                     # confirm the container is running")
    print("  docker logs hbase_auca        # look for Master/ZooKeeper errors")
    print("  docker restart hbase_auca     # then wait ~30-60s before retrying")
    sys.exit(1)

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
files_skipped = []

for file_index in range(20):
    filename = f"data/sessions_{file_index}.json"
    print("Processing", filename, "...")

    try:
        with open(filename, "r") as f:
            sessions_chunk = json.load(f)
    except FileNotFoundError:
        print("  WARNING:", filename, "not found - skipping it.")
        files_skipped.append(filename)
        continue
    except json.JSONDecodeError:
        print("  WARNING:", filename, "is not valid JSON - skipping it.")
        files_skipped.append(filename)
        continue

    batch = table.batch()
    for session in sessions_chunk:
        if session["user_id"] in sampled_user_ids:
            row_key = make_row_key(session["user_id"], session["start_time"])

            # Compact page-view sequence: the raw session JSON has a full page_views
            # array (timestamp, page_type, product_id, category_id, view_duration per
            # page) that earlier only got collapsed down to a bare count. This keeps
            # the actual browsing journey - in order - as one extra field, without
            # changing the row key or row count (still one row per session, same
            # page_info/device_geo column families). Timestamps are left out since
            # they're derivable from start_time + the running view_duration total,
            # and category_id is left out since it's already on the product in
            # MongoDB - this keeps the field focused on what a "most recent N
            # sessions for this user" query actually needs to show their journey.
            page_sequence = [
                {
                    "page_type": pv["page_type"],
                    "product_id": pv["product_id"],
                    "view_duration": pv["view_duration"]
                }
                for pv in session["page_views"]
            ]

            batch.put(row_key, {
                b"page_info:start_time": session["start_time"].encode(),
                b"page_info:end_time": session["end_time"].encode(),
                b"page_info:duration_seconds": str(session["duration_seconds"]).encode(),
                b"page_info:page_view_count": str(len(session["page_views"])).encode(),
                b"page_info:page_sequence": json.dumps(page_sequence).encode(),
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
if files_skipped:
    print("Note: these files could not be read and were skipped:", files_skipped)
