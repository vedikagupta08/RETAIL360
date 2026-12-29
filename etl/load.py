
import pandas as pd
import time
from pathlib import Path
from sqlalchemy import text

from database.connection import get_engine

BASE_DIR = Path(__file__).resolve().parents[1]

PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "reports"

CHUNK_SIZE = 5000

TABLES = [
    "orders",
    "customers",
    "order_items",
    "products",
    "sellers",
    "payments",
    "reviews",
    "geolocation",
    "categories"
]

DATE_COLUMNS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ],
    "order_items": [
        "shipping_limit_date"
    ],
    "reviews": [
        "review_creation_date",
        "review_answer_timestamp"
    ]
}


def load_data():

    engine = get_engine()
    start_time = time.time()
    results = []

    print("\nStarting Optimized Database Loading...")
    print(f"Chunk size: {CHUNK_SIZE:,} rows\n")

    try:

        with engine.begin() as connection:

            connection.execute(
                text("CREATE SCHEMA IF NOT EXISTS staging")
            )

            connection.execute(
                text("CREATE SCHEMA IF NOT EXISTS warehouse")
            )

            for table in TABLES:

                file_path = PROCESSED_DIR / f"{table}.csv"

                if not file_path.exists():
                    raise FileNotFoundError(file_path)

                print(f"\n[STARTED] Loading {table}...")

                table_start = time.time()
                total_rows = 0

                # Read only the CSV header
                columns = pd.read_csv(
                    file_path,
                    nrows=0
                ).columns

                # Preserve consistent column types
                dtype_map = {}

                for column in columns:

                    if (
                        column.endswith("_id")
                        and column != "order_item_id"
                    ):
                        dtype_map[column] = str

                    elif column.endswith("_zip_code_prefix"):
                        dtype_map[column] = str

                    elif column in [
                        "purchase_year",
                        "purchase_month"
                    ]:
                        dtype_map[column] = "Int64"

                    elif column in [
                        "delivery_days",
                        "delivery_delay_days",
                        "price",
                        "freight_value",
                        "total_item_value",
                        "payment_value",
                        "product_weight_g",
                        "product_length_cm",
                        "product_height_cm",
                        "product_width_cm",
                        "product_name_lenght",
                        "product_description_lenght",
                        "product_photos_qty"
                    ]:
                        dtype_map[column] = "float64"

                    elif column in [
                        "review_comment_title",
                        "review_comment_message"
                    ]:
                        dtype_map[column] = str

                # Read CSV in small batches
                reader = pd.read_csv(
                    file_path,
                    chunksize=CHUNK_SIZE,
                    dtype=dtype_map
                )

                for batch_number, chunk in enumerate(
                    reader, start=1
                ):

                    # Restore date types
                    for column in DATE_COLUMNS.get(
                        table, []
                    ):

                        chunk[column] = pd.to_datetime(
                            chunk[column],
                            format="mixed",
                            errors="raise"
                        )

                    # First batch creates the table.
                    # Remaining batches append data.
                    mode = (
                        "replace"
                        if batch_number == 1
                        else "append"
                    )

                    chunk.to_sql(
                        name=table,
                        con=connection,
                        schema="staging",
                        if_exists=mode,
                        index=False,
                        chunksize=1000
                    )

                    total_rows += len(chunk)

                    if batch_number % 10 == 0:

                        print(
                            f"  Progress: "
                            f"{total_rows:,} rows loaded"
                        )

                # Verify database records
                database_count = connection.execute(
                    text(
                        f'SELECT COUNT(*) '
                        f'FROM staging."{table}"'
                    )
                ).scalar()

                if database_count != total_rows:

                    raise ValueError(
                        f"Row count mismatch: {table}"
                    )

                duration = time.time() - table_start

                results.append({
                    "table": table,
                    "csv_rows": total_rows,
                    "database_rows": database_count,
                    "status": "Success",
                    "execution_seconds": round(
                        duration, 2
                    )
                })

                print(
                    f"[SUCCESS] {table}: "
                    f"{database_count:,} rows | "
                    f"{duration:.2f} seconds"
                )

        REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        report = pd.DataFrame(results)

        report.to_csv(
            REPORT_DIR / "database_load_report.csv",
            index=False
        )

        print("\nDATABASE LOADING SUMMARY")
        print("=" * 45)

        print(f"Tables loaded: {len(results)}")

        print(
            f"Total records: "
            f"{report['database_rows'].sum():,}"
        )

        print(
            f"Execution time: "
            f"{time.time() - start_time:.2f} seconds"
        )

        print("\nDatabase Loading Completed Successfully!")

        return report

    except Exception as error:

        print(
            f"\nDATABASE LOADING FAILED: "
            f"{type(error).__name__}: {error}"
        )

        raise

    finally:

        engine.dispose()


if __name__ == "__main__":
    load_data()
