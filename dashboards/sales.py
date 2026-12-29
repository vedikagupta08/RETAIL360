
import streamlit as st
import plotly.express as px

from dashboards.common import (
    read, money, number, percentage,
    period, sales_scope, chart, download
)


def render(kpi):

    st.title("Sales Analytics")

    st.caption(
        "Track sales performance, growth "
        "and regional business trends."
    )

    params = period(kpi, "sales")

    if params is None:
        return

    where, params = sales_scope(
        kpi,
        params,
        "sales"
    )

    summary = read(kpi, f"""
        SELECT
            COUNT(DISTINCT order_id) AS orders,
            COUNT(*) AS items,
            SUM(price) AS sales,
            SUM(freight_value) AS freight,
            SUM(price) /
                NULLIF(COUNT(DISTINCT order_id), 0)
                AS average_order_value
        FROM analytics.v_sales
        WHERE {where}
    """, params).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Sales", money(summary["sales"]))

    c2.metric("Total Orders", number(summary["orders"]))

    c3.metric("Items Sold", number(summary["items"]))

    c4.metric(
        "Average Order Value",
        money(summary["average_order_value"])
    )

    st.metric(
        "Total Freight Charges",
        money(summary["freight"])
    )

    if summary["orders"] == 0:

        st.warning("No sales match the selected filters.")
        return

    monthly = read(kpi, f"""
        WITH monthly AS (
            SELECT
                DATE_TRUNC(
                    'month', purchase_date
                )::date AS month,

                SUM(price) AS total_sales,

                COUNT(DISTINCT order_id) AS orders

            FROM analytics.v_sales
            WHERE {where}
            GROUP BY 1
        ),

        trends AS (
            SELECT *,
                LAG(total_sales) OVER (
                    ORDER BY month
                ) AS previous_sales
            FROM monthly
        )

        SELECT *,
            ROUND(
                (total_sales - previous_sales)
                * 100 /
                NULLIF(previous_sales, 0),
                2
            ) AS growth_pct

        FROM trends
        ORDER BY month
    """, params)

    st.subheader("Monthly Sales Performance")

    fig = px.area(
        monthly,
        x="month",
        y="total_sales",
        markers=True,
        labels={
            "month": "Month",
            "total_sales": "Sales (R$)"
        },
        color_discrete_sequence=["#2563EB"]
    )

    chart(fig)

    st.subheader("Monthly Sales Growth")

    fig = px.bar(
        monthly,
        x="month",
        y="growth_pct",
        color_discrete_sequence=["#14B8A6"],
        labels={
            "growth_pct": "Growth (%)"
        }
    )

    chart(fig)

    categories = read(kpi, f"""
        SELECT
            category,
            SUM(price) AS total_sales,
            COUNT(*) AS items_sold
        FROM analytics.v_sales
        WHERE {where}
        GROUP BY category
        ORDER BY total_sales DESC
        LIMIT 10
    """, params)

    states = read(kpi, f"""
        SELECT
            customer_state AS state,
            SUM(price) AS total_sales,
            COUNT(DISTINCT order_id) AS orders
        FROM analytics.v_sales
        WHERE {where}
        GROUP BY customer_state
        ORDER BY total_sales DESC
        LIMIT 10
    """, params)

    left, right = st.columns(2)

    with left:

        st.subheader("Category Performance")

        chart(px.bar(
            categories.sort_values("total_sales"),
            x="total_sales",
            y="category",
            orientation="h",
            color_discrete_sequence=["#2563EB"]
        ))

    with right:

        st.subheader("Regional Performance")

        chart(px.bar(
            states,
            x="state",
            y="total_sales",
            color_discrete_sequence=["#6366F1"]
        ))

    st.subheader("Business Insights")

    if not monthly.empty:

        best = monthly.loc[
            monthly["total_sales"].idxmax()
        ]

        st.success(
            f"Highest sales among selected months: "
            f"{best['month']} with "
            f"{money(best['total_sales'])}."
        )

    if not categories.empty:

        top = categories.iloc[0]

        st.info(
            f"Leading category: {top['category']} "
            f"with {money(top['total_sales'])} in sales."
        )

    st.subheader("Monthly Sales Report")

    st.dataframe(
        monthly,
        use_container_width=True,
        hide_index=True
    )

    download(monthly, "monthly_sales_report.csv")

    st.caption(
        "Sales include delivered merchandise only "
        "and exclude freight. Growth compares consecutive "
        "available months; selected months may be partial."
    )
