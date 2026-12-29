
import streamlit as st

from pathlib import Path

from analytics.kpi_engine import KPIEngine

from dashboards import (
    overview,
    data_quality,
    etl_studio,
    warehouse,
    sales,
    customers,
    products,
    delivery,
    payments,
    sellers,
    feedback,
    forecast
)

st.set_page_config(
    page_title="Retail360 | Business Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


BASE_DIR = Path(__file__).resolve().parent

CSS_FILE = BASE_DIR / "assets" / "style.css"

if CSS_FILE.exists():

    st.markdown(
        f"<style>"
        f"{CSS_FILE.read_text(encoding='utf-8')}"
        f"</style>",
        unsafe_allow_html=True
    )


@st.cache_resource
def get_kpi_engine():

    return KPIEngine()


kpi = get_kpi_engine()


with st.sidebar:

    st.title("Retail360")

    st.caption("Retail Intelligence Platform")

    st.divider()

    page = st.radio(
        "WORKSPACE",
        [
            "Overview",
            "Data Quality",
            "ETL Studio",
            "Data Warehouse",
            "Sales Analytics",
            "Customer Analytics",
            "Product Analytics",
            "Delivery Analytics",
            "Payment Analytics",
            "Seller Analytics",
            "Customer Feedback",
            "Predictive Analytics",
            "Reports"
        ]
    )

    st.divider()

    if st.button("Refresh Analytics"):

        st.cache_data.clear()

        st.session_state.pop(
            "warehouse_preview", None
        )

        st.session_state.pop(
            "warehouse_preview_key", None
        )

        st.rerun()

    st.caption("Developed by Vedika Gupta")

    st.caption("Retail360 • Version 1.0")


try:

    if page == "Overview":

        overview.render(kpi)

    elif page == "Data Quality":

        data_quality.render()

    elif page == "ETL Studio":

        etl_studio.render()

    elif page == "Data Warehouse":

        warehouse.render(kpi)

    elif page == "Sales Analytics":

        sales.render(kpi)

    elif page == "Customer Analytics":

        customers.render(kpi)

    elif page == "Product Analytics":

        products.render(kpi)

    elif page == "Delivery Analytics":

        delivery.render(kpi)

    elif page == "Payment Analytics":

        payments.render(kpi)

    elif page == "Seller Analytics":

        sellers.render(kpi)

    elif page == "Customer Feedback":

        feedback.render(kpi)

    elif page == "Predictive Analytics":

        forecast.render(kpi)

    else:

        st.title(page)

        st.info(
            "This module is currently "
            "under development."
        )

except Exception as error:

    st.error("Unable to load the selected module.")

    with st.expander("Technical error details"):

        st.exception(error)