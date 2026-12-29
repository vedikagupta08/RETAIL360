
import pandas as pd
from pathlib import Path
from etl.extract import extract_data

BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"


def transform_data(datasets):

    cleaned = {}

    print("\nStarting Data Transformation...\n")

    for name, original_df in datasets.items():

        df = original_df.copy()

        # Standardize column names
        df.columns = (
            df.columns.str.strip()
            .str.lower()
            .str.replace(" ", "_")
        )

        # Remove exact duplicate rows
        before = len(df)

        df = df.drop_duplicates()

        removed = before - len(df)

        # Standardize text columns
        for column in df.select_dtypes(
            include=["object", "string"]
        ).columns:

            df[column] = df[column].str.strip()

        cleaned[name] = df

        print(
            f"[CLEANED] {name}: "
            f"{removed:,} duplicate rows removed"
        )

    # -----------------------------
    # ORDERS TRANSFORMATION
    # -----------------------------

    orders = cleaned["orders"]

    date_columns = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]

    for column in date_columns:

        orders[column] = pd.to_datetime(
            orders[column],
            errors="coerce"
        )

    # Feature engineering
    orders["purchase_year"] = (
        orders["order_purchase_timestamp"].dt.year
    )

    orders["purchase_month"] = (
        orders["order_purchase_timestamp"].dt.month
    )

    orders["delivery_days"] = (
        orders["order_delivered_customer_date"]
        - orders["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400

    orders["delivery_delay_days"] = (
        orders["order_delivered_customer_date"]
        - orders["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400

    # Classify delivery performance
    orders["delivery_status"] = "Not Delivered"

    delivered = (
        orders["order_status"].eq("delivered")
        & orders["delivery_delay_days"].notna()
    )

    orders.loc[
        orders["order_status"].eq("delivered"),
        "delivery_status"
    ] = "Unknown"

    orders.loc[
        delivered,
        "delivery_status"
    ] = "On Time"

    orders.loc[
        delivered
        & (orders["delivery_delay_days"] > 0),
        "delivery_status"
    ] = "Delayed"

    cleaned["orders"] = orders

    # -----------------------------
    # PRODUCTS TRANSFORMATION
    # -----------------------------

    products = cleaned["products"]

    products["product_category_name"] = (
        products["product_category_name"]
        .fillna("unknown")
    )

    # Translate Portuguese categories
    products = products.merge(
        cleaned["categories"],
        on="product_category_name",
        how="left",
        validate="many_to_one"
    )

    products["product_category_name_english"] = (
        products["product_category_name_english"]
        .fillna(products["product_category_name"])
    )

    cleaned["products"] = products

    # -----------------------------
    # REVIEWS TRANSFORMATION
    # -----------------------------

    reviews = cleaned["reviews"]

    reviews["has_written_review"] = (
        reviews["review_comment_message"]
        .fillna("")
        .str.strip()
        .ne("")
    )

    reviews["review_comment_title"] = (
        reviews["review_comment_title"]
        .fillna("")
    )

    reviews["review_comment_message"] = (
        reviews["review_comment_message"]
        .fillna("")
    )

    for column in [
        "review_creation_date",
        "review_answer_timestamp"
    ]:

        reviews[column] = pd.to_datetime(
            reviews[column],
            errors="coerce"
        )

    cleaned["reviews"] = reviews

    # -----------------------------
    # ORDER ITEMS TRANSFORMATION
    # -----------------------------

    items = cleaned["order_items"]

    items["shipping_limit_date"] = pd.to_datetime(
        items["shipping_limit_date"],
        errors="coerce"
    )

    items["total_item_value"] = (
        items["price"] + items["freight_value"]
    )

    cleaned["order_items"] = items

    print("\nData Transformation Completed!")

    return cleaned


def save_processed_data(datasets):

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    for name, df in datasets.items():

        path = PROCESSED_DIR / f"{name}.csv"

        df.to_csv(path, index=False)

        print(f"[SAVED] {path.name}")


if __name__ == "__main__":

    raw_data = extract_data()

    clean_data = transform_data(raw_data)

    save_processed_data(clean_data)

    print("\nAll processed datasets saved!")
