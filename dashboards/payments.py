
import streamlit as st
import plotly.express as px

from dashboards.common import (
    read, money, number,
    period, chart, download
)


def render(kpi):

    st.title("Payment Analytics")

    st.caption(
        "Analyse payment methods, transaction values "
        "and customer payment behaviour."
    )

    params = period(kpi, "payments")

    if params is None:
        return

    base = """
        WITH payments AS (

            SELECT
                p.order_id,
                p.payment_type,
                p.payment_installments,
                p.payment_value,
                o.purchase_timestamp

            FROM warehouse.fact_payments p

            JOIN warehouse.fact_orders o
                ON p.order_id = o.order_id

            WHERE o.order_status = 'delivered'

            AND p.date_key BETWEEN
                :start_key AND :end_key
        )
    """

    summary = read(
        kpi,
        base + """
            SELECT
                COUNT(*) AS transactions,

                COUNT(DISTINCT order_id) AS orders,

                SUM(payment_value) AS total_value,

                AVG(payment_value) AS average_value,

                COUNT(DISTINCT payment_type)
                    AS payment_methods

            FROM payments
        """,
        params
    ).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Payment Value",
        money(summary["total_value"])
    )

    c2.metric(
        "Payment Transactions",
        number(summary["transactions"])
    )

    c3.metric(
        "Average Transaction",
        money(summary["average_value"])
    )

    c4.metric(
        "Payment Methods",
        number(summary["payment_methods"])
    )

    if summary["transactions"] == 0:

        st.warning("No payments in the selected period.")
        return

    methods = read(
        kpi,
        base + """
            SELECT
                payment_type,

                COUNT(*) AS transactions,

                COUNT(DISTINCT order_id) AS orders,

                SUM(payment_value) AS total_value,

                ROUND(
                    AVG(payment_value), 2
                ) AS average_value,

                ROUND(
                    SUM(payment_value) * 100 /
                    NULLIF(
                        SUM(SUM(payment_value)) OVER (),
                        0
                    ), 2
                ) AS contribution_pct

            FROM payments
            GROUP BY payment_type
            ORDER BY total_value DESC
        """,
        params
    )

    left, right = st.columns(2)

    with left:

        st.subheader("Payment Method Distribution")

        chart(px.pie(
            methods,
            names="payment_type",
            values="transactions",
            hole=0.55,
            color_discrete_sequence=px.colors.qualitative.Set2
        ))

    with right:

        st.subheader("Payment Value by Method")

        chart(px.bar(
            methods,
            x="payment_type",
            y="total_value",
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

                payment_type,

                SUM(payment_value)
                    AS total_payment_value

            FROM payments

            GROUP BY 1, payment_type
            ORDER BY 1, payment_type
        """,
        params
    )

    st.subheader("Monthly Payment Trends")

    chart(px.line(
        monthly,
        x="month",
        y="total_payment_value",
        color="payment_type",
        markers=True
    ))

    installments = read(
        kpi,
        base + """
            SELECT
                payment_installments,

                COUNT(*) AS transactions,

                SUM(payment_value)
                    AS total_value

            FROM payments
            WHERE payment_type = 'credit_card'
            GROUP BY payment_installments
            ORDER BY payment_installments
        """,
        params
    )

    st.subheader("Credit Card Instalment Analysis")

    if not installments.empty:

        chart(px.bar(
            installments,
            x="payment_installments",
            y="transactions",
            color_discrete_sequence=["#14B8A6"],
            labels={
                "payment_installments":
                    "Number of Instalments"
            }
        ))

    else:

        st.info(
            "No credit card instalment records found."
        )

    st.subheader("Payment Method Report")

    st.dataframe(
        methods,
        use_container_width=True,
        hide_index=True
    )

    download(
        methods,
        "payment_method_report.csv"
    )

    st.subheader("Payment Insights")

    popular = methods.loc[
        methods["transactions"].idxmax()
    ]

    highest = methods.iloc[0]

    st.info(
        f"Most frequently used payment method: "
        f"{popular['payment_type']} with "
        f"{number(popular['transactions'])} transactions."
    )

    st.success(
        f"{highest['payment_type']} contributes "
        f"{highest['contribution_pct']}% "
        "of total payment value."
    )

    st.caption(
        "Payment metrics include delivered orders only. "
        "One order can have multiple payment records "
        "or payment methods. Monthly trends use "
        "order purchase dates, not settlement dates."
    )
