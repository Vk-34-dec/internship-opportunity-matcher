"""
Convenience script to initialize the MySQL schema and seed sample data.
Usage:
    python database/init_db.py
"""
import os
import sys
import pymysql

# Ensure project root is on path
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from config import Config  # noqa: E402


def execute_sql_file(cursor, filepath):
    """Execute SQL statements from a file safely (skipping comments & empty blocks)."""
    with open(filepath, "r", encoding="utf-8") as f:
        sql = f.read()

    # Strip single-line SQL comments
    cleaned_lines = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or not stripped:
            continue
        cleaned_lines.append(line)

    statements = "\n".join(cleaned_lines).split(";")
    for stmt in statements:
        stmt = stmt.strip()
        if stmt:
            cursor.execute(stmt)


def main():
    print(f"Connecting to MySQL at {Config.DB_HOST}:{Config.DB_PORT} as {Config.DB_USER}...")
    conn = pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            schema_path = os.path.join(ROOT_DIR, "database", "schema.sql")
            seed_path = os.path.join(ROOT_DIR, "database", "seed.sql")

            print("Applying schema.sql...")
            execute_sql_file(cur, schema_path)
            print("Schema created successfully.")

            print("Loading seed.sql...")
            execute_sql_file(cur, seed_path)
            print("Sample data inserted successfully!")
            print("\nDemo Login Credentials:")
            print("  Student : vignesh@student.edu / Student@123")
            print("  Admin   : admin@matcher.edu   / Admin@123")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
