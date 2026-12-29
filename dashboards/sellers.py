
import streamlit as st
import plotly.express as px

from dashboards.common import (
    read, money, number,
    period, chart, download
)


def render(kpi):

    st.title("Seller Analytics")

    st.caption(
        "Monitor seller performance, sales contribution "
        "and delivery performance."
    )

    params = period(kpi, "sellers")

    if params is None:
        return

    states = read(kpi, """
        SELECT DISTINCT seller_state
        FROM warehouse.dim_seller
        WHERE seller_state IS NOT NULL
        ORDER BY seller_state
    """)

    selected_state = st.selectbox(
        "Seller State",
        ["All"] + states["seller_state"].tolist(),
        key="seller_state_filter"
    )

    where = """
        purchase_date BETWEEN :start_date AND :end_date
    """

    delivery_condition = ""

    if selected_state != "All":

        where += " AND seller_state = :state"

        delivery_condition = """
            AND sl.seller_state = :state
        """

        params["state"] = selected_state

    summary = read(kpi, f"""
        SELECT
            COUNT(DISTINCT seller_id) AS sellers,

            COUNT(DISTINCT order_id) AS orders,

            COUNT(*) AS items_sold,

            SUM(price) AS total_sales,

            SUM(price) /
                NULLIF(COUNT(DISTINCT seller_id), 0)
                AS average_seller_sales

        FROM analytics.v_sales
        WHERE {where}
    """, params).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Active Sellers",
        number(summary["sellers"])
    )

    c2.metric(
        "Total Sales",
        money(summary["total_sales"])
    )

    c3.metric(
        "Items Sold",
        number(summary["items_sold"])
    )

    c4.metric(
        "Average Sales per Seller",
        money(summary["average_seller_sales"])
    )

    if summary["sellers"] == 0:

        st.warning("No matching seller sales found.")
        return

    sellers = read(kpi, f"""
        SELECT
            seller_id,
            seller_state,

            COUNT(DISTINCT order_id) AS total_orders,

            COUNT(*) AS items_sold,

            SUM(price) AS total_sales,

            ROUND(AVG(price), 2)
                AS average_item_price,

            ROUND(
                SUM(price) * 100 /
                NULLIF(SUM(SUM(price)) OVER (), 0),
                2
            ) AS contribution_pct

        FROM analytics.v_sales
        WHERE {where}

        GROUP BY seller_id, seller_state
        ORDER BY total_sales DESC
    """, params)

    top = sellers.head(10).copy()

    top["seller_label"] = [
        f"Seller {i}"
        for i in range(1, len(top) + 1)
    ]

    st.subheader("Top Performing Sellers")

    chart(px.bar(
        top.sort_values("total_sales"),
        x="total_sales",
        y="seller_label",
        orientation="h",
        hover_data=["seller_id", "seller_state"],
        color_discrete_sequence=["#2563EB"],
        labels={
            "total_sales": "Sales (R$)",
            "seller_label": "Seller"
        }
    ))

    regional = read(kpi, f"""
        SELECT
            seller_state,

            COUNT(DISTINCT seller_id)
                AS total_sellers,

            SUM(price) AS total_sales,

            COUNT(*) AS items_sold

        FROM analytics.v_sales
        WHERE {where}
        GROUP BY seller_state
        ORDER BY total_sales DESC
    """, params)

    st.subheader("Regional Seller Performance")

    chart(px.bar(
        regional.head(10),
        x="seller_state",
        y="total_sales",
        color_discrete_sequence=["#14B8A6"]
    ))

    delivery = read(kpi, f"""
        WITH seller_orders AS (

            SELECT DISTINCT
                seller_key,
                order_id

            FROM warehouse.fact_sales
        )

        SELECT
            sl.seller_id,
            sl.seller_state,

            COUNT(*) AS associated_orders,

            COUNT(*) FILTER (
                WHERE o.delivery_status = 'Delayed'
            ) AS delayed_orders,

            COUNT(*) FILTER (
                WHERE o.delivery_status = 'On Time'
            ) AS on_time_orders,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE o.delivery_status = 'Delayed'
                ) /
                NULLIF(
                    COUNT(*) FILTER (
                        WHERE o.delivery_status
                        IN ('On Time', 'Delayed')
                    ), 0
                ), 2
            ) AS late_delivery_pct

        FROM seller_orders so

        JOIN warehouse.fact_orders o
            ON so.order_id = o.order_id

        JOIN warehouse.dim_seller sl
            ON so.seller_key = sl.seller_key

        WHERE o.date_key BETWEEN
            :start_key AND :end_key

        {delivery_condition}

        GROUP BY sl.seller_id, sl.seller_state

        ORDER BY delayed_orders DESC
        LIMIT 20
    """, params)

    st.subheader("Seller-Associated Delivery Performance")

    st.dataframe(
        delivery,
        use_container_width=True,
        hide_index=True
    )

    download(
        delivery,
        "seller_delivery_report.csv"
    )

    st.caption(
        "Delivery performance is measured at order level. "
        "An order may contain products from multiple sellers, "
        "so delays cannot be attributed solely to one seller."
    )

    st.subheader("Seller Performance Report")

    search = st.text_input(
        "Search seller ID",
        key="seller_search"
    )

    filtered = sellers.copy()

    if search:

        filtered = filtered[
            filtered["seller_id"].str.contains(
                search,
                case=False,
                regex=False,
                na=False
            )
        ]

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    download(
        filtered,
        "seller_performance_report.csv"
    )

    st.subheader("Business Insights")

    best = sellers.iloc[0]

    st.success(
        f"The leading seller generated "
        f"{money(best['total_sales'])}, contributing "
        f"{best['contribution_pct']}% "
        "of selected merchandise sales."
    )

    if not delivery.empty:

        st.warning(
            "Review sellers associated with frequent "
            "delivery delays and investigate the "
            "underlying logistics issues."
        )

    st.caption(
        "Sales metrics include delivered orders only. "
        "Seller names are anonymized in the Olist dataset."
    )
