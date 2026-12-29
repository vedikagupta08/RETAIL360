
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from statsmodels.tsa.holtwinters import Holt

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)

from dashboards.common import (
    read, money, number,
    period, sales_scope,
    chart, download
)


def generate_forecast(series, horizon, method):

    if method == "Naive Baseline":

        predictions = np.repeat(
            float(series.iloc[-1]),
            horizon
        )

    elif method == "Holt Damped Trend":

        model = Holt(
            series,
            damped_trend=True,
            initialization_method="estimated"
        )

        fitted = model.fit(
            optimized=True
        )

        predictions = fitted.forecast(horizon)

    else:

        raise ValueError("Unknown forecast model.")

    predictions = np.asarray(
        predictions,
        dtype=float
    )

    if not np.isfinite(predictions).all():

        raise ValueError(
            "Model produced invalid predictions."
        )

    return np.maximum(predictions, 0)


def evaluate_models(series, test_size):

    train = series.iloc[:-test_size]

    test = series.iloc[-test_size:]

    results = []

    comparison = pd.DataFrame({
        "Week": test.index,
        "Actual": test.values
    })

    for method in [
        "Naive Baseline",
        "Holt Damped Trend"
    ]:

        try:

            predictions = generate_forecast(
                train,
                test_size,
                method
            )

            mae = mean_absolute_error(
                test,
                predictions
            )

            rmse = np.sqrt(
                mean_squared_error(
                    test,
                    predictions
                )
            )

            comparison[method] = predictions

            results.append({
                "Model": method,
                "MAE": mae,
                "RMSE": rmse
            })

        except Exception as error:

            st.warning(
                f"{method} could not be evaluated: "
                f"{error}"
            )

    results = pd.DataFrame(results)

    if results.empty:

        raise ValueError(
            "No forecasting model could be evaluated."
        )

    results = results.sort_values(
        "MAE"
    ).reset_index(drop=True)

    return results, comparison


def render(kpi):

    st.title("Predictive Analytics")

    st.caption(
        "Forecast future business performance "
        "using historical retail data."
    )

    params = period(kpi, "forecast")

    if params is None:
        return

    where, params = sales_scope(
        kpi,
        params,
        "forecast",
        show_state=True,
        show_category=True
    )

    metric = st.radio(
        "Select Forecast Target",
        ["Sales Value", "Order Demand"],
        horizontal=True
    )

    horizon = st.select_slider(
        "Forecast Horizon",
        options=[4, 8, 12],
        value=4,
        format_func=lambda value: f"{value} weeks"
    )

    # Keep only complete calendar weeks

    start = pd.Timestamp(
        params["start_date"]
    )

    end = pd.Timestamp(
        params["end_date"]
    )

    first_monday = start + pd.Timedelta(
        days=(-start.weekday()) % 7
    )

    last_sunday = end - pd.Timedelta(
        days=(end.weekday() + 1) % 7
    )

    last_monday = last_sunday - pd.Timedelta(
        days=6
    )

    if last_monday < first_monday:

        st.warning(
            "Select a longer period containing full weeks."
        )

        return

    params["start_date"] = first_monday.date()
    params["end_date"] = last_sunday.date()

    history = read(kpi, f"""
        SELECT

            DATE_TRUNC(
                'week', purchase_date
            )::date AS week,

            SUM(price) AS total_sales,

            COUNT(DISTINCT order_id)
                AS total_orders

        FROM analytics.v_sales

        WHERE {where}

        GROUP BY 1
        ORDER BY 1
    """, params)

    if history.empty:

        st.warning(
            "No historical data is available "
            "for the selected filters."
        )

        return

    history["week"] = pd.to_datetime(
        history["week"]
    )

    history = history.set_index("week")

    full_index = pd.date_range(
        start=first_monday,
        end=last_monday,
        freq="W-MON"
    )

    column = (
        "total_sales"
        if metric == "Sales Value"
        else "total_orders"
    )

    series = (
        history[column]
        .astype(float)
        .reindex(full_index, fill_value=0)
        .fillna(0)
    )

    series.index.name = "Week"

    if len(series) < 16:

        st.warning(
            "At least 16 complete weeks are needed "
            "for the train-test evaluation."
        )

        return

    if series.sum() <= 0:

        st.warning(
            "Insufficient historical demand "
            "for forecasting."
        )

        return

    max_test = min(12, len(series) // 3)

    test_size = st.slider(
        "Validation Period (Weeks)",
        min_value=4,
        max_value=max_test,
        value=min(8, max_test)
    )

    st.subheader("Historical Performance")

    historical = pd.DataFrame({
        "Week": series.index,
        "Value": series.values
    })

    unit = (
        "Sales (R$)"
        if metric == "Sales Value"
        else "Delivered Orders"
    )

    chart(px.line(
        historical,
        x="Week",
        y="Value",
        markers=True,
        labels={"Value": unit},
        color_discrete_sequence=["#2563EB"]
    ))

    with st.spinner(
        "Evaluating forecasting models..."
    ):

        results, comparison = evaluate_models(
            series,
            test_size
        )

    selected_model = results.iloc[0]["Model"]

    best_mae = results.iloc[0]["MAE"]

    best_rmse = results.iloc[0]["RMSE"]

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Selected Model",
        selected_model
    )

    c2.metric(
        "Validation MAE",
        f"{best_mae:,.2f}"
    )

    c3.metric(
        "Validation RMSE",
        f"{best_rmse:,.2f}"
    )

    st.subheader("Model Performance Comparison")

    st.dataframe(
        results,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "The model with the lowest MAE on the "
        "historical holdout period is selected."
    )

    st.subheader("Actual vs Predicted — Validation")

    comparison_long = comparison.melt(
        id_vars="Week",
        var_name="Series",
        value_name="Value"
    )

    chart(px.line(
        comparison_long,
        x="Week",
        y="Value",
        color="Series",
        markers=True,
        labels={"Value": unit}
    ))

    # Refit selected model using all historical data

    try:

        future_values = generate_forecast(
            series,
            horizon,
            selected_model
        )

    except Exception:

        st.warning(
            "The selected model failed during refitting. "
            "Using the naive baseline instead."
        )

        selected_model = "Naive Baseline"

        future_values = generate_forecast(
            series,
            horizon,
            selected_model
        )

    future_index = pd.date_range(
        start=series.index[-1] + pd.Timedelta(days=7),
        periods=horizon,
        freq="W-MON"
    )

    forecast = pd.DataFrame({
        "Week": future_index,

        "Predicted Value": future_values
    })

    if metric == "Order Demand":

        forecast["Predicted Value"] = (
            forecast["Predicted Value"]
            .round()
            .astype(int)
        )

    else:

        forecast["Predicted Value"] = (
            forecast["Predicted Value"].round(2)
        )

    st.subheader(
        f"Next {horizon} Weeks Forecast"
    )

    total = forecast["Predicted Value"].sum()

    average = forecast["Predicted Value"].mean()

    c1, c2 = st.columns(2)

    if metric == "Sales Value":

        c1.metric(
            "Forecasted Total Sales",
            money(total)
        )

        c2.metric(
            "Average Weekly Sales",
            money(average)
        )

    else:

        c1.metric(
            "Forecasted Total Orders",
            number(total)
        )

        c2.metric(
            "Average Weekly Orders",
            f"{average:.1f}"
        )

    actual_plot = historical.copy()

    actual_plot["Series"] = "Historical"

    future_plot = pd.DataFrame({

        "Week": [series.index[-1]]
            + future_index.tolist(),

        "Value": [series.iloc[-1]]
            + forecast["Predicted Value"].tolist(),

        "Series": "Forecast"
    })

    combined = pd.concat(
        [actual_plot, future_plot],
        ignore_index=True
    )

    chart(px.line(
        combined,
        x="Week",
        y="Value",
        color="Series",
        markers=True,

        color_discrete_map={
            "Historical": "#2563EB",
            "Forecast": "#F59E0B"
        },

        labels={"Value": unit}
    ))

    st.subheader("Forecast Report")

    st.dataframe(
        forecast,
        use_container_width=True,
        hide_index=True
    )

    download(
        forecast,
        "predictive_analytics_forecast.csv"
    )

    st.subheader("Forecast Insights")

    st.info(
        f"{selected_model} generated the displayed "
        f"{horizon}-week forecast."
    )

    st.warning(
        "Forecasts are estimates based on historical "
        "patterns. Promotions, business changes and "
        "external events may affect future results."
    )

    st.caption(
        "Forecast dates follow the selected historical "
        "period, not today's date. The Olist dataset is "
        "historical, and its final weeks may be affected "
        "by data collection boundaries. No prediction "
        "intervals are currently calculated."
    )
