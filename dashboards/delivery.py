
import streamlit as st
import pandas as pd
import plotly.express as px

from dashboards.common import (
    read, number, percentage,
    period, chart, download
)


def render(kpi):

    st.title("Delivery Analytics")

    st.caption(
        "Monitor logistics performance, "
        "delivery delays and order fulfilment."
    )

    params = period(kpi, "delivery")

    if params is None:
        return

    states = read(kpi, """
        SELECT DISTINCT customer_state
        FROM warehouse.dim_customer
        WHERE customer_state IS NOT NULL
        ORDER BY customer_state
    """)

    state = st.selectbox(
        "Customer State",
        ["All"] + states["customer_state"].tolist(),
        key="delivery_state"
    )

    condition = ""

    if state != "All":

        condition = "AND c.customer_state = :state"

        params["state"] = state

    base = f"""
        WITH deliveries AS (

            SELECT
                o.order_id,
                o.order_status,
                o.delivery_status,
                o.delivery_days,
                o.delivery_delay_days,
                o.purchase_timestamp,

                c.customer_state AS state

            FROM warehouse.fact_orders o

            JOIN warehouse.dim_customer c
                ON o.customer_key = c.customer_key

            WHERE o.date_key BETWEEN
                :start_key AND :end_key

            {condition}
        )
    """

    summary = read(
        kpi,
        base + """
            SELECT
                COUNT(*) AS total_orders,

                COUNT(*) FILTER (
                    WHERE order_status = 'delivered'
                ) AS delivered_orders,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'On Time'
                ) AS on_time_orders,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'Delayed'
                ) AS delayed_orders,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'Unknown'
                ) AS unknown_orders,

                AVG(delivery_days) FILTER (
                    WHERE order_status = 'delivered'
                ) AS average_delivery_days,

                100.0 * COUNT(*) FILTER (
                    WHERE delivery_status = 'On Time'
                ) /
                NULLIF(
                    COUNT(*) FILTER (
                        WHERE delivery_status
                        IN ('On Time', 'Delayed')
                    ), 0
                ) AS on_time_rate

            FROM deliveries
        """,
        params
    ).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Delivered Orders",
        number(summary["delivered_orders"])
    )

    c2.metric(
        "On-Time Delivery Rate",
        percentage(summary["on_time_rate"])
    )

    c3.metric(
        "Delayed Orders",
        number(summary["delayed_orders"])
    )

    avg = summary["average_delivery_days"]

    c4.metric(
        "Average Delivery Time",
        "N/A" if pd.isna(avg)
        else f"{float(avg):.1f} days"
    )

    if summary["total_orders"] == 0:

        st.warning("No orders match the selected filters.")
        return

    distribution = pd.DataFrame({
        "Delivery Status": [
            "On Time",
            "Delayed",
            "Unknown"
        ],

        "Orders": [
            summary["on_time_orders"],
            summary["delayed_orders"],
            summary["unknown_orders"]
        ]
    })

    status = read(
        kpi,
        base + """
            SELECT
                order_status,
                COUNT(*) AS total_orders

            FROM deliveries
            GROUP BY order_status
            ORDER BY total_orders DESC
        """,
        params
    )

    left, right = st.columns(2)

    with left:

        st.subheader("Delivery Status")

        chart(px.pie(
            distribution,
            names="Delivery Status",
            values="Orders",
            hole=0.55,
            color="Delivery Status",
            color_discrete_map={
                "On Time": "#10B981",
                "Delayed": "#EF4444",
                "Unknown": "#94A3B8"
            }
        ))

    with right:

        st.subheader("Overall Order Status")

        chart(px.bar(
            status,
            x="order_status",
            y="total_orders",
            color_discrete_sequence=["#2563EB"]
        ))

    monthly = read(
        kpi,
        base + """
            SELECT
                DATE_TRUNC(
                    'month',
                    purchase_timestamp
                )::date AS month,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'Delayed'
                ) AS delayed_orders,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'On Time'
                ) AS on_time_orders

            FROM deliveries
            GROUP BY 1
            ORDER BY 1
        """,
        params
    )

    st.subheader("Monthly Delivery Performance")

    chart(px.line(
        monthly,
        x="month",
        y=["on_time_orders", "delayed_orders"],
        markers=True,
        color_discrete_sequence=[
            "#10B981", "#EF4444"
        ]
    ))

    regional = read(
        kpi,
        base + """
            SELECT
                state,

                COUNT(*) FILTER (
                    WHERE order_status = 'delivered'
                ) AS delivered_orders,

                COUNT(*) FILTER (
                    WHERE delivery_status = 'Delayed'
                ) AS delayed_orders,

                ROUND(
                    AVG(delivery_days) FILTER (
                        WHERE order_status = 'delivered'
                    )::numeric,
                    2
                ) AS average_delivery_days,

                ROUND(
                    100.0 * COUNT(*) FILTER (
                        WHERE delivery_status = 'Delayed'
                    ) /
                    NULLIF(
                        COUNT(*) FILTER (
                            WHERE delivery_status
                            IN ('On Time', 'Delayed')
                        ), 0
                    ), 2
                ) AS late_delivery_rate

            FROM deliveries
            GROUP BY state
            ORDER BY delayed_orders DESC
        """,
        params
    )

    st.subheader("Regional Delivery Analysis")

    chart(px.bar(
        regional.head(10),
        x="state",
        y="delayed_orders",
        color_discrete_sequence=["#EF4444"]
    ))

    st.dataframe(
        regional,
        use_container_width=True,
        hide_index=True
    )

    download(
        regional,
        "regional_delivery_report.csv"
    )

    st.subheader("Logistics Insights")

    if summary["delayed_orders"] > 0:

        st.warning(
            f"{number(summary['delayed_orders'])} "
            "orders were delivered after their "
            "estimated delivery date. "
            "Investigate logistics performance."
        )

    if not regional.empty:

        worst = regional.iloc[0]

        st.info(
            f"State {worst['state']} recorded "
            f"{number(worst['delayed_orders'])} "
            "late deliveries, the highest count "
            "among selected regions."
        )

    st.caption(
        "On-time and late delivery rates exclude "
        "orders with unknown delivery performance. "
        "Monthly trends are grouped by order purchase month."
    )
