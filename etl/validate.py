
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = BASE_DIR / "reports"
REJECTED_DIR = BASE_DIR / "data" / "rejected"


def validate_data(datasets):

    validated = {
        name: df.copy()
        for name, df in datasets.items()
    }

    results = []
    rejected_records = []

    def check_rule(name, rule, invalid_mask, dimension):

        df = validated[name]

        invalid_mask = (
            invalid_mask.fillna(True).astype(bool)
        )

        failed = int(invalid_mask.sum())
        total = len(df)

        results.append({
            "dataset": name,
            "dimension": dimension,
            "rule": rule,
            "total_checked": total,
            "passed": total - failed,
            "failed": failed,
            "pass_percentage": round(
                (total - failed) / total * 100, 2
            ) if total else 100
        })

        if failed:

            invalid = df.loc[invalid_mask].copy()

            invalid["source_dataset"] = name
            invalid["validation_error"] = rule

            rejected_records.append(invalid)

            validated[name] = (
                df.loc[~invalid_mask].copy()
            )

        print(
            f"[VALIDATION] {name} | "
            f"{rule} | Failed: {failed:,}"
        )

    # Required fields and unique keys
    primary_keys = {
        "orders": ["order_id"],
        "customers": ["customer_id"],
        "products": ["product_id"],
        "sellers": ["seller_id"],
        "order_items": [
            "order_id", "order_item_id"
        ],
        "payments": [
            "order_id", "payment_sequential"
        ],
        "categories": ["product_category_name"]
    }

    for name, keys in primary_keys.items():

        df = validated[name]

        check_rule(
            name,
            "Missing primary key",
            df[keys].isna().any(axis=1),
            "Completeness"
        )

        df = validated[name]

        check_rule(
            name,
            "Duplicate primary key",
            df.duplicated(
                subset=keys,
                keep=False
            ),
            "Uniqueness"
        )

    # Required non-key fields
    required_fields = {
        "orders": [
            "customer_id",
            "order_status",
            "order_purchase_timestamp"
        ],
        "order_items": [
            "product_id",
            "seller_id",
            "price",
            "freight_value"
        ],
        "payments": ["payment_value"],
        "reviews": [
            "order_id",
            "review_score"
        ]
    }

    for name, columns in required_fields.items():

        df = validated[name]

        check_rule(
            name,
            "Missing required field",
            df[columns].isna().any(axis=1),
            "Completeness"
        )

    # Price validation
    items = validated["order_items"]

    check_rule(
        "order_items",
        "Invalid product price",
        items["price"] <= 0,
        "Validity"
    )

    items = validated["order_items"]

    check_rule(
        "order_items",
        "Negative freight value",
        items["freight_value"] < 0,
        "Validity"
    )

    # Payment validation
    payments = validated["payments"]

    check_rule(
        "payments",
        "Negative payment amount",
        payments["payment_value"] < 0,
        "Validity"
    )

    # Review rating validation
    reviews = validated["reviews"]

    check_rule(
        "reviews",
        "Rating outside range 1 to 5",
        ~reviews["review_score"].isin(
            [1, 2, 3, 4, 5]
        ),
        "Validity"
    )

    # Order date consistency
    orders = validated["orders"]

    check_rule(
        "orders",
        "Delivery before purchase",
        orders["delivery_days"] < 0,
        "Consistency"
    )

    # Geolocation validation
    geo = validated["geolocation"]

    check_rule(
        "geolocation",
        "Invalid geographical coordinates",
        (
            ~geo["geolocation_lat"].between(-90, 90)
            | ~geo["geolocation_lng"].between(-180, 180)
        ),
        "Validity"
    )

    # Foreign key relationships
    relationships = [
        ("orders", "customer_id",
         "customers", "customer_id"),

        ("order_items", "order_id",
         "orders", "order_id"),

        ("order_items", "product_id",
         "products", "product_id"),

        ("order_items", "seller_id",
         "sellers", "seller_id"),

        ("payments", "order_id",
         "orders", "order_id"),

        ("reviews", "order_id",
         "orders", "order_id")
    ]

    for child, child_key, parent, parent_key in relationships:

        df = validated[child]

        invalid = ~df[child_key].isin(
            validated[parent][parent_key]
        )

        check_rule(
            child,
            f"Missing reference in {parent}",
            invalid,
            "Referential Integrity"
        )

    # Generate quality report
    quality_report = pd.DataFrame(results)

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    REJECTED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    quality_report.to_csv(
        REPORT_DIR / "validation_report.csv",
        index=False
    )

    # Save rejected records separately
    if rejected_records:

        rejected = pd.concat(
            rejected_records,
            ignore_index=True
        )

    else:

        rejected = pd.DataFrame(
            columns=[
                "source_dataset",
                "validation_error"
            ]
        )

    rejected.to_csv(
        REJECTED_DIR / "rejected_records.csv",
        index=False
    )

    # Calculate overall quality score
    total_records = sum(
        len(df) for df in datasets.values()
    )

    valid_records = sum(
        len(df) for df in validated.values()
    )

    rejected_count = total_records - valid_records

    quality_score = (
        valid_records / total_records * 100
        if total_records else 0
    )

    summary = pd.DataFrame([{
        "total_records": total_records,
        "valid_records": valid_records,
        "rejected_records": rejected_count,
        "quality_score": round(quality_score, 2)
    }])

    summary.to_csv(
        REPORT_DIR / "quality_summary.csv",
        index=False
    )

    print("\nDATA QUALITY SUMMARY")
    print("-" * 40)

    print(f"Total records: {total_records:,}")
    print(f"Valid records: {valid_records:,}")
    print(f"Rejected records: {rejected_count:,}")
    print(f"Quality score: {quality_score:.2f}%")

    return validated, quality_report
