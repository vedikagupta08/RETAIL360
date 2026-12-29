
import streamlit as st
import pandas as pd
import plotly.express as px

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    classification_report
)

from dashboards.common import (
    read, number, percentage,
    period, chart, download
)


def train_sentiment_model(data):

    data = data.dropna(
        subset=["review_text", "sentiment", "order_id"]
    ).copy()

    data["review_text"] = (
        data["review_text"].str.strip()
    )

    data = data[
        data["review_text"].ne("")
    ]

    data = data.drop_duplicates(
        subset=["review_text"]
    )

    if len(data) < 100:

        raise ValueError(
            "Insufficient written reviews for training."
        )

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.2,
        random_state=42
    )

    train_idx, test_idx = next(
        splitter.split(
            data,
            groups=data["order_id"]
        )
    )

    train = data.iloc[train_idx]
    test = data.iloc[test_idx]

    expected_labels = {
        "Positive", "Neutral", "Negative"
    }

    if (
        set(train["sentiment"]) != expected_labels
        or set(test["sentiment"]) != expected_labels
    ):

        raise ValueError(
            "Select a larger date range so all "
            "three sentiment classes are represented."
        )

    model = Pipeline([

        (
            "tfidf",

            TfidfVectorizer(
                analyzer="char",
                ngram_range=(3, 5),
                max_features=15000,
                min_df=2,
                sublinear_tf=True
            )
        ),

        (
            "classifier",

            LogisticRegression(
                max_iter=500,
                class_weight="balanced",
                random_state=42
            )
        )
    ])

    model.fit(
        train["review_text"],
        train["sentiment"]
    )

    predictions = model.predict(
        test["review_text"]
    )

    report = classification_report(
        test["sentiment"],
        predictions,
        output_dict=True,
        zero_division=0
    )

    return {
        "model": model,

        "accuracy": accuracy_score(
            test["sentiment"],
            predictions
        ),

        "macro_f1": f1_score(
            test["sentiment"],
            predictions,
            average="macro"
        ),

        "training_records": len(train),

        "testing_records": len(test),

        "report": pd.DataFrame(report).T
    }


def render(kpi):

    st.title("Customer Feedback")

    st.caption(
        "Explore customer satisfaction, "
        "review ratings and text-based sentiment."
    )

    params = period(kpi, "feedback")

    if params is None:
        return

    summary = read(kpi, """
        SELECT
            COUNT(*) AS total_reviews,

            AVG(review_score) AS average_rating,

            COUNT(*) FILTER (
                WHERE review_score >= 4
            ) AS positive_reviews,

            COUNT(*) FILTER (
                WHERE review_score = 3
            ) AS neutral_reviews,

            COUNT(*) FILTER (
                WHERE review_score <= 2
            ) AS negative_reviews,

            COUNT(*) FILTER (
                WHERE has_written_review = TRUE
            ) AS written_reviews,

            100.0 * COUNT(*) FILTER (
                WHERE review_score >= 4
            ) /
            NULLIF(COUNT(*), 0)
                AS satisfaction_pct

        FROM warehouse.fact_reviews

        WHERE date_key BETWEEN
            :start_key AND :end_key
    """, params).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Reviews",
        number(summary["total_reviews"])
    )

    rating = summary["average_rating"]

    c2.metric(
        "Average Rating",
        "N/A" if pd.isna(rating)
        else f"{float(rating):.2f} / 5"
    )

    c3.metric(
        "Customer Satisfaction",
        percentage(summary["satisfaction_pct"])
    )

    c4.metric(
        "Written Reviews",
        number(summary["written_reviews"])
    )

    if summary["total_reviews"] == 0:

        st.warning("No reviews in the selected period.")
        return

    tab1, tab2, tab3 = st.tabs([
        "Rating Analytics",
        "Review Explorer",
        "NLP Sentiment Model"
    ])

    # -----------------------------
    # RATING ANALYTICS
    # -----------------------------

    with tab1:

        ratings = read(kpi, """
            SELECT
                review_score,
                COUNT(*) AS total_reviews

            FROM warehouse.fact_reviews

            WHERE date_key BETWEEN
                :start_key AND :end_key

            GROUP BY review_score
            ORDER BY review_score
        """, params)

        sentiment = pd.DataFrame({
            "Sentiment": [
                "Positive",
                "Neutral",
                "Negative"
            ],
            "Reviews": [
                summary["positive_reviews"],
                summary["neutral_reviews"],
                summary["negative_reviews"]
            ]
        })

        left, right = st.columns(2)

        with left:

            st.subheader("Rating Distribution")

            chart(px.bar(
                ratings,
                x="review_score",
                y="total_reviews",
                color_discrete_sequence=["#2563EB"]
            ))

        with right:

            st.subheader("Rating-Based Sentiment")

            chart(px.pie(
                sentiment,
                names="Sentiment",
                values="Reviews",
                hole=0.55,
                color="Sentiment",
                color_discrete_map={
                    "Positive": "#10B981",
                    "Neutral": "#F59E0B",
                    "Negative": "#EF4444"
                }
            ))

        relation = read(kpi, """
            SELECT
                o.delivery_status,

                COUNT(*) AS reviews,

                ROUND(AVG(r.review_score), 2)
                    AS average_rating

            FROM warehouse.fact_reviews r

            JOIN warehouse.fact_orders o
                ON r.order_id = o.order_id

            WHERE r.date_key BETWEEN
                :start_key AND :end_key

            GROUP BY o.delivery_status

            ORDER BY average_rating DESC
        """, params)

        st.subheader("Delivery Status vs Customer Rating")

        chart(px.bar(
            relation,
            x="delivery_status",
            y="average_rating",
            color_discrete_sequence=["#6366F1"]
        ))

        st.caption(
            "This analysis shows an association "
            "between delivery status and ratings, "
            "not a proven causal relationship."
        )

        st.dataframe(
            relation,
            use_container_width=True,
            hide_index=True
        )

        download(
            ratings,
            "customer_rating_report.csv"
        )

    # -----------------------------
    # REVIEW EXPLORER
    # -----------------------------

    with tab2:

        st.subheader("Explore Customer Reviews")

        selected_rating = st.selectbox(
            "Filter by Rating",
            ["All", 1, 2, 3, 4, 5]
        )

        keyword = st.text_input(
            "Search review text"
        )

        condition = ""

        filters = params.copy()

        if selected_rating != "All":

            condition += " AND review_score = :rating"

            filters["rating"] = selected_rating

        if keyword.strip():

            condition += """
                AND review_comment_message
                ILIKE :keyword
            """

            filters["keyword"] = (
                "%" + keyword.strip() + "%"
            )

        reviews = read(kpi, f"""
            SELECT
                review_score,

                review_comment_title,

                review_comment_message,

                review_creation_date

            FROM warehouse.fact_reviews

            WHERE date_key BETWEEN
                :start_key AND :end_key

            AND has_written_review = TRUE

            {condition}

            ORDER BY review_creation_date DESC
            LIMIT 100
        """, filters)

        st.caption(
            "Showing up to 100 matching written reviews."
        )

        st.dataframe(
            reviews,
            use_container_width=True,
            hide_index=True
        )

        download(
            reviews,
            "review_preview.csv"
        )

    # -----------------------------
    # NLP SENTIMENT MODEL
    # -----------------------------

    with tab3:

        st.subheader("Train a Sentiment Classifier")

        st.info(
            "This model learns from review text using "
            "star ratings as approximate sentiment labels. "
            "It is not trained on independently "
            "annotated sentiment data."
        )

        model_key = (
            str(params["start_date"]),
            str(params["end_date"])
        )

        if st.button(
            "Train NLP Model",
            type="primary"
        ):

            with st.spinner(
                "Loading reviews and training model..."
            ):

                data = read(kpi, """
                    SELECT
                        order_id,

                        review_comment_message
                            AS review_text,

                        CASE
                            WHEN review_score >= 4
                                THEN 'Positive'
                            WHEN review_score <= 2
                                THEN 'Negative'
                            ELSE 'Neutral'
                        END AS sentiment

                    FROM warehouse.fact_reviews

                    WHERE has_written_review = TRUE

                    AND date_key BETWEEN
                        :start_key AND :end_key

                    AND NULLIF(
                        BTRIM(review_comment_message),
                        ''
                    ) IS NOT NULL

                    ORDER BY MD5(
                        COALESCE(review_id, '')
                        || order_id
                    )

                    LIMIT 12000
                """, params)

                try:

                    results = train_sentiment_model(data)

                    st.session_state[
                        "sentiment_results"
                    ] = results

                    st.session_state[
                        "sentiment_key"
                    ] = model_key

                    st.success("Model training completed.")

                except ValueError as error:

                    st.warning(str(error))

        if (
            st.session_state.get("sentiment_key")
            == model_key
        ):

            result = st.session_state[
                "sentiment_results"
            ]

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Test Accuracy",
                percentage(result["accuracy"] * 100)
            )

            c2.metric(
                "Macro F1",
                f"{result['macro_f1']:.3f}"
            )

            c3.metric(
                "Training Records",
                number(result["training_records"])
            )

            c4.metric(
                "Testing Records",
                number(result["testing_records"])
            )

            st.subheader("Classification Report")

            st.dataframe(
                result["report"],
                use_container_width=True
            )

            st.subheader("Test a New Review")

            user_review = st.text_area(
                "Enter a Portuguese customer review",
                placeholder="Produto excelente, chegou rápido!"
            )

            if st.button("Predict Sentiment"):

                if not user_review.strip():

                    st.warning("Enter a review first.")

                else:

                    prediction = result["model"].predict(
                        [user_review]
                    )[0]

                    if prediction == "Positive":

                        st.success(
                            "Predicted sentiment: Positive"
                        )

                    elif prediction == "Negative":

                        st.error(
                            "Predicted sentiment: Negative"
                        )

                    else:

                        st.info(
                            "Predicted sentiment: Neutral"
                        )

    st.caption(
        "Rating-based metrics use review records "
        "associated with selected purchase dates. "
        "Text-model predictions are approximate."
    )
