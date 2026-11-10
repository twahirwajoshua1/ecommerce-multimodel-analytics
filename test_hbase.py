import happybase

connection = happybase.Connection("localhost", port=9090)
connection.open()

print("Connected to HBase!")
print("Existing tables:", connection.tables())
