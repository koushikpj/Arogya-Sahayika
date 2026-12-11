import sqlite3
import time

conn = sqlite3.connect("arogya.db")
cursor = conn.cursor()

cursor.execute("""
UPDATE patients
SET server_ts = ?
WHERE server_ts IS NULL
""", (time.time(),))

conn.commit()

print("Updated server_ts for existing records")

conn.close()
