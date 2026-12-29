
from etl.extract import extract_data
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]


def inspect_columns(datasets):

    records = []

    for name, df in datasets.items():

        print(f"\n{'=' * 60}")
        print(f"DATASET: {name.upper()}")
        print(f"{'=' * 60}")

        for column in df.columns:

            missing = int(df[column].isnull().sum())

            percentage = (
                missing / len(df) * 100
                if len(df) else 0
            )

            records.append({
                "dataset": name,
                "column": column,
                "data_type": str(df[column].dtype),
                "missing_values": missing,
                "missing_percentage": round(
                    percentage, 2
                ),
                "unique_values": df[column].nunique()
            })

            print(
                f"{column}: "
                f"Missing = {missing:,}, "
                f"Type = {df[column].dtype}"
            )

    return pd.DataFrame(records)


if __name__ == "__main__":

    datasets = extract_data()

    report = inspect_columns(datasets)

    report_dir = BASE_DIR / "reports"
    report_dir.mkdir(exist_ok=True)

    report.to_csv(
        report_dir / "column_profile.csv",
        index=False
    )

    print("\nColumn profiling completed!")
