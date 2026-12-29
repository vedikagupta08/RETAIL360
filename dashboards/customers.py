
import streamlit as st
import pandas as pd
import plotly.express as px

from dashboards.common import (
    read, money, number, percentage,
    period, sales_scope, chart, download
)


def render(kpi):

    st.title("Customer Analytics")

    st.caption(
        "Understand customer spending, "
        "purchase frequency and retention."
    )

    params = period(kpi, "customers")

    if params is None:
        return

    where, params = sales_scope(
        kpi,
        params,
        "customers",
        show_category=False
    )

    customer_cte = f"""
        WITH customers AS (

            SELECT
                customer_unique_id,
                COUNT(DISTINCT order_id) AS frequency,
                SUM(price) AS monetary,
                MIN(purchase_date) AS first_purchase,
                MAX(purchase_date) AS last_purchase,

                CAST(:end_date AS date)
                - MAX(purchase_date) AS recency_days

            FROM analytics.v_sales
            WHERE {where}
            GROUP BY customer_unique_id
        )
    """

    summary = read(
        kpi,
        customer_cte + """
            SELECT
                COUNT(*) AS customers,

                COUNT(*) FILTER (
                    WHERE frequency > 1
                ) AS repeat_customers,

                COUNT(*) FILTER (
                    WHERE frequency = 1
                ) AS one_time_customers,

                AVG(monetary) AS average_spending,

                AVG(frequency) AS average_frequency,

                100.0 * COUNT(*) FILTER (
                    WHERE frequency > 1
                ) /
                NULLIF(COUNT(*), 0) AS repeat_rate

            FROM customers
        """,
        params
    ).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Unique Customers",
        number(summary["customers"])
    )

    c2.metric(
        "Repeat Customers",
        number(summary["repeat_customers"])
    )

    c3.metric(
        "Repeat Purchase Rate",
        percentage(summary["repeat_rate"])
    )

    c4.metric(
        "Average Spending",
        money(summary["average_spending"])
    )

    if summary["customers"] == 0:

        st.warning("No customers match the filters.")
        return

    types = pd.DataFrame({
        "Customer Type": [
            "One-time Customer",
            "Repeat Customer"
        ],
        "Customers": [
            summary["one_time_customers"],
            summary["repeat_customers"]
        ]
    })

    spending = read(
        kpi,
        customer_cte + """
            SELECT
                CASE
                    WHEN monetary < 100 THEN 'Under 100'
                    WHEN monetary < 500 THEN '100-499'
                    WHEN monetary < 1000 THEN '500-999'
                    ELSE '1000+'
                END AS spending_group,

                COUNT(*) AS customers

            FROM customers
            GROUP BY 1
        """,
        params
    )

    left, right = st.columns(2)

    with left:

        st.subheader("Customer Distribution")

        chart(px.pie(
            types,
            names="Customer Type",
            values="Customers",
            hole=0.55,
            color_discrete_sequence=[
                "#2563EB", "#14B8A6"
            ]
        ))

    with right:

        st.subheader("Customer Spending Groups")

        chart(px.bar(
            spending,
            x="spending_group",
            y="customers",
            category_orders={
                "spending_group": [
                    "Under 100",
                    "100-499",
                    "500-999",
                    "1000+"
                ]
            },
            labels={
                "spending_group": "Spending (R$)"
            },
            color_discrete_sequence=["#6366F1"]
        ))

    top_customers = read(
        kpi,
        customer_cte + """
            SELECT *
            FROM customers
            ORDER BY monetary DESC
            LIMIT 20
        """,
        params
    )

    geography = read(kpi, f"""
        SELECT
            customer_state AS state,

            COUNT(DISTINCT customer_unique_id)
                AS customers,

            SUM(price) AS total_spending

        FROM analytics.v_sales
        WHERE {where}
        GROUP BY customer_state
        ORDER BY customers DESC
        LIMIT 10
    """, params)

    st.subheader("Customer Distribution by State")

    chart(px.bar(
        geography,
        x="state",
        y="customers",
        color_discrete_sequence=["#2563EB"]
    ))

    st.subheader("Top Customers — RFM Indicators")

    st.caption(
        "Recency: days since last purchase. "
        "Frequency: number of orders. "
        "Monetary: total merchandise spending."
    )

    st.dataframe(
        top_customers,
        use_container_width=True,
        hide_index=True
    )

    download(
        top_customers,
        "top_customers_report.csv"
    )

    st.subheader("Customer Insights")

    st.info(
        f"{percentage(summary['repeat_rate'])} "
        "of customers placed more than one order "
        "during the selected period."
    )

    st.caption(
        "Customer metrics are based on delivered "
        "orders within the selected period. "
        "These are RFM indicators, not trained clusters."
    )
