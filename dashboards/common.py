
import streamlit as st
import pandas as pd

from sqlalchemy import text


@st.cache_data(
    ttl=300,
    show_spinner=False
)
def read(_kpi, sql, params=None):

    with _kpi.engine.begin() as conn:

        # Memory-conscious settings for analytics
        conn.execute(
            text("SET LOCAL work_mem = '2MB'")
        )

        conn.execute(
            text("SET LOCAL max_parallel_workers_per_gather = 0")
        )

        conn.execute(
            text("SET LOCAL hash_mem_multiplier = 1.0")
        )

        return pd.read_sql(
            text(sql),
            conn,
            params=params or {}
        )


def money(value):

    if pd.isna(value):
        return "N/A"

    return f"R$ {float(value):,.2f}"


def number(value):

    if pd.isna(value):
        return "N/A"

    return f"{int(value):,}"


def percentage(value):

    if pd.isna(value):
        return "N/A"

    return f"{float(value):.2f}%"


def period(kpi, key):

    dates = read(kpi, """
        SELECT
            MIN(full_date) AS start_date,
            MAX(full_date) AS end_date
        FROM warehouse.dim_date
    """)

    if dates.empty or pd.isna(
        dates.iloc[0]["start_date"]
    ):

        st.warning("No calendar data available.")
        return None

    minimum = pd.Timestamp(
        dates.iloc[0]["start_date"]
    ).date()

    maximum = pd.Timestamp(
        dates.iloc[0]["end_date"]
    ).date()

    selected = st.date_input(
        "Select purchase date range",
        value=(minimum, maximum),
        min_value=minimum,
        max_value=maximum,
        key=f"{key}_date"
    )

    if not isinstance(
        selected, (tuple, list)
    ) or len(selected) != 2:

        st.info("Choose both start and end dates.")
        return None

    start, end = selected

    return {
        "start_date": start,
        "end_date": end,
        "start_key": int(start.strftime("%Y%m%d")),
        "end_key": int(end.strftime("%Y%m%d"))
    }


def sales_scope(
    kpi,
    params,
    key,
    show_state=True,
    show_category=True
):

    conditions = [
        "purchase_date BETWEEN :start_date AND :end_date"
    ]

    params = params.copy()

    if show_state:

        states = read(kpi, """
            SELECT DISTINCT customer_state
            FROM warehouse.dim_customer
            WHERE customer_state IS NOT NULL
            ORDER BY customer_state
        """)

        state = st.selectbox(
            "Customer State",
            ["All"] + states[
                "customer_state"
            ].tolist(),
            key=f"{key}_state"
        )

        if state != "All":

            conditions.append(
                "customer_state = :state"
            )

            params["state"] = state

    if show_category:

        categories = read(kpi, """
            SELECT DISTINCT category_english
            FROM warehouse.dim_product
            WHERE category_english IS NOT NULL
            ORDER BY category_english
        """)

        category = st.selectbox(
            "Product Category",
            ["All"] + categories[
                "category_english"
            ].tolist(),
            key=f"{key}_category"
        )

        if category != "All":

            conditions.append(
                "category = :category"
            )

            params["category"] = category

    return " AND ".join(conditions), params


def chart(fig):

    fig.update_layout(
        template="plotly_white",
        margin=dict(
            l=10,
            r=10,
            t=25,
            b=10
        )
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


def download(df, filename):

    st.download_button(
        label="Download CSV Report",
        data=df.to_csv(
            index=False
        ).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=f"download_{filename}"
    )
