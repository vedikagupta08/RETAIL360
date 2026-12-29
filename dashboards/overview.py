
import streamlit as st
import plotly.express as px
import pandas as pd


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
    return f"{float(value):.1f}%"


@st.cache_data(ttl=300, show_spinner=False)
def load_overview(_kpi):

    return {
        "summary": _kpi.get_summary(),
        "monthly": _kpi.get_monthly_sales(),
        "categories": _kpi.get_category_sales(10),
        "customers": _kpi.get_customer_summary(),
        "delivery": _kpi.get_delivery_summary(),
        "reviews": _kpi.get_review_summary(),
        "states": _kpi.get_state_sales()
    }


def render(kpi):

    st.title("Business Overview")

    st.caption(
        "Monitor retail performance and discover "
        "actionable business insights."
    )

    with st.spinner("Loading business analytics..."):
        data = load_overview(kpi)

    summary = data["summary"].iloc[0]
    delivery = data["delivery"].iloc[0]
    reviews = data["reviews"].iloc[0]

    st.subheader("Key Performance Indicators")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Sales",
        money(summary["total_sales"])
    )

    col2.metric(
        "Total Orders",
        number(summary["total_orders"])
    )

    col3.metric(
        "Unique Customers",
        number(summary["total_customers"])
    )

    col4.metric(
        "Average Order Value",
        money(summary["average_order_value"])
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Items Sold",
        number(summary["total_items_sold"])
    )

    col6.metric(
        "On-Time Delivery",
        percentage(delivery["on_time_delivery_pct"])
    )

    rating = reviews["average_rating"]

    col7.metric(
        "Average Rating",
        "N/A" if pd.isna(rating)
        else f"{float(rating):.2f} / 5"
    )

    col8.metric(
        "Customer Satisfaction",
        percentage(reviews["satisfaction_pct"])
    )

    st.divider()

    # Monthly sales chart

    st.subheader("Sales Performance Over Time")

    monthly = data["monthly"].copy()

    monthly["sales_month"] = pd.to_datetime(
        monthly["sales_month"]
    )

    fig = px.area(
        monthly,
        x="sales_month",
        y="total_sales",
        labels={
            "sales_month": "Month",
            "total_sales": "Sales (R$)"
        },
        color_discrete_sequence=["#2563EB"]
    )

    fig.update_layout(
        template="plotly_white",
        height=350,
        margin=dict(l=10, r=10, t=20, b=10)
    )

    st.plotly_chart(fig, use_container_width=True)

    # Product and customer analysis

    left, right = st.columns(2)

    with left:

        st.subheader("Top Product Categories")

        categories = data["categories"].sort_values(
            "total_sales"
        )

        fig = px.bar(
            categories,
            x="total_sales",
            y="category",
            orientation="h",
            color_discrete_sequence=["#2563EB"],
            labels={
                "category": "Category",
                "total_sales": "Sales (R$)"
            }
        )

        fig.update_layout(
            template="plotly_white",
            height=400
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        st.subheader("Customer Distribution")

        fig = px.pie(
            data["customers"],
            names="customer_type",
            values="total_customers",
            hole=0.55,
            color_discrete_sequence=[
                "#2563EB",
                "#14B8A6"
            ]
        )

        fig.update_layout(
            height=400,
            template="plotly_white"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    # Delivery and geographic analytics

    left, right = st.columns(2)

    with left:

        st.subheader("Delivery Performance")

        delivery_df = pd.DataFrame({
            "Status": ["On Time", "Delayed"],
            "Orders": [
                delivery["on_time_orders"],
                delivery["delayed_orders"]
            ]
        })

        fig = px.pie(
            delivery_df,
            names="Status",
            values="Orders",
            hole=0.55,
            color="Status",
            color_discrete_map={
                "On Time": "#10B981",
                "Delayed": "#EF4444"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        st.subheader("Top Performing States")

        states = data["states"].head(10)

        fig = px.bar(
            states,
            x="state",
            y="total_sales",
            color_discrete_sequence=["#6366F1"],
            labels={
                "state": "State",
                "total_sales": "Sales (R$)"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    # Dynamic business insights

    st.divider()
    st.subheader("Business Insights")

    categories = data["categories"]

    if not categories.empty:

        top_category = categories.iloc[0]

        st.info(
            f"Top performing category: "
            f"{top_category['category'].replace('_', ' ').title()} "
            f"with sales of "
            f"{money(top_category['total_sales'])}."
        )

    if delivery["delayed_orders"] > 0:

        st.warning(
            f"{number(delivery['delayed_orders'])} "
            "orders were delivered late. "
            "Review logistics performance."
        )

    if not pd.isna(reviews["satisfaction_pct"]):

        st.success(
            f"{percentage(reviews['satisfaction_pct'])} "
            "of review records have ratings of 4 or 5."
        )

    st.caption(
        "Source: Olist Brazilian E-Commerce Dataset "
        "(2016–2018). Sales metrics include delivered "
        "orders only and exclude freight. "
        "Delivery and review metrics use their "
        "respective order and review populations."
    )
