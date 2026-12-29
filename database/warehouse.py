
from pathlib import Path
from sqlalchemy import text

from database.connection import get_engine

BASE_DIR = Path(__file__).resolve().parents[1]

SCHEMA_FILE = BASE_DIR / "database" / "schema.sql"


def create_warehouse():

    engine = get_engine()

    print("\nCreating Retail360 Data Warehouse...\n")

    try:

        sql_script = SCHEMA_FILE.read_text(
            encoding="utf-8"
        )

        with engine.begin() as connection:

            connection.exec_driver_sql(sql_script)

            tables = connection.execute(
                text("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'warehouse'
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """)
            ).fetchall()

            if len(tables) != 8:
                raise ValueError(
                    f"Expected 8 tables, found {len(tables)}"
                )

        print("Warehouse tables created:\n")

        for table in tables:
            print(f"[CREATED] {table[0]}")

        print(f"\nTotal tables: {len(tables)}")

        print("\nWarehouse Schema Created Successfully!")

    except Exception as error:

        print(f"\nWarehouse Creation Failed: {error}")
        raise

    finally:

        engine.dispose()


if __name__ == "__main__":
    create_warehouse()
