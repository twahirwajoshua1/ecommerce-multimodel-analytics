import json

with open("dataset_generator.py", "r") as f:
    notebook = json.load(f)

code_lines = notebook["cells"][0]["source"]
plain_code = "".join(code_lines)

with open("real_generator.py", "w") as out:
    out.write(plain_code)

print("Done! Check real_generator.py")