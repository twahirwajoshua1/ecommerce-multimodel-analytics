from pyspark.sql import SparkSession
from pyspark.sql.functions import avg, count, round as spark_round
import json
import sys
import os

for required_file in ["data/mongo_users_export.json", "data/hbase_engagement_export.json"]:
    if not os.path.exists(required_file):
        print("ERROR: Could not find", required_file)
        print("Run export_for_integration.py first to create both export files.")
        sys.exit(1)

try:
    spark = SparkSession.builder \
        .appName("AUCA_Part3_Integration") \
        .master("local[*]") \
        .config("spark.hadoop.fs.defaultFS", "file:///") \
        .getOrCreate()
except Exception as e:
    print("ERROR: Could not start Spark:", e)
    sys.exit(1)

spark.sparkContext.setLogLevel("WARN")

# ============================================
# STEP 1: Load both exported datasets
# ============================================
mongo_df = spark.read.json("data/mongo_users_export.json")   # customer_tier, total_spent, order_count
hbase_df = spark.read.json("data/hbase_engagement_export.json")  # session_count, avg_duration, conversion_rate

mongo_count = mongo_df.count()
hbase_count = hbase_df.count()
print("MongoDB export rows:", mongo_count)
print("HBase export rows:", hbase_count)

if mongo_count == 0 or hbase_count == 0:
    print("ERROR: One of the export files has no rows - nothing to join.")
    print("Re-run export_for_integration.py and check its output.")
    spark.stop()
    sys.exit(1)

# ============================================
# STEP 2: JOIN the two datasets on user_id
# This is the actual "integration" step - combining a MongoDB-derived
# dataset with an HBase-derived dataset, done here in Spark.
# ============================================
joined_df = mongo_df.join(hbase_df, on="user_id", how="inner")
joined_count = joined_df.count()
print("Joined rows (users present in both):", joined_count)

if joined_count == 0:
    print("ERROR: The join produced 0 rows - user_id values don't match between")
    print("the two export files. Check that both exports used the same sample.")
    spark.stop()
    sys.exit(1)

# ============================================
# STEP 3: Business question - does engagement differ by customer tier?
# Group by customer_tier, compute average engagement + spend metrics
# ============================================
result_df = joined_df.groupBy("customer_tier").agg(
    count("*").alias("num_users"),
    spark_round(avg("total_spent"), 2).alias("avg_total_spent"),
    spark_round(avg("session_count"), 1).alias("avg_session_count"),
    spark_round(avg("avg_duration_seconds"), 1).alias("avg_session_duration_seconds"),
    spark_round(avg("conversion_rate"), 3).alias("avg_conversion_rate")
).orderBy(spark_round(avg("total_spent"), 2).desc())

print("\n=== Customer Tier vs Engagement (MongoDB + HBase combined via Spark) ===")
result_df.show()

# Save results for the report and Part 4 visualization
rows = [row.asDict() for row in result_df.collect()]
with open("data/integration_results.json", "w") as f:
    json.dump(rows, f, indent=2)

print("Saved integration_results.json")
spark.stop()
