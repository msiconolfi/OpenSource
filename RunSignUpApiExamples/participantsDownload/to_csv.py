"""Usage: python3 to_csv.py

Converts participants.json to participants.csv
"""
import csv
import json


def flatten(value, path=()):
    """Nested values get a column each, such as user.address.city"""
    if isinstance(value, (dict, list)):
        items = value.items() if isinstance(value, dict) else enumerate(value)
        return {k: v for key, child in items for k, v in flatten(child, (*path, str(key))).items()}
    if isinstance(value, bool):
        value = str(value).lower()
    return {".".join(path): value}


with open("participants.json", encoding="utf-8") as file:
    rows = [flatten(row) for row in json.load(file)]
columns = list(dict.fromkeys(column for row in rows for column in row))

# utf-8-sig adds a byte order mark, which tells Excel that the file is UTF-8
with open("participants.csv", "w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(file, columns)
    writer.writeheader()
    writer.writerows(rows)
print(f"Saved {len(rows)} rows to participants.csv")
