
import pandas as pd
from sqlalchemy import text

from database.connection import get_engine


class KPIEngine:

    def __init__(self):
        self.engine = get_engine()

    
    def fetch_data(self, query, params=None):

        with self.engine.begin() as connection:

            connection.execute(
                text("SET LOCAL max_parallel_workers_per_gather = 0")
            )

            connection.execute(
                text("SET LOCAL work_mem = '2MB'")
            )

            connection.execute(
                text("SET LOCAL hash_mem_multiplier = 1.0")
            )

            return pd.read_sql(
                text(query),
                connection,
                params=params or {}
            )

    def get_summary(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_kpi_summary
        """)

    def get_monthly_sales(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_monthly_sales
            ORDER BY sales_month
        """)

    def get_category_sales(self, limit=10):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_category_sales
            ORDER BY total_sales DESC
            LIMIT :limit
        """, {"limit": limit})

    def get_customer_summary(self):

        return self.fetch_data("""
            SELECT
                customer_type,
                COUNT(*) AS total_customers,
                ROUND(SUM(total_spending), 2)
                    AS total_spending
            FROM analytics.v_customer_analytics
            GROUP BY customer_type
        """)

    def get_top_customers(self, limit=10):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_customer_analytics
            ORDER BY total_spending DESC
            LIMIT :limit
        """, {"limit": limit})

    def get_delivery_summary(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_delivery_summary
        """)

    def get_payment_analysis(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_payment_analysis
            ORDER BY total_payment_value DESC
        """)

    def get_seller_performance(self, limit=10):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_seller_performance
            ORDER BY total_sales DESC
            LIMIT :limit
        """, {"limit": limit})

    def get_review_summary(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_review_summary
        """)

    def get_state_sales(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_state_sales
            ORDER BY total_sales DESC
        """)

    def get_order_status(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_order_status
            ORDER BY total_orders DESC
        """)

    def get_rating_distribution(self):

        return self.fetch_data("""
            SELECT *
            FROM analytics.v_rating_distribution
            ORDER BY review_score
        """)

    def close(self):

        self.engine.dispose()


if __name__ == "__main__":

    kpi = KPIEngine()

    try:

        print("\nRETAIL360 BUSINESS KPI SUMMARY\n")

        print(kpi.get_summary().T)

        print("\nTOP 5 PRODUCT CATEGORIES\n")

        print(
            kpi.get_category_sales(5).to_string(
                index=False
            )
        )

        print("\nDELIVERY PERFORMANCE\n")

        print(kpi.get_delivery_summary().T)

        print("\nCUSTOMER SATISFACTION\n")

        print(kpi.get_review_summary().T)

        print("\nKPI Engine Working Successfully!")

    finally:

        kpi.close()
