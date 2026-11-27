import os
import sqlite3

db_path = os.path.abspath("retail_recommendations.db")
print("Target DB path:", db_path)
print("File exists:", os.path.exists(db_path))
if os.path.exists(db_path):
    print("File size (bytes):", os.path.getsize(db_path))
    # Open with read-only mode using SQLite URI
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    c = conn.cursor()
    tables = c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print("Tables:", tables)
    for t in tables:
        t_name = t[0]
        cnt = c.execute(f"SELECT count(*) FROM [{t_name}]").fetchone()[0]
        print(f"  {t_name}: {cnt} rows")
    conn.close()
