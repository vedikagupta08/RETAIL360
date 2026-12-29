
import os
import sys
import time
import subprocess
import streamlit as st
import pandas as pd

from pathlib import Path
from datetime import datetime
from collections import deque


BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)


def run_pipeline(refresh_database):

    stages = [
        ("ETL Processing", "etl.pipeline")
    ]

    if refresh_database:

        stages.extend([
            ("Database Loading", "etl.load"),
            ("Warehouse Refresh", "database.populate")
        ])

    start_time = time.time()

    run_id = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    log_path = LOG_DIR / f"studio_{run_id}.log"

    progress = st.progress(0)
    status = st.empty()
    terminal = st.empty()

    recent_lines = deque(maxlen=40)

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    try:

        with log_path.open(
            "w", encoding="utf-8"
        ) as log_file:

            for i, (stage, module) in enumerate(stages):

                status.info(f"Running: {stage}")

                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-u",
                        "-m",
                        module
                    ],
                    cwd=BASE_DIR,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env
                )

                try:

                    for line in process.stdout:

                        log_file.write(line)
                        log_file.flush()

                        recent_lines.append(line.rstrip())

                        terminal.code(
                            "\n".join(recent_lines),
                            language="text"
                        )

                    return_code = process.wait()

                finally:

                    if process.poll() is None:

                        process.terminate()
                        process.wait()

                    process.stdout.close()

                if return_code != 0:

                    raise RuntimeError(
                        f"{stage} failed with "
                        f"exit code {return_code}"
                    )

                progress.progress(
                    (i + 1) / len(stages)
                )

        duration = time.time() - start_time

        status.success(
            f"Pipeline completed in "
            f"{duration:.2f} seconds!"
        )

        st.session_state["etl_result"] = {
            "status": "Success",
            "duration": duration,
            "log_path": str(log_path)
        }

    except Exception as error:

        status.error(f"Pipeline failed: {error}")

        st.session_state["etl_result"] = {
            "status": "Failed",
            "duration": time.time() - start_time,
            "log_path": str(log_path)
        }

    finally:

        st.cache_data.clear()


def render():

    st.title("ETL Studio")

    st.caption(
        "Extract, transform, validate and load "
        "retail data through an automated pipeline."
    )

    raw_files = sorted(RAW_DIR.glob("*.csv"))

    processed_files = sorted(
        PROCESSED_DIR.glob("*.csv")
    )

    total_size = sum(
        file.stat().st_size
        for file in raw_files
    ) / (1024 * 1024)

    c1, c2, c3 = st.columns(3)

    c1.metric("Source Datasets", len(raw_files))

    c2.metric(
        "Processed Datasets",
        len(processed_files)
    )

    c3.metric(
        "Raw Data Size",
        f"{total_size:.2f} MB"
    )

    st.divider()

    tab1, tab2, tab3 = st.tabs([
        "Source Datasets",
        "Execute Pipeline",
        "Execution History"
    ])

    with tab1:

        st.subheader("Available Source Datasets")

        if not raw_files:

            st.warning("No source datasets found.")

        else:

            files_data = []

            for file in raw_files:

                files_data.append({
                    "Dataset": file.name,
                    "Size (MB)": round(
                        file.stat().st_size /
                        (1024 * 1024),
                        2
                    ),
                    "Status": "Available"
                })

            st.dataframe(
                pd.DataFrame(files_data),
                use_container_width=True,
                hide_index=True
            )

            selected = st.selectbox(
                "Preview a source dataset",
                [f.name for f in raw_files]
            )

            if selected:

                preview = pd.read_csv(
                    RAW_DIR / selected,
                    nrows=100
                )

                st.caption("Preview: First 100 rows")

                st.dataframe(
                    preview,
                    use_container_width=True,
                    hide_index=True
                )

        st.subheader("Processed Datasets")

        if processed_files:

            processed_data = [
                {
                    "Dataset": file.name,
                    "Size (MB)": round(
                        file.stat().st_size /
                        (1024 * 1024),
                        2
                    )
                }

                for file in processed_files
            ]

            st.dataframe(
                pd.DataFrame(processed_data),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("No processed datasets available.")

    with tab2:

        st.subheader("Automated ETL Pipeline")

        st.markdown("""
        1. **Extract:** Read source CSV files.
        2. **Profile:** Identify data quality issues.
        3. **Transform:** Clean and standardize records.
        4. **Validate:** Apply data quality rules.
        5. **Save:** Generate processed datasets.
        """)

        refresh_database = st.checkbox(
            "Also refresh PostgreSQL and Data Warehouse"
        )

        acknowledged = True

        if refresh_database:

            st.warning(
                "Database refresh replaces existing "
                "Retail360 staging data and repopulates "
                "warehouse tables."
            )

            acknowledged = st.checkbox(
                "I understand and want to perform "
                "a full database refresh."
            )

        if st.button(
            "Run ETL Pipeline",
            type="primary",
            disabled=not raw_files or not acknowledged
        ):

            run_pipeline(refresh_database)

        result = st.session_state.get("etl_result")

        if result:

            st.divider()

            c1, c2 = st.columns(2)

            c1.metric(
                "Last Execution",
                result["status"]
            )

            c2.metric(
                "Execution Time",
                f"{result['duration']:.2f} sec"
            )

            log_path = Path(result["log_path"])

            if log_path.exists():

                st.download_button(
                    "Download Execution Log",
                    data=log_path.read_bytes(),
                    file_name=log_path.name,
                    mime="text/plain",
                    key="latest_etl_log"
                )

        quality_path = (
            REPORT_DIR / "quality_summary.csv"
        )

        if quality_path.exists():

            st.subheader("Latest Validation Results")

            st.dataframe(
                pd.read_csv(quality_path),
                use_container_width=True,
                hide_index=True
            )

    with tab3:

        st.subheader("Pipeline Execution History")

        log_files = sorted(
            LOG_DIR.glob("*.log"),
            key=lambda path: path.stat().st_mtime,
            reverse=True
        )

        if log_files:

            history = []

            for file in log_files:

                history.append({
                    "Log File": file.name,
                    "Last Modified": (
                        datetime.fromtimestamp(
                            file.stat().st_mtime
                        ).strftime("%d-%m-%Y %H:%M:%S")
                    ),
                    "Size (KB)": round(
                        file.stat().st_size / 1024,
                        2
                    )
                })

            st.dataframe(
                pd.DataFrame(history),
                use_container_width=True,
                hide_index=True
            )

            selected_log = st.selectbox(
                "Select execution log",
                [file.name for file in log_files]
            )

            log_path = LOG_DIR / selected_log

            with log_path.open(
                encoding="utf-8",
                errors="replace"
            ) as file:

                recent = deque(file, maxlen=200)

            st.code(
                "".join(recent),
                language="text"
            )

            st.download_button(
                "Download Selected Log",
                data=log_path.read_bytes(),
                file_name=selected_log,
                mime="text/plain",
                key="history_log_download"
            )

        else:

            st.info("No execution history available.")
