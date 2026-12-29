
import streamlit as st
import pandas as pd

from io import BytesIO
from pathlib import Path
from datetime import datetime
from xml.sax.saxutils import escape

from openpyxl.styles import (
    Font, PatternFill, Alignment
)

from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

from dashboards.common import (
    read, money, number,
    percentage, period
)


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"


def collect_data(kpi, params):

    sales = read(kpi, """
        SELECT
            COUNT(DISTINCT order_id) AS total_orders,

            COUNT(DISTINCT customer_unique_id)
                AS total_customers,

            COUNT(*) AS items_sold,

            SUM(price) AS total_sales,

            SUM(freight_value) AS total_freight,

            SUM(price) /
                NULLIF(COUNT(DISTINCT order_id), 0)
                AS average_order_value

        FROM analytics.v_sales

        WHERE purchase_date BETWEEN
            :start_date AND :end_date
    """, params)

    monthly = read(kpi, """
        SELECT
            DATE_TRUNC(
                'month', purchase_date
            )::date AS month,

            COUNT(DISTINCT order_id) AS orders,

            COUNT(*) AS items_sold,

            SUM(price) AS total_sales

        FROM analytics.v_sales

        WHERE purchase_date BETWEEN
            :start_date AND :end_date

        GROUP BY 1
        ORDER BY 1
    """, params)

    categories = read(kpi, """
        SELECT
            category,
            COUNT(*) AS items_sold,
            SUM(price) AS total_sales

        FROM analytics.v_sales

        WHERE purchase_date BETWEEN
            :start_date AND :end_date

        GROUP BY category
        ORDER BY total_sales DESC
    """, params)

    customers = read(kpi, """
        WITH purchases AS (

            SELECT
                customer_unique_id,

                COUNT(DISTINCT order_id)
                    AS total_orders,

                SUM(price) AS total_spending

            FROM analytics.v_sales

            WHERE purchase_date BETWEEN
                :start_date AND :end_date

            GROUP BY customer_unique_id
        )

        SELECT

            CASE
                WHEN total_orders > 1
                    THEN 'Repeat Customer'
                ELSE 'One-time Customer'
            END AS customer_type,

            COUNT(*) AS total_customers,

            SUM(total_spending)
                AS total_spending

        FROM purchases
        GROUP BY 1
    """, params)

    states = read(kpi, """
        SELECT
            customer_state AS state,

            COUNT(DISTINCT order_id) AS orders,

            SUM(price) AS total_sales

        FROM analytics.v_sales

        WHERE purchase_date BETWEEN
            :start_date AND :end_date

        GROUP BY customer_state
        ORDER BY total_sales DESC
    """, params)

    sellers = read(kpi, """
        SELECT
            seller_id,
            seller_state,

            COUNT(DISTINCT order_id) AS orders,

            SUM(price) AS total_sales

        FROM analytics.v_sales

        WHERE purchase_date BETWEEN
            :start_date AND :end_date

        GROUP BY seller_id, seller_state
        ORDER BY total_sales DESC
        LIMIT 100
    """, params)

    delivery = read(kpi, """
        SELECT
            delivery_status,
            COUNT(*) AS orders

        FROM warehouse.fact_orders

        WHERE date_key BETWEEN
            :start_key AND :end_key

        GROUP BY delivery_status
        ORDER BY orders DESC
    """, params)

    delivery_summary = read(kpi, """
        SELECT

            COUNT(*) FILTER (
                WHERE order_status = 'delivered'
            ) AS delivered_orders,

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
            ) AS on_time_pct

        FROM warehouse.fact_orders

        WHERE date_key BETWEEN
            :start_key AND :end_key
    """, params)

    payments = read(kpi, """
        SELECT
            p.payment_type,

            COUNT(*) AS transactions,

            SUM(p.payment_value)
                AS total_payment_value

        FROM warehouse.fact_payments p

        JOIN warehouse.fact_orders o
            ON p.order_id = o.order_id

        WHERE o.order_status = 'delivered'

        AND p.date_key BETWEEN
            :start_key AND :end_key

        GROUP BY p.payment_type

        ORDER BY total_payment_value DESC
    """, params)

    reviews = read(kpi, """
        SELECT
            review_score,
            COUNT(*) AS total_reviews

        FROM warehouse.fact_reviews

        WHERE date_key BETWEEN
            :start_key AND :end_key

        GROUP BY review_score
        ORDER BY review_score
    """, params)

    review_summary = read(kpi, """
        SELECT
            COUNT(*) AS total_reviews,

            AVG(review_score) AS average_rating,

            100.0 * COUNT(*) FILTER (
                WHERE review_score >= 4
            ) /
            NULLIF(COUNT(*), 0)
                AS satisfaction_pct

        FROM warehouse.fact_reviews

        WHERE date_key BETWEEN
            :start_key AND :end_key
    """, params)

    s = sales.iloc[0]
    d = delivery_summary.iloc[0]
    r = review_summary.iloc[0]

    summary = pd.DataFrame({

        "Metric": [
            "Total Sales",
            "Delivered Sales Orders",
            "Unique Customers",
            "Items Sold",
            "Average Order Value",
            "Freight Charges",
            "Delivered Orders",
            "On-Time Delivery Rate",
            "Average Customer Rating",
            "Customer Satisfaction"
        ],

        "Value": [
            money(s["total_sales"]),
            number(s["total_orders"]),
            number(s["total_customers"]),
            number(s["items_sold"]),
            money(s["average_order_value"]),
            money(s["total_freight"]),
            number(d["delivered_orders"]),
            percentage(d["on_time_pct"]),
            "N/A" if pd.isna(r["average_rating"])
                else f"{float(r['average_rating']):.2f}/5",
            percentage(r["satisfaction_pct"])
        ]
    })

    data = {
        "Executive Summary": summary,
        "Monthly Sales": monthly,
        "Product Categories": categories,
        "Customer Analysis": customers,
        "Regional Sales": states,
        "Top 100 Sellers": sellers,
        "Delivery Status": delivery,
        "Payment Methods": payments,
        "Customer Ratings": reviews
    }

    for filename, sheet in [

        ("data_profile.csv", "Source Data Profile"),

        ("validation_report.csv", "Validation Rules"),

        ("quality_summary.csv", "Data Quality Summary")

    ]:

        path = REPORT_DIR / filename

        if path.exists():

            try:

                data[sheet] = pd.read_csv(path)

            except pd.errors.EmptyDataError:

                pass

    return data


def safe_excel_value(value):

    if isinstance(value, str):

        if value.startswith(
            ("=", "+", "-", "@")
        ):

            return "'" + value

    return value


def create_excel(data, params):

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        metadata = pd.DataFrame({

            "Field": [
                "Project",
                "Prepared By",
                "Start Date",
                "End Date",
                "Generated At",
                "Currency",
                "Scope",
                "Data Quality Reports"
            ],

            "Value": [
                "Retail360",
                "Vedika Gupta",
                str(params["start_date"]),
                str(params["end_date"]),
                datetime.now().strftime(
                    "%d-%m-%Y %H:%M"
                ),
                "Brazilian Real (BRL)",
                "Sales and payments: delivered orders",
                "Latest complete ETL run, not date-filtered"
            ]
        })

        metadata.to_excel(
            writer,
            sheet_name="Report Information",
            index=False
        )

        for sheet, df in data.items():

            export = df.copy()

            for column in export.columns:

                if (
                    pd.api.types.is_object_dtype(export[column])
                    or pd.api.types.is_string_dtype(export[column])
                ):

                    export[column] = export[
                        column
                    ].map(safe_excel_value)

            export.to_excel(
                writer,
                sheet_name=sheet[:31],
                index=False
            )

        workbook = writer.book

        for worksheet in workbook.worksheets:

            worksheet.freeze_panes = "A2"

            worksheet.auto_filter.ref = (
                worksheet.dimensions
            )

            for cell in worksheet[1]:

                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="172B4D"
                )

                cell.font = Font(
                    bold=True,
                    color="FFFFFF"
                )

                cell.alignment = Alignment(
                    vertical="center"
                )

            worksheet.row_dimensions[1].height = 25

            for column in worksheet.columns:

                max_length = max(

                    len(str(cell.value))
                    if cell.value is not None
                    else 0

                    for cell in column
                )

                letter = get_column_letter(
                    column[0].column
                )

                worksheet.column_dimensions[
                    letter
                ].width = min(max_length + 3, 55)

    output.seek(0)

    return output.getvalue()


def format_pdf_value(value, column):

    if pd.isna(value):
        return "N/A"

    if column in [
        "total_sales",
        "total_spending",
        "total_payment_value"
    ]:

        return money(value)

    return str(value)


def create_pdf(data, params):

    output = BytesIO()

    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    story = []

    story.append(
        Paragraph(
            "Retail360 - Business Performance Report",
            styles["Title"]
        )
    )

    story.append(
        Paragraph(
            "Prepared by Vedika Gupta",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"Purchase period: "
            f"{params['start_date']} to "
            f"{params['end_date']}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"Generated: "
            f"{datetime.now().strftime('%d-%m-%Y %H:%M')}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 18))

    def add_table(title, df, limit=None):

        story.append(
            Paragraph(
                escape(title),
                styles["Heading2"]
            )
        )

        if limit is not None:

            df = df.head(limit)

        if df.empty:

            story.append(
                Paragraph(
                    "No matching records.",
                    styles["Normal"]
                )
            )

            return

        headers = [

            Paragraph(
                escape(
                    str(column)
                    .replace("_", " ")
                    .title()
                ),
                styles["BodyText"]
            )

            for column in df.columns
        ]

        rows = [headers]

        for _, row in df.iterrows():

            values = []

            for column in df.columns:

                value = format_pdf_value(
                    row[column],
                    column
                )

                values.append(
                    Paragraph(
                        escape(value),
                        styles["BodyText"]
                    )
                )

            rows.append(values)

        width = (
            A4[0] - 70
        ) / len(df.columns)

        table = Table(
            rows,
            colWidths=[width] * len(df.columns),
            repeatRows=1
        )

        table.setStyle(TableStyle([

            (
                "BACKGROUND",
                (0, 0), (-1, 0),
                colors.HexColor("#DCE7F5")
            ),

            (
                "GRID",
                (0, 0), (-1, -1),
                0.4,
                colors.HexColor("#CBD5E1")
            ),

            (
                "VALIGN",
                (0, 0), (-1, -1),
                "TOP"
            ),

            (
                "ROWBACKGROUNDS",
                (0, 1), (-1, -1),
                [colors.white, colors.whitesmoke]
            ),

            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1),
                7
            )
        ]))

        story.append(table)

        story.append(Spacer(1, 15))

    add_table(
        "Executive Summary",
        data["Executive Summary"]
    )

    add_table(
        "Monthly Sales",
        data["Monthly Sales"]
    )

    add_table(
        "Top 10 Product Categories",
        data["Product Categories"],
        10
    )

    add_table(
        "Customer Purchase Behaviour",
        data["Customer Analysis"]
    )

    add_table(
        "Top 10 Regions",
        data["Regional Sales"],
        10
    )

    add_table(
        "Delivery Performance",
        data["Delivery Status"]
    )

    add_table(
        "Payment Method Analysis",
        data["Payment Methods"]
    )

    add_table(
        "Customer Rating Distribution",
        data["Customer Ratings"]
    )

    story.append(
        Paragraph(
            "Business Insights",
            styles["Heading2"]
        )
    )

    categories = data["Product Categories"]

    if not categories.empty:

        top = categories.iloc[0]

        insight = (
            f"Leading product category: "
            f"{top['category']}, with "
            f"{money(top['total_sales'])} "
            f"in merchandise sales."
        )

        story.append(
            Paragraph(
                escape(insight),
                styles["BodyText"]
            )
        )

    monthly = data["Monthly Sales"]

    if not monthly.empty:

        best = monthly.loc[
            monthly["total_sales"].idxmax()
        ]

        insight = (
            f"Highest observed monthly sales: "
            f"{best['month']}, with "
            f"{money(best['total_sales'])}."
        )

        story.append(
            Paragraph(
                escape(insight),
                styles["BodyText"]
            )
        )

    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "Source: Olist Brazilian E-Commerce Dataset. "
            "Sales exclude freight and represent delivered "
            "merchandise. Delivery and review analyses "
            "use their respective record populations. "
            "Selected months may be incomplete. "
            "Actual profit cannot be calculated because "
            "product cost data is unavailable.",
            styles["Normal"]
        )
    )

    def footer(canvas, document):

        canvas.saveState()

        canvas.setFont("Helvetica", 9)

        canvas.drawString(
            35, 22, "Retail360 | Business Intelligence"
        )

        canvas.drawRightString(
            A4[0] - 35,
            22,
            f"Page {document.page}"
        )

        canvas.restoreState()

    doc.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer
    )

    output.seek(0)

    return output.getvalue()


def render(kpi):

    st.title("Reports Center")

    st.caption(
        "Generate downloadable business "
        "performance and analytical reports."
    )

    params = period(kpi, "reports")

    if params is None:
        return

    report_key = (
        str(params["start_date"]),
        str(params["end_date"])
    )

    c1, c2 = st.columns(2)

    with c1:

        st.subheader("Excel Report")

        st.write(
            "Detailed multi-sheet report with sales, "
            "customers, sellers, delivery, payments "
            "and data quality results."
        )

    with c2:

        st.subheader("PDF Report")

        st.write(
            "Management-friendly executive summary "
            "with analytical tables and business insights."
        )

    if st.button(
        "Generate Business Reports",
        type="primary"
    ):

        with st.spinner(
            "Collecting analytics and generating reports..."
        ):

            data = collect_data(kpi, params)

            excel = create_excel(data, params)

            pdf = create_pdf(data, params)

            st.session_state["business_report"] = {
                "key": report_key,
                "data": data,
                "excel": excel,
                "pdf": pdf
            }

        st.success("Reports generated successfully!")

    result = st.session_state.get(
        "business_report"
    )

    if result and result["key"] == report_key:

        st.divider()

        st.subheader("Executive Summary")

        st.dataframe(
            result["data"]["Executive Summary"],
            use_container_width=True,
            hide_index=True
        )

        suffix = (
            str(params["start_date"])
            + "_"
            + str(params["end_date"])
        )

        c1, c2 = st.columns(2)

        c1.download_button(
            "Download Excel Report",
            data=result["excel"],
            file_name=f"Retail360_{suffix}.xlsx",
            mime=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            )
        )

        c2.download_button(
            "Download PDF Report",
            data=result["pdf"],
            file_name=f"Retail360_{suffix}.pdf",
            mime="application/pdf"
        )

        st.subheader("Preview Report Sections")

        selected = st.selectbox(
            "Select Section",
            list(result["data"].keys())
        )

        st.dataframe(
            result["data"][selected],
            use_container_width=True,
            hide_index=True
        )

    st.caption(
        "Data quality sheets describe the latest "
        "full ETL run. Other report sections use "
        "the selected purchase date range."
    )
