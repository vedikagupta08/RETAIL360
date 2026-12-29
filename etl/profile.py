
import pandas as pd
from pathlib import Path
from etl.extract import extract_data

BASE_DIR = Path(__file__).resolve().parents[1]


def profile_data(datasets):

    report = []

    for name, df in datasets.items():

        total_cells = df.size
        missing_values = int(df.isnull().sum().sum())

        missing_percentage = (
            missing_values / total_cells * 100
            if total_cells else 0
        )

        report.append({
            "dataset": name,
            "total_rows": len(df),
            "total_columns": len(df.columns),
            "missing_values": missing_values,
            "missing_percentage": round(
                missing_percentage, 2
            ),
            "duplicate_rows": int(
                df.duplicated().sum()
            )
        })

    return pd.DataFrame(report)


if __name__ == "__main__":

    datasets = extract_data()

    report = profile_data(datasets)

    print("\nDATA PROFILING REPORT\n")

    print(report.to_string(index=False))

    report_dir = BASE_DIR / "reports"
    report_dir.mkdir(exist_ok=True)

    report.to_csv(
        report_dir / "data_profile.csv",
        index=False
    )

    print("\nReport saved successfully!")

