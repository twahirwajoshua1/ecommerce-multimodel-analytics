from pyspark.sql import SparkSession
from pyspark.sql.functions import avg, count, round as spark_round
import json

spark = SparkSession.builder \
    .appName("AUCA_Part3_Integration") \
    .master("local[*]") \
    .config("spark.hadoop.fs.defaultFS", "file:///") \
    .getOrCreate()
spark.sparkContext.setLogLevel("WARN")

# ============================================
# STEP 1: Load both exported datasets
# ============================================
mongo_df = spark.read.json("mongo_users_export.json")   # customer_tier, total_spent, order_count
hbase_df = spark.read.json("hbase_engagement_export.json")  # session_count, avg_duration, conversion_rate

print("MongoDB export rows:", mongo_df.count())
print("HBase export rows:", hbase_df.count())

# ============================================
# STEP 2: JOIN the two datasets on user_id
# This is the actual "integration" step - combining a MongoDB-derived
# dataset with an HBase-derived dataset, done here in Spark.
# ============================================
joined_df = mongo_df.join(hbase_df, on="user_id", how="inner")
print("Joined rows (users present in both):", joined_df.count())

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
with open("integration_results.json", "w") as f:
    json.dump(rows, f, indent=2)

print("Saved integration_results.json")
spark.stop()
