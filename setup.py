import sqlite3
import os

print("Setting up SQLite...")
conn = sqlite3.connect("complaints.db")
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS complaints (
        "Complaint ID" TEXT,
        "Product" TEXT,
        "Company" TEXT,
        "Date received" TEXT,
        "State" TEXT,
        "Company response to consumer" TEXT
    )
""")

sample_complaints = [
    ("1", "Credit card", "BANK OF AMERICA", "2023-01-15", "CA", "Closed with explanation"),
    ("2", "Mortgage", "WELLS FARGO", "2023-02-20", "TX", "Closed with monetary relief"),
    ("3", "Student loan", "NAVIENT", "2023-03-10", "NY", "Closed with explanation"),
    ("4", "Credit reporting", "TRANSUNION", "2023-04-05", "FL", "Closed with non-monetary relief"),
    ("5", "Debt collection", "PORTFOLIO RECOVERY", "2023-05-12", "GA", "Closed with explanation"),
    ("6", "Credit card", "CITIBANK", "2023-06-18", "IL", "Closed with monetary relief"),
    ("7", "Mortgage", "JPMORGAN CHASE", "2023-07-22", "CA", "Closed with explanation"),
    ("8", "Credit reporting", "EQUIFAX", "2023-08-30", "TX", "Closed with non-monetary relief"),
    ("9", "Student loan", "FEDLOAN", "2023-09-14", "OH", "Closed with explanation"),
    ("10", "Debt collection", "MIDLAND CREDIT", "2023-10-25", "NY", "Closed with monetary relief"),
]

cursor.executemany("INSERT OR IGNORE INTO complaints VALUES (?,?,?,?,?,?)", sample_complaints)
conn.commit()
conn.close()
print("SQLite done!")
print("Setup complete!")