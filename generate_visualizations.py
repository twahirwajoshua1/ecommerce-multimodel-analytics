import json
import matplotlib
matplotlib.use("Agg")  # saves charts to files instead of trying to open a window
import matplotlib.pyplot as plt

# Load all our results
with open("data/mongo_aggregations_results.json") as f:
    mongo_results = json.load(f)

with open("data/integration_results.json") as f:
    integration_results = json.load(f)

with open("data/spark_results_summary.json") as f:
    spark_results = json.load(f)

# ============================================
# CHART 1: Revenue by Category (top 10)
# ============================================
# aggregations.py's pipeline has no $limit stage, so revenue_by_category holds
# all 25 categories sorted descending by revenue - slice to the top 10 here so
# the chart actually matches its "Top 10" title (bug found and fixed during audit).
top10_revenue = mongo_results["revenue_by_category"][:10]
categories = [row["category_name"] for row in top10_revenue]
revenues = [row["total_revenue"] for row in top10_revenue]

plt.figure(figsize=(10, 6))
plt.barh(categories[::-1], revenues[::-1], color="#2E86AB")
plt.xlabel("Total Revenue ($)")
plt.title("Top 10 Categories by Revenue (sampled transactions)")
plt.tight_layout()
plt.savefig("chart1_revenue_by_category.png", dpi=150)
plt.close()
print("Saved chart1_revenue_by_category.png")

# ============================================
# CHART 2: Customer Segmentation - users and avg spend by tier
# ============================================
tiers = [row["customer_tier"] for row in mongo_results["tier_segmentation"]]
num_users = [row["num_users"] for row in mongo_results["tier_segmentation"]]
avg_spent = [row["avg_spent"] for row in mongo_results["tier_segmentation"]]

fig, ax1 = plt.subplots(figsize=(8, 6))
bar_color = "#A23B72"
ax1.bar(tiers, num_users, color=bar_color, alpha=0.7, label="Number of Users")
ax1.set_ylabel("Number of Users", color=bar_color)
ax1.set_xlabel("Customer Tier")

ax2 = ax1.twinx()
line_color = "#F18F01"
ax2.plot(tiers, avg_spent, color=line_color, marker="o", linewidth=3, markersize=10, label="Avg Total Spent")
ax2.set_ylabel("Average Total Spent ($)", color=line_color)

plt.title("Customer Segmentation: Users and Avg Spend by Tier")
fig.tight_layout()
plt.savefig("chart2_customer_segmentation.png", dpi=150)
plt.close()
print("Saved chart2_customer_segmentation.png")

# ============================================
# CHART 3: Conversion Rate by Tier (the key Part 3 integration insight)
# ============================================
tier_order = ["inactive", "active", "high_value"]
tier_data = {row["customer_tier"]: row for row in integration_results}
conv_rates = [tier_data[t]["avg_conversion_rate"] * 100 for t in tier_order]

plt.figure(figsize=(8, 6))
bars = plt.bar(tier_order, conv_rates, color=["#C73E1D", "#F18F01", "#2E86AB"])
plt.ylabel("Average Conversion Rate (%)")
plt.xlabel("Customer Tier")
plt.title("Session Conversion Rate by Customer Tier\n(MongoDB tier x HBase session behavior, combined in Spark)")
for bar, rate in zip(bars, conv_rates):
    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3, f"{rate:.1f}%", ha="center")
plt.tight_layout()
plt.savefig("chart3_conversion_by_tier.png", dpi=150)
plt.close()
print("Saved chart3_conversion_by_tier.png")

# ============================================
# CHART 4: Average Product Price by Category (top 10, from Spark SQL)
# ============================================
# Load categories.json so we can show real category names instead of cat_011 style IDs
with open("data/categories.json") as f:
    all_categories = json.load(f)

# Build a simple id -> name lookup using a plain loop (no dict comprehension)
category_name_lookup = {}
for cat in all_categories:
    category_name_lookup[cat["category_id"]] = cat["name"]

cat_ids = []
cat_names = []
avg_prices = []
for row in spark_results["avg_price_by_category"]:
    cat_ids.append(row["category_id"])
    avg_prices.append(row["avg_price"])
    # look up the real name; fall back to the id itself if somehow missing
    if row["category_id"] in category_name_lookup:
        cat_names.append(category_name_lookup[row["category_id"]])
    else:
        cat_names.append(row["category_id"])

plt.figure(figsize=(10, 7))
plt.bar(cat_names, avg_prices, color="#3B8686")
plt.ylabel("Average Product Price ($)")
plt.xlabel("Category")
plt.title("Average Product Price by Category (Top 10, via Spark SQL)")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig("chart4_avg_price_by_category.png", dpi=150)
plt.close()
print("Saved chart4_avg_price_by_category.png")

print("\nAll 4 visualizations saved successfully!")
