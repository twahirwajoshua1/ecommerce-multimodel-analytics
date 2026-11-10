import json

# --- Small files: safe to fully load ---
with open("categories.json", "r") as f:
    categories = json.load(f)
print("categories.json -> total records:", len(categories))
print("First category:", categories[0])
print()

with open("users.json", "r") as f:
    users = json.load(f)
print("users.json -> total records:", len(users))
print("First user:", users[0])
print()

with open("products.json", "r") as f:
    products = json.load(f)
print("products.json -> total records:", len(products))
print("First product:", products[0])
print()

# --- Big file: just peek at raw text, don't fully parse yet ---
with open("sessions_0.json", "r") as f:
    peek = f.read(1000)   # only read the first 1000 characters
print("sessions_0.json -> first 1000 characters:")
print(peek)