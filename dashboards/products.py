
import streamlit as st
import plotly.express as px

from dashboards.common import (
    read, money, number,
    period, sales_scope, chart, download
)


def render(kpi):

    st.title("Product Analytics")

    st.caption(
        "Identify high-performing products, "
        "categories and sales opportunities."
    )

    params = period(kpi, "products")

    if params is None:
        return

    where, params = sales_scope(
        kpi,
        params,
        "products"
    )

    summary = read(kpi, f"""
        SELECT
            COUNT(DISTINCT product_id) AS products,

            COUNT(DISTINCT category) AS categories,

            COUNT(*) AS items_sold,

            AVG(price) AS average_price,

            SUM(price) AS total_sales

        FROM analytics.v_sales
        WHERE {where}
    """, params).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Products Sold",
        number(summary["products"])
    )

    c2.metric(
        "Active Categories",
        number(summary["categories"])
    )

    c3.metric(
        "Items Sold",
        number(summary["items_sold"])
    )

    c4.metric(
        "Average Item Price",
        money(summary["average_price"])
    )

    if summary["items_sold"] == 0:

        st.warning("No products match the filters.")
        return

    categories = read(kpi, f"""
        SELECT
            category,

            COUNT(DISTINCT product_id)
                AS unique_products,

            COUNT(*) AS items_sold,

            SUM(price) AS total_sales,

            ROUND(AVG(price), 2)
                AS average_price,

            ROUND(
                SUM(price) * 100 /
                NULLIF(SUM(SUM(price)) OVER (), 0),
                2
            ) AS contribution_pct

        FROM analytics.v_sales
        WHERE {where}

        GROUP BY category
        ORDER BY total_sales DESC
    """, params)

    top_products = read(kpi, f"""
        SELECT
            product_id,
            category,

            COUNT(*) AS units_sold,

            SUM(price) AS total_sales,

            ROUND(AVG(price), 2)
                AS average_price

        FROM analytics.v_sales
        WHERE {where}
        GROUP BY product_id, category
        ORDER BY total_sales DESC
        LIMIT 50
    """, params)

    top_categories = categories.head(10)

    left, right = st.columns(2)

    with left:

        st.subheader("Top Categories by Sales")

        chart(px.bar(
            top_categories.sort_values("total_sales"),
            x="total_sales",
            y="category",
            orientation="h",
            color_discrete_sequence=["#2563EB"]
        ))

    with right:

        st.subheader("Top Categories by Units Sold")

        volume = categories.nlargest(
            10, "items_sold"
        )

        chart(px.bar(
            volume.sort_values("items_sold"),
            x="items_sold",
            y="category",
            orientation="h",
            color_discrete_sequence=["#14B8A6"]
        ))

    st.subheader("Price vs Sales Volume")

    chart(px.scatter(
        top_products,
        x="average_price",
        y="units_sold",
        size="total_sales",
        color="category",
        hover_name="product_id",
        labels={
            "average_price": "Average Price (R$)",
            "units_sold": "Units Sold"
        }
    ))

    st.caption(
        "Scatter chart displays the top 50 products "
        "ranked by sales value."
    )

    st.subheader("Category Contribution")

    st.dataframe(
        categories,
        use_container_width=True,
        hide_index=True
    )

    download(
        categories,
        "category_performance.csv"
    )

    st.subheader("Top Products")

    st.dataframe(
        top_products,
        use_container_width=True,
        hide_index=True
    )

    download(
        top_products,
        "top_products.csv"
    )

    st.subheader("Product Insights")

    if not categories.empty:

        top = categories.iloc[0]

        st.success(
            f"{top['category']} is the highest "
            f"sales-generating category, contributing "
            f"{top['contribution_pct']}% "
            "of filtered merchandise sales."
        )

    st.caption(
        "Product IDs are anonymized in Olist. "
        "Inventory levels, costs and profit "
        "are unavailable in the source dataset."
    )
