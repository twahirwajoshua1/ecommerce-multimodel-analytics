import json
import sys
import os

# Which files to process this run. Defaults to all 20 files in one run
# (python build_funnel.py). Optional start/end args let this be split across
# several calls instead, e.g. "python build_funnel.py 0 6", for an
# environment with a short per-command timeout.
if len(sys.argv) >= 3:
    start_file = int(sys.argv[1])
    end_file = int(sys.argv[2])  # inclusive
else:
    start_file = 0
    end_file = 19

with open("data/mongo_users_export.json") as f:
    sampled_users = json.load(f)

sampled_user_ids = set()
for user in sampled_users:
    sampled_user_ids.add(user["user_id"])

# Load existing partial results if they exist, so repeated runs accumulate
if os.path.exists("data/funnel_partial.json"):
    with open("data/funnel_partial.json") as f:
        partial = json.load(f)
else:
    partial = {
        "files_done": [],
        "total_sessions_checked": 0,
        "count_no_engagement": 0,
        "count_viewed_product": 0,
        "count_added_to_cart": 0,
        "count_purchased": 0
    }

for file_number in range(start_file, end_file + 1):
    if file_number in partial["files_done"]:
        print("Already done:", file_number, "- skipping")
        continue

    filename = "data/sessions_" + str(file_number) + ".json"
    print("Processing", filename, "...")

    with open(filename) as f:
        sessions = json.load(f)

    for session in sessions:
        user_id = session.get("user_id")
        if user_id not in sampled_user_ids:
            continue

        partial["total_sessions_checked"] = partial["total_sessions_checked"] + 1

        reached_purchase = session.get("conversion_status") == "converted"
        reached_cart = bool(session.get("cart_contents"))
        reached_product_view = bool(session.get("viewed_products"))

        if reached_purchase:
            partial["count_purchased"] = partial["count_purchased"] + 1
        elif reached_cart:
            partial["count_added_to_cart"] = partial["count_added_to_cart"] + 1
        elif reached_product_view:
            partial["count_viewed_product"] = partial["count_viewed_product"] + 1
        else:
            partial["count_no_engagement"] = partial["count_no_engagement"] + 1

    partial["files_done"].append(file_number)

    # save progress after every file in case the run gets cut off
    with open("data/funnel_partial.json", "w") as out:
        json.dump(partial, out, indent=2)

    print("  done. running total sessions checked:", partial["total_sessions_checked"])

print("")
print("Files done so far:", sorted(partial["files_done"]))
print("Total sessions checked so far:", partial["total_sessions_checked"])

# Once every session file has been processed, compute the derived funnel
# stages and write the final results file build_funnel_chart.py reads.
if len(partial["files_done"]) == 20:
    stage_breakdown = {
        "viewed_product_only": partial["count_viewed_product"],
        "added_to_cart_only": partial["count_added_to_cart"],
        "purchased": partial["count_purchased"]
    }
    cumulative_funnel = {
        "viewed_product_or_further": (
            partial["count_viewed_product"] + partial["count_added_to_cart"] + partial["count_purchased"]
        ),
        "added_to_cart_or_further": partial["count_added_to_cart"] + partial["count_purchased"],
        "purchased": partial["count_purchased"]
    }
    results = {
        "total_sessions_checked": partial["total_sessions_checked"],
        "no_engagement_sessions": partial["count_no_engagement"],
        "stage_breakdown": stage_breakdown,
        "cumulative_funnel": cumulative_funnel
    }
    with open("data/funnel_results.json", "w") as out:
        json.dump(results, out, indent=2)
    print("\nAll 20 files done - saved funnel_results.json")
else:
    print("\nNot all 20 files processed yet - funnel_results.json not written.")
    print("Re-run build_funnel.py (optionally with a file range) to finish the remaining files.")
