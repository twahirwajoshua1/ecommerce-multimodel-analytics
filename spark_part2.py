from pyspark.sql import SparkSession
from pyspark.sql.functions import col, to_timestamp, size
from itertools import combinations
import json
import sys
import os

try:
    spark = SparkSession.builder \
        .appName("AUCA_Spark_Part2") \
        .master("local[*]") \
        .config("spark.driver.memory", "4g") \
        .config("spark.hadoop.fs.defaultFS", "file:///") \
        .getOrCreate()
except Exception as e:
    print("ERROR: Could not start Spark:", e)
    print("Check that Java is installed and JAVA_HOME is set correctly.")
    sys.exit(1)

spark.sparkContext.setLogLevel("WARN")  # hide noisy INFO logs, keep our prints visible

# ======================================================
# STEP 1: BATCH PROCESSING - clean & normalize products and users
# ======================================================
for required_file in ["data/products.json", "data/users.json"]:
    if not os.path.exists(required_file):
        print("ERROR: Could not find", required_file)
        print("Make sure you've run real_generator.py first, and that you're")
        print("running this script from inside the final_exam folder.")
        spark.stop()
        sys.exit(1)

print("Loading products.json and users.json...")
products_df = spark.read.option("multiLine", True).json("data/products.json")
users_df = spark.read.option("multiLine", True).json("data/users.json")

# Clean: cast correct types, parse date strings into real timestamps, drop invalid rows
products_clean = products_df \
    .withColumn("creation_date", to_timestamp("creation_date")) \
    .withColumn("base_price", col("base_price").cast("double")) \
    .withColumn("current_stock", col("current_stock").cast("int")) \
    .filter(col("product_id").isNotNull())

users_clean = users_df \
    .withColumn("registration_date", to_timestamp("registration_date")) \
    .withColumn("last_active", to_timestamp("last_active")) \
    .filter(col("user_id").isNotNull())

print("Cleaned products:", products_clean.count(), "rows")
print("Cleaned users:", users_clean.count(), "rows")

# Data quality check: products marked inactive but still showing stock (a real inconsistency worth flagging)
inconsistent = products_clean.filter((col("is_active") == False) & (col("current_stock") > 0))
print("Data quality note - inactive products still showing stock:", inconsistent.count())

products_clean.write.mode("overwrite").json("cleaned_products")
users_clean.write.mode("overwrite").json("cleaned_users")
print("Saved cleaned_products/ and cleaned_users/\n")

# ======================================================
# STEP 2: Load ALL 2,000,000 sessions - full scale, this is Spark's job to handle
# ======================================================
import glob
session_files = glob.glob("data/sessions_*.json")
if len(session_files) == 0:
    print("ERROR: No sessions_*.json files found.")
    print("Make sure you've run real_generator.py first to create them.")
    spark.stop()
    sys.exit(1)

print("Loading all", len(session_files), "session files (full dataset, ~3.7 GB)...")
sessions_df = spark.read.option("multiLine", True).json("sessions_*.json")
total_sessions = sessions_df.count()
print("Total sessions loaded:", total_sessions)

# Only sessions where 2+ products were viewed can form a "viewed together" pair
sessions_with_pairs = sessions_df.filter(size(col("viewed_products")) >= 2)

# ======================================================
# STEP 3: ANALYTICAL TASK - products frequently viewed together
# ======================================================
def get_pairs(product_list):
    unique_products = sorted(set(product_list))
    return list(combinations(unique_products, 2))

pairs_rdd = sessions_with_pairs.select("viewed_products").rdd \
    .flatMap(lambda row: get_pairs(row["viewed_products"])) \
    .map(lambda pair: (pair, 1)) \
    .reduceByKey(lambda a, b: a + b)

top_pairs = pairs_rdd.sortBy(lambda x: -x[1]).take(10)

print("\n=== Top 10 Products Frequently Viewed Together (across all 2M sessions) ===")
for pair, count in top_pairs:
    print(pair[0], "+", pair[1], "-> viewed together", count, "times")

# ======================================================
# STEP 4: SPARK SQL demonstration
# ======================================================
products_clean.createOrReplaceTempView("products")
users_clean.createOrReplaceTempView("users")

print("\n=== Spark SQL: Average price by category (top 10) ===")
avg_price_result = spark.sql("""
    SELECT category_id, ROUND(AVG(base_price), 2) as avg_price, COUNT(*) as num_products
    FROM products
    GROUP BY category_id
    ORDER BY avg_price DESC
    LIMIT 10
""")
avg_price_result.show()

print("=== Spark SQL: Users by state (top 10) ===")
# NOTE: "state" is nested inside the geo_data struct, not a top-level column,
# so it must be addressed as geo_data.state (a plain "state" here fails with
# a "column not found" error, since Spark SQL needs the full path to reach
# a field inside a nested struct).
users_by_state = spark.sql("""
    SELECT geo_data.state AS state, COUNT(*) as num_users
    FROM users
    GROUP BY geo_data.state
    ORDER BY num_users DESC
    LIMIT 10
""")
users_by_state.show()

# ======================================================
# STEP 5: Save key results as plain JSON for later use (report + Part 4 charts)
# ======================================================
with open("data/spark_results_summary.json", "w") as f:
    json.dump({
        "total_sessions_processed": total_sessions,
        "top_viewed_together_pairs": [
            {"product_a": p[0][0], "product_b": p[0][1], "count": p[1]} for p in top_pairs
        ],
        "avg_price_by_category": [row.asDict() for row in avg_price_result.collect()],
        "users_by_state": [row.asDict() for row in users_by_state.collect()]
    }, f, indent=2)

print("\nSaved spark_results_summary.json for use in the report and Part 4 visualizations.")

spark.stop()
