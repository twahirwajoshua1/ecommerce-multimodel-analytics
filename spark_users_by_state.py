from pyspark.sql import SparkSession
import json

spark = SparkSession.builder \
    .appName("AUCA_UsersByState") \
    .master("local[*]") \
    .config("spark.hadoop.fs.defaultFS", "file:///") \
    .getOrCreate()
spark.sparkContext.setLogLevel("WARN")

users_df = spark.read.option("multiLine", True).json("users.json")
users_df.createOrReplaceTempView("users")

print("=== Spark SQL: Users by state (top 10) ===")
# FIX: "state" is nested inside geo_data, so we use dot notation: geo_data.state
result = spark.sql("""
    SELECT geo_data.state AS state, COUNT(*) as num_users
    FROM users
    GROUP BY geo_data.state
    ORDER BY num_users DESC
    LIMIT 10
""")
result.show()

rows = [row.asDict() for row in result.collect()]

# Merge this result into our existing summary file instead of overwriting everything
with open("spark_results_summary.json", "r") as f:
    summary = json.load(f)
summary["users_by_state"] = rows
with open("spark_results_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print("\nMerged into spark_results_summary.json")
spark.stop()
