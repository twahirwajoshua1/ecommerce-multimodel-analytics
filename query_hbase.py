import happybase

connection = happybase.Connection("localhost", port=9090)
connection.open()
table = connection.table("sessions")

# The user we already inspected in MongoDB
target_user = "user_001824"

print(f"Fetching sessions for {target_user}, most recent first...")
print("(This works because our row key is user_id + REVERSE timestamp,")
print(" so HBase naturally returns recent sessions first - no sorting needed)\n")

# row_prefix finds all rows starting with "user_001824_"
# Because of the reverse timestamp, the first rows returned are the most recent
count = 0
for row_key, data in table.scan(row_prefix=f"{target_user}_".encode(), limit=5):
    count += 1
    print(f"--- Session {count} (row key: {row_key.decode()}) ---")
    print("  start_time:", data[b"page_info:start_time"].decode())
    print("  duration_seconds:", data[b"page_info:duration_seconds"].decode())
    print("  conversion_status:", data[b"page_info:conversion_status"].decode())
    print("  page_view_count:", data[b"page_info:page_view_count"].decode())
    print("  device:", data[b"device_geo:device_type"].decode(), "/", data[b"device_geo:os"].decode())
    print()

print("Total sessions retrieved (most recent", count, "shown):")

# Also show the TOTAL number of sessions this user has, for comparison
total_for_user = 0
for row_key, data in table.scan(row_prefix=f"{target_user}_".encode()):
    total_for_user += 1
print(target_user, "has", total_for_user, "total sessions in HBase")
