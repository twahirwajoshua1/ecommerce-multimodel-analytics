import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

with open("data/funnel_results.json") as f:
    funnel = json.load(f)

total = funnel["total_sessions_checked"]
stages = ["Viewed a product", "Added to cart", "Purchased"]
counts = [
    funnel["cumulative_funnel"]["viewed_product_or_further"],
    funnel["cumulative_funnel"]["added_to_cart_or_further"],
    funnel["cumulative_funnel"]["purchased"]
]
percentages = []
for c in counts:
    pct = (c / total) * 100
    percentages.append(pct)

plt.figure(figsize=(9, 6))
colors = ["#2E86AB", "#3B8686", "#F18F01"]
bars = plt.bar(stages, counts, color=colors, width=0.6)

for bar, count, pct in zip(bars, counts, percentages):
    label = str(count) + " (" + str(round(pct, 1)) + "%)"
    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2000, label, ha="center", fontsize=11)

plt.ylabel("Number of sessions")
plt.title("Conversion funnel: " + str(total) + " sessions, sampled users")
plt.ylim(0, max(counts) * 1.15)
plt.tight_layout()
plt.savefig("chart5_conversion_funnel.png", dpi=150)
plt.close()
print("Saved chart5_conversion_funnel.png")

# Also print the drop-off rates, useful for the report text
view_to_cart_rate = (counts[1] / counts[0]) * 100
cart_to_purchase_rate = (counts[2] / counts[1]) * 100
print("View -> cart conversion rate:", round(view_to_cart_rate, 1), "%")
print("Cart -> purchase conversion rate:", round(cart_to_purchase_rate, 1), "%")
