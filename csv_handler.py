import csv
import os
import sys

# Column names from a Google Workspace user export
EMAIL = "Email Address [Required]"
FIRST = "First Name [Required]"
LAST = "Last Name [Required]"


def parse_csv(csv_path: str) -> list[dict]:
    """Reads the user CSV and returns the name and email of each person."""
    if not os.path.exists(csv_path):
        print(f"Error: File not found at {csv_path}")
        sys.exit(1)

    users = []
    # utf-8-sig handles the hidden marker Excel adds to the start of a CSV
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        missing = [c for c in (EMAIL, FIRST, LAST) if c not in (reader.fieldnames or [])]
        if missing:
            print(f"Error: The CSV is missing these columns: {', '.join(missing)}")
            sys.exit(1)

        for row in reader:
            email = (row[EMAIL] or "").strip().lower()
            first = (row[FIRST] or "").strip()
            last = (row[LAST] or "").strip()

            if email:
                users.append({"email": email, "first_name": first, "last_name": last})
    return users
