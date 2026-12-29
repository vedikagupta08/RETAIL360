
import streamlit as st
import pandas as pd


SCHEMAS = ["staging", "warehouse", "analytics"]


def quote_identifier(value):

    return '"' + value.replace('"', '""') + '"'


def get_tables(kpi):

    return kpi.fetch_data("""
        SELECT
            table_schema,
            table_name,
            table_type
        FROM information_schema.tables
        WHERE table_schema IN (
            'staging',
            'warehouse',
            'analytics'
        )
        ORDER BY table_schema, table_name
    """)


def get_columns(kpi, schema, table):

    return kpi.fetch_data("""
        SELECT
            ordinal_position AS position,
            column_name,
            data_type,
            is_nullable,
            column_default
        FROM information_schema.columns
        WHERE table_schema = :schema
        AND table_name = :table
        ORDER BY ordinal_position
    """, {
        "schema": schema,
        "table": table
    })


def get_constraints(kpi, schema, table):

    return kpi.fetch_data("""
        SELECT
            tc.constraint_name,
            tc.constraint_type,
            kcu.column_name
        FROM information_schema.table_constraints tc

        LEFT JOIN information_schema.key_column_usage kcu
            ON tc.constraint_name = kcu.constraint_name
            AND tc.table_schema = kcu.table_schema
            AND tc.table_name = kcu.table_name

        WHERE tc.table_schema = :schema
        AND tc.table_name = :table

        ORDER BY tc.constraint_type, kcu.ordinal_position
    """, {
        "schema": schema,
        "table": table
    })


def get_relationships(kpi):

    return kpi.fetch_data("""
        SELECT
            child.relname AS source_table,
            ca.attname AS foreign_key,
            parent.relname AS referenced_table,
            pa.attname AS referenced_column

        FROM pg_constraint con

        JOIN pg_class child
            ON child.oid = con.conrelid

        JOIN pg_class parent
            ON parent.oid = con.confrelid

        JOIN pg_namespace ns
            ON ns.oid = child.relnamespace

        JOIN LATERAL unnest(
            con.conkey,
            con.confkey
        ) AS keys(source_key, target_key)
            ON TRUE

        JOIN pg_attribute ca
            ON ca.attrelid = child.oid
            AND ca.attnum = keys.source_key

        JOIN pg_attribute pa
            ON pa.attrelid = parent.oid
            AND pa.attnum = keys.target_key

        WHERE con.contype = 'f'
        AND ns.nspname = 'warehouse'

        ORDER BY child.relname, ca.attname
    """)


def render(kpi):

    st.title("Data Warehouse Explorer")

    st.caption(
        "Explore database schemas, dimensional models "
        "and business-ready analytics views."
    )

    tables = get_tables(kpi)

    if tables.empty:

        st.warning("No database objects found.")
        return

    staging = tables[
        tables["table_schema"] == "staging"
    ]

    warehouse = tables[
        tables["table_schema"] == "warehouse"
    ]

    analytics = tables[
        tables["table_schema"] == "analytics"
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric("Staging Tables", len(staging))

    c2.metric("Warehouse Tables", len(warehouse))

    c3.metric("Analytics Views", len(analytics))

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([
        "Schema Explorer",
        "Table Explorer",
        "Star Schema",
        "Relationships"
    ])

    # -----------------------------
    # TAB 1: SCHEMA EXPLORER
    # -----------------------------

    with tab1:

        st.subheader("Database Schemas")

        descriptions = {
            "staging":
                "Cleaned and validated source datasets.",

            "warehouse":
                "Structured fact and dimension tables.",

            "analytics":
                "Reusable business analytics SQL views."
        }

        for schema in SCHEMAS:

            with st.expander(
                schema.upper(),
                expanded=True
            ):

                st.write(descriptions[schema])

                selected_tables = tables[
                    tables["table_schema"] == schema
                ]

                st.dataframe(
                    selected_tables[
                        ["table_name", "table_type"]
                    ],
                    use_container_width=True,
                    hide_index=True
                )

    # -----------------------------
    # TAB 2: TABLE EXPLORER
    # -----------------------------

    with tab2:

        st.subheader("Explore Database Tables")

        available_schemas = [
            schema for schema in SCHEMAS
            if schema in tables["table_schema"].values
        ]

        selected_schema = st.selectbox(
            "Select Schema",
            available_schemas
        )

        available_tables = tables[
            tables["table_schema"] == selected_schema
        ]

        selected_table = st.selectbox(
            "Select Table or View",
            available_tables["table_name"].tolist()
        )

        selected_object = available_tables[
            available_tables["table_name"]
            == selected_table
        ].iloc[0]

        qualified_name = (
            quote_identifier(selected_schema)
            + "."
            + quote_identifier(selected_table)
        )

        st.info(
            f"Selected: "
            f"{selected_schema}.{selected_table}"
        )

        col1, col2 = st.columns(2)

        columns = get_columns(
            kpi,
            selected_schema,
            selected_table
        )

        col1.metric("Total Columns", len(columns))

        col2.metric(
            "Object Type",
            selected_object["table_type"]
        )

        if selected_object["table_type"] == "BASE TABLE":

            if st.button("Calculate Record Count"):

                count = kpi.fetch_data(
                    f"""
                    SELECT COUNT(*) AS total_records
                    FROM {qualified_name}
                    """
                )

                st.metric(
                    "Total Records",
                    f"{int(count.iloc[0, 0]):,}"
                )

        st.subheader("Column Information")

        st.dataframe(
            columns,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Constraints")

        constraints = get_constraints(
            kpi,
            selected_schema,
            selected_table
        )

        if constraints.empty:

            st.info(
                "No table constraints are defined "
                "for this object."
            )

        else:

            st.dataframe(
                constraints,
                use_container_width=True,
                hide_index=True
            )

        st.subheader("Data Preview")

        limit = st.select_slider(
            "Number of records",
            options=[10, 25, 50, 100, 250, 500],
            value=100
        )

        preview_key = (
            selected_schema,
            selected_table,
            limit
        )

        if st.button(
            "Load Data Preview",
            type="primary"
        ):

            with st.spinner("Fetching records..."):

                preview = kpi.fetch_data(
                    f"""
                    SELECT *
                    FROM {qualified_name}
                    LIMIT :limit
                    """,
                    {"limit": limit}
                )

                st.session_state[
                    "warehouse_preview"
                ] = preview

                st.session_state[
                    "warehouse_preview_key"
                ] = preview_key

        if (
            st.session_state.get(
                "warehouse_preview_key"
            ) == preview_key
        ):

            preview = st.session_state[
                "warehouse_preview"
            ]

            st.dataframe(
                preview,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download Data Preview",
                data=preview.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name=f"{selected_table}_preview.csv",
                mime="text/csv"
            )

    # -----------------------------
    # TAB 3: STAR SCHEMA
    # -----------------------------

    with tab3:

        st.subheader("Dimensional Data Model")

        dimensions = warehouse[
            warehouse["table_name"].str.startswith(
                "dim_"
            )
        ]

        facts = warehouse[
            warehouse["table_name"].str.startswith(
                "fact_"
            )
        ]

        c1, c2 = st.columns(2)

        c1.metric(
            "Dimension Tables",
            len(dimensions)
        )

        c2.metric(
            "Fact Tables",
            len(facts)
        )

        st.markdown("### Dimension Tables")

        dimension_descriptions = {
            "dim_customer": "Customer and location details",
            "dim_product": "Product and category information",
            "dim_seller": "Seller details",
            "dim_date": "Calendar and time dimensions"
        }

        for table in dimensions["table_name"]:

            with st.expander(table):

                st.write(
                    dimension_descriptions.get(
                        table,
                        "Dimension table"
                    )
                )

                st.dataframe(
                    get_columns(
                        kpi, "warehouse", table
                    ),
                    use_container_width=True,
                    hide_index=True
                )

        st.markdown("### Fact Tables")

        fact_descriptions = {
            "fact_orders": "One row per order",
            "fact_sales": "One row per order item",
            "fact_payments": "One row per payment record",
            "fact_reviews": "One row per review record"
        }

        for table in facts["table_name"]:

            with st.expander(table):

                st.write(
                    fact_descriptions.get(
                        table,
                        "Fact table"
                    )
                )

                st.dataframe(
                    get_columns(
                        kpi, "warehouse", table
                    ),
                    use_container_width=True,
                    hide_index=True
                )

        st.info(
            "The warehouse uses shared dimension tables "
            "and multiple fact tables, forming a "
            "fact constellation model."
        )

    # -----------------------------
    # TAB 4: RELATIONSHIPS
    # -----------------------------

    with tab4:

        st.subheader("Foreign Key Relationships")

        relationships = get_relationships(kpi)

        if relationships.empty:

            st.warning(
                "No foreign key relationships found."
            )

        else:

            st.metric(
                "Foreign Key Column Mappings",
                len(relationships)
            )

            st.dataframe(
                relationships,
                use_container_width=True,
                hide_index=True
            )

            for _, row in relationships.iterrows():

                st.markdown(
                    f"**{row['source_table']}**"
                    f" ({row['foreign_key']})"
                    f" → "
                    f"**{row['referenced_table']}**"
                    f" ({row['referenced_column']})"
                )

            st.download_button(
                "Download Relationship Report",
                data=relationships.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="warehouse_relationships.csv",
                mime="text/csv"
            )

    st.caption(
        "Connected to PostgreSQL | "
        "Read-only warehouse exploration"
    )
