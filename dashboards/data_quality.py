
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"
REJECTED_DIR = BASE_DIR / "data" / "rejected"


@st.cache_data(ttl=300)
def read_report(path):

    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def download_report(df, filename, label):

    st.download_button(
        label=label,
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=filename
    )


def render():

    st.title("Data Quality Center")

    st.caption(
        "Understand how reliable, complete and "
        "consistent your retail data is."
    )

    profile = read_report(
        REPORT_DIR / "data_profile.csv"
    )

    columns = read_report(
        REPORT_DIR / "column_profile.csv"
    )

    validation = read_report(
        REPORT_DIR / "validation_report.csv"
    )

    quality = read_report(
        REPORT_DIR / "quality_summary.csv"
    )

    rejected = read_report(
        REJECTED_DIR / "rejected_records.csv"
    )

    if profile.empty or quality.empty:

        st.warning(
            "Data quality reports are not available. "
            "Run the ETL pipeline first."
        )

        return

    # Standardize report column names

    for df in [profile, columns, validation, quality]:

        df.columns = (
            df.columns.str.strip()
            .str.lower()
            .str.replace(" ", "_")
        )

    # Helper for different report column names

    def find_column(df, options):

        for option in options:
            if option in df.columns:
                return option

        return None

    row_col = find_column(
        profile,
        ["rows", "total_rows", "total_records", "row_count"]
    )

    duplicate_col = find_column(
        profile,
        ["duplicate_rows", "duplicates",
         "duplicate_count", "duplicate_records"]
    )

    missing_col = find_column(
        profile,
        ["missing_values", "missing_cells",
         "missing_count", "total_missing_values"]
    )

    dataset_col = find_column(
        profile,
        ["dataset", "dataset_name", "table", "table_name"]
    )

    def total(df, column):

        if column is None or column not in df.columns:
            return None

        return pd.to_numeric(
            df[column],
            errors="coerce"
        ).sum(min_count=1)

    def display(value):

        if value is None or pd.isna(value):
            return "N/A"

        return f"{int(value):,}"

    original = total(profile, row_col)
    duplicates = total(profile, duplicate_col)
    missing = total(profile, missing_col)

    valid = total(quality, "valid_records")
    rejected_count = total(quality, "rejected_records")
    total_records = total(quality, "total_records")

    score = None

    if (
        valid is not None
        and total_records is not None
        and total_records > 0
    ):

        score = valid / total_records * 100

    # KPI cards

    st.subheader("Data Quality Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Original Records", display(original))
    c2.metric("Validated Records", display(valid))
    c3.metric("Source Duplicate Rows", display(duplicates))
    c4.metric("Rejected Records", display(rejected_count))

    c5, c6, c7 = st.columns(3)

    c5.metric("Datasets Profiled", len(profile))
    c6.metric("Original Missing Cells", display(missing))

    c7.metric(
        "Validation Pass Rate",
        "N/A" if score is None
        else f"{score:.2f}%"
    )

    if score is not None and not pd.isna(score):

        st.progress(
            float(max(0, min(score / 100, 1)))
        )

    st.caption(
        "Validation pass rate measures records passing "
        "the implemented rules after transformation. "
        "It does not mean every field is complete."
    )

    st.divider()

    # Report navigation

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Dataset Overview",
        "Missing Values",
        "Column Explorer",
        "Validation Rules",
        "Rejected Records"
    ])

    with tab1:

        st.subheader("Dataset-Level Profiling")

        st.dataframe(
            profile,
            use_container_width=True,
            hide_index=True
        )

        if dataset_col and row_col:

            fig = px.bar(
                profile,
                x=dataset_col,
                y=row_col,
                color_discrete_sequence=["#2563EB"],
                labels={
                    dataset_col: "Dataset",
                    row_col: "Records"
                }
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if dataset_col and duplicate_col:

            st.subheader("Duplicate Detection")

            fig = px.bar(
                profile,
                x=dataset_col,
                y=duplicate_col,
                color_discrete_sequence=["#F59E0B"]
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        download_report(
            profile,
            "data_profile.csv",
            "Download Profiling Report"
        )

    with tab2:

        st.subheader("Missing Value Analysis")

        if dataset_col and missing_col:

            missing_data = profile[
                [dataset_col, missing_col]
            ].copy()

            missing_data[missing_col] = pd.to_numeric(
                missing_data[missing_col],
                errors="coerce"
            )

            missing_data = missing_data[
                missing_data[missing_col] > 0
            ].sort_values(
                missing_col,
                ascending=False
            )

            if not missing_data.empty:

                fig = px.bar(
                    missing_data,
                    x=missing_col,
                    y=dataset_col,
                    orientation="h",
                    color_discrete_sequence=["#F59E0B"],
                    labels={
                        missing_col: "Missing Cells",
                        dataset_col: "Dataset"
                    }
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

                st.dataframe(
                    missing_data,
                    use_container_width=True,
                    hide_index=True
                )

                st.info(
                    "Missing values do not always mean "
                    "invalid data. Optional review comments "
                    "and undelivered-order timestamps "
                    "may legitimately be empty."
                )

            else:

                st.success(
                    "No missing values were reported."
                )

        else:

            st.info(
                "Missing-value columns could not "
                "be identified in the profiling report."
            )

    with tab3:

        st.subheader("Column-Level Data Explorer")

        if columns.empty:

            st.info("Column profiling report unavailable.")

        else:

            col_dataset = find_column(
                columns,
                ["dataset", "dataset_name",
                 "table", "table_name"]
            )

            filtered = columns.copy()

            if col_dataset:

                options = ["All Datasets"] + sorted(
                    columns[col_dataset]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )

                selected = st.selectbox(
                    "Choose a dataset",
                    options,
                    key="column_dataset"
                )

                if selected != "All Datasets":

                    filtered = filtered[
                        filtered[col_dataset] == selected
                    ]

            st.dataframe(
                filtered,
                use_container_width=True,
                hide_index=True
            )

            download_report(
                filtered,
                "column_profile.csv",
                "Download Column Profile"
            )

    with tab4:

        st.subheader("Validation Rule Explorer")

        if validation.empty:

            st.info("Validation report unavailable.")

        else:

            st.metric(
                "Validation Rules Recorded",
                len(validation)
            )

            filtered = validation.copy()

            rule_dataset = find_column(
                validation,
                ["dataset", "dataset_name",
                 "table", "table_name"]
            )

            if rule_dataset:

                options = ["All Datasets"] + sorted(
                    validation[rule_dataset]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )

                selected = st.selectbox(
                    "Filter validation rules",
                    options,
                    key="validation_dataset"
                )

                if selected != "All Datasets":

                    filtered = filtered[
                        filtered[rule_dataset] == selected
                    ]

            st.dataframe(
                filtered,
                use_container_width=True,
                hide_index=True
            )

            download_report(
                filtered,
                "validation_report.csv",
                "Download Validation Report"
            )

        st.subheader("Quality Summary")

        st.dataframe(
            quality,
            use_container_width=True,
            hide_index=True
        )

        download_report(
            quality,
            "quality_summary.csv",
            "Download Quality Summary"
        )

    with tab5:

        st.subheader("Rejected Records")

        if rejected.empty:

            if rejected_count == 0:

                st.success(
                    "No records were rejected by "
                    "the implemented validation rules."
                )

            else:

                st.info(
                    "No rejected records are available "
                    "in the current report."
                )

        else:

            st.warning(
                f"{len(rejected):,} rejected rows "
                "are available for inspection."
            )

            st.dataframe(
                rejected,
                use_container_width=True,
                hide_index=True
            )

            download_report(
                rejected,
                "rejected_records.csv",
                "Download Rejected Records"
            )

    st.divider()

    # Dynamic insights

    st.subheader("Data Quality Insights")

    if duplicates is not None and duplicates > 0:

        st.info(
            f"{display(duplicates)} duplicate rows "
            "were identified during source profiling. "
            "Duplicate removal helps prevent "
            "inflated business metrics."
        )

    if missing is not None and missing > 0:

        st.warning(
            f"{display(missing)} missing cells were "
            "identified in the original datasets. "
            "Review mandatory and optional fields "
            "separately before filling missing values."
        )

    if rejected_count == 0:

        st.success(
            "All transformed records passed the "
            "implemented validation rules."
        )

    st.caption(
        "Reports are generated by the Retail360 "
        "ETL and data validation pipeline."
    )
