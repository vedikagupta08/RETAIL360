
from datetime import datetime
from pathlib import Path
import time
import logging

from etl.extract import extract_data
from etl.profile import profile_data
from etl.transform import (
    transform_data,
    save_processed_data
)
from etl.validate import validate_data

BASE_DIR = Path(__file__).resolve().parents[1]

LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"

LOG_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "etl_pipeline.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def run_pipeline():

    start_time = time.time()

    print("=" * 55)
    print("       RETAIL360 AUTOMATED DATA PIPELINE")
    print("=" * 55)

    try:

        logging.info("Pipeline started")

        # Stage 1: Extraction
        print("\nSTAGE 1: EXTRACTION")

        raw_data = extract_data()

        logging.info("Extraction completed")

        # Stage 2: Profiling
        print("\nSTAGE 2: DATA PROFILING")

        profile = profile_data(raw_data)

        profile.to_csv(
            REPORT_DIR / "data_profile.csv",
            index=False
        )

        logging.info("Profiling completed")

        # Stage 3: Transformation
        print("\nSTAGE 3: TRANSFORMATION")

        transformed = transform_data(raw_data)

        logging.info("Transformation completed")

        # Stage 4: Validation
        print("\nSTAGE 4: VALIDATION")

        validated, report = validate_data(
            transformed
        )

        logging.info("Validation completed")

        # Stage 5: Save validated files
        print("\nSTAGE 5: SAVE PROCESSED DATA")

        save_processed_data(validated)

        logging.info("Processed files saved")

        duration = time.time() - start_time

        print("\n" + "=" * 55)
        print("DATA PROCESSING COMPLETED SUCCESSFULLY")
        print(f"Execution time: {duration:.2f} seconds")
        print(f"Completed at: {datetime.now()}")
        print("=" * 55)

        logging.info(
            f"Pipeline completed in {duration:.2f} seconds"
        )

        return validated

    except Exception as error:

        logging.exception("Pipeline failed")

        print(f"\nPIPELINE FAILED: {error}")

        raise


if __name__ == "__main__":
    run_pipeline()
