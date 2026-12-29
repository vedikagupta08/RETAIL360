
import time
import pandas as pd
from pathlib import Path
from sqlalchemy import text

from database.connection import get_engine

BASE_DIR = Path(__file__).resolve().parents[1]

SQL_FILE = BASE_DIR / "database" / "populate.sql"
REPORT_DIR = BASE_DIR / "reports"

TABLE_MAPPING = {
    "dim_customer": "customers",
    "dim_product": "products",
    "dim_seller": "sellers",
    "dim_date": None,
    "fact_orders": "orders",
    "fact_sales": "order_items",
    "fact_payments": "payments",
    "fact_reviews": "reviews"
}


def populate_warehouse():

    engine = get_engine()
    start_time = time.time()
    results = []

    print("\nStarting Warehouse Population...\n")

    try:

        sql_script = SQL_FILE.read_text(
            encoding="utf-8"
        )

        with engine.begin() as connection:

            connection.exec_driver_sql(sql_script)

            print("Warehouse population completed.")
            print("\nValidating warehouse tables...\n")

            for warehouse_table, staging_table in (
                TABLE_MAPPING.items()
            ):

                warehouse_count = connection.execute(
                    text(
                        f"SELECT COUNT(*) FROM "
                        f"warehouse.{warehouse_table}"
                    )
                ).scalar()

                if staging_table:

                    expected_count = connection.execute(
                        text(
                            f"SELECT COUNT(*) FROM "
                            f"staging.{staging_table}"
                        )
                    ).scalar()

                else:

                    expected_count = connection.execute(
                        text("""
                            SELECT
                                MAX(
                                    order_purchase_timestamp
                                )::date
                                -
                                MIN(
                                    order_purchase_timestamp
                                )::date
                                + 1
                            FROM staging.orders
                        """)
                    ).scalar()

                status = (
                    "Passed"
                    if warehouse_count == expected_count
                    else "Failed"
                )

                results.append({
                    "warehouse_table": warehouse_table,
                    "source_table": (
                        staging_table or "Generated Calendar"
                    ),
                    "expected_rows": expected_count,
                    "actual_rows": warehouse_count,
                    "status": status
                })

                print(
                    f"[{status.upper()}] "
                    f"{warehouse_table}: "
                    f"{warehouse_count:,} records"
                )

                if status == "Failed":

                    raise ValueError(
                        f"Row count mismatch in "
                        f"{warehouse_table}"
                    )

        REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        report = pd.DataFrame(results)

        report.to_csv(
            REPORT_DIR / "warehouse_validation_report.csv",
            index=False
        )

        print("\nWAREHOUSE SUMMARY")
        print("=" * 45)

        print(f"Tables populated: {len(results)}")

        print(
            f"Total warehouse records: "
            f"{report['actual_rows'].sum():,}"
        )

        print(
            f"Execution time: "
            f"{time.time() - start_time:.2f} seconds"
        )

        print(
            "\nWarehouse Population Completed Successfully!"
        )

        return report

    except Exception as error:

        print(
            f"\nWAREHOUSE POPULATION FAILED: "
            f"{type(error).__name__}: {error}"
        )

        raise

    finally:

        engine.dispose()


if __name__ == "__main__":
    populate_warehouse()
