
import pandas as pd
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Raw dataset directory
RAW_DIR = BASE_DIR / "data" / "raw"

# Dataset mapping
DATASETS = {
    "orders": "olist_orders_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "categories": "product_category_name_translation.csv"
}


def extract_data():

    datasets = {}

    print("\nStarting Data Extraction...\n")

    for name, filename in DATASETS.items():

        file_path = RAW_DIR / filename

        if not file_path.exists():
            raise FileNotFoundError(
                f"Missing dataset: {file_path}"
            )

        try:
            df = pd.read_csv(file_path)

            datasets[name] = df

            print(
                f"[SUCCESS] {name}: "
                f"{len(df):,} rows, "
                f"{len(df.columns)} columns"
            )

        except Exception as error:
            print(f"[ERROR] {name}: {error}")
            raise

    print("\nData Extraction Completed!")

    return datasets


if __name__ == "__main__":
    data = extract_data()
