
from pathlib import Path
from sqlalchemy import text

from database.connection import get_engine

BASE_DIR = Path(__file__).resolve().parents[1]

SQL_FILE = BASE_DIR / "database" / "queries.sql"


def create_analytics_views():

    engine = get_engine()

    print("\nCreating Retail360 Analytics Views...\n")

    try:

        sql_script = SQL_FILE.read_text(
            encoding="utf-8"
        )

        with engine.begin() as connection:

            connection.exec_driver_sql(sql_script)

            views = connection.execute(
                text("""
                    SELECT table_name
                    FROM information_schema.views
                    WHERE table_schema = 'analytics'
                    ORDER BY table_name
                """)
            ).fetchall()

            if len(views) != 12:
                raise ValueError(
                    f"Expected 12 views, found {len(views)}"
                )

        for view in views:
            print(f"[CREATED] {view[0]}")

        print(f"\nTotal analytics views: {len(views)}")

        print(
            "\nAnalytics Views Created Successfully!"
        )

    except Exception as error:

        print(f"\nAnalytics Creation Failed: {error}")
        raise

    finally:

        engine.dispose()


if __name__ == "__main__":
    create_analytics_views()
