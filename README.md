
# Retail360 — Retail Intelligence & Business Analytics Platform

Retail360 is an end-to-end data analytics and data engineering platform that transforms raw e-commerce data into actionable business insights through automated ETL pipelines, dimensional data warehousing, interactive dashboards and predictive analytics.

## Project Highlights

- Processed 9 interconnected real-world e-commerce datasets.
- Extracted over 1.55 million source records.
- Removed 261,831 exact duplicate records.
- Validated approximately 1.29 million transformed records.
- Designed a PostgreSQL data warehouse with 4 dimension tables and 4 fact tables.
- Developed 12 reusable SQL analytics views.
- Implemented interactive business analytics dashboards.
- Developed NLP-based customer review classification.
- Implemented time-series forecasting and model evaluation.
- Added Excel and PDF business report generation.

## Features

| Module | Functionality |
|---|---|
| Business Overview | Business KPIs and performance insights |
| Data Quality | Missing values, duplicates and validation reports |
| ETL Studio | Automated pipeline execution and monitoring |
| Warehouse Explorer | Schemas, tables, constraints and relationships |
| Sales Analytics | Sales trends, revenue and regional performance |
| Customer Analytics | Purchase behaviour and RFM indicators |
| Product Analytics | Category and product performance |
| Delivery Analytics | Delivery delays and logistics analysis |
| Payment Analytics | Payment methods and instalment patterns |
| Seller Analytics | Seller performance and sales contribution |
| Customer Feedback | Ratings and NLP sentiment classification |
| Predictive Analytics | Sales and order forecasting |
| Reports | Downloadable Excel and PDF reports |

## Technology Stack

- Python
- SQL
- PostgreSQL
- Pandas and NumPy
- SQLAlchemy
- ETL and Data Warehousing
- Streamlit
- Plotly
- Scikit-learn
- Statsmodels
- Openpyxl
- ReportLab
- Power BI, DAX and Power Query (BI integration)

## System Architecture

Raw CSV Datasets
        |
        v
Data Extraction and Profiling
        |
        v
Data Transformation and Validation
        |
        v
PostgreSQL Staging Schema
        |
        v
Dimensional Data Warehouse
        |
        v
SQL Analytics Views
        |
        v
Streamlit / Predictive Analytics / BI Reports

## Dataset

This project uses the Brazilian E-Commerce Public Dataset by Olist.

Dataset source:
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

The original datasets are not included in this repository.

Download and extract all nine CSV files into the data/raw directory.

## Installation

Create a Python virtual environment:

    python -m venv venv

Activate on Windows:

    venv\Scripts\activate

Install dependencies:

    python -m pip install -r requirements.txt

Create a PostgreSQL database named retail360.

Copy .env.example to .env and configure your
PostgreSQL credentials and port.

## ETL and Database Setup

For a fresh installation, execute the following
commands from the project root directory:

    python -m etl.pipeline
    python -m etl.load
    python -m database.warehouse
    python -m database.populate
    python -m database.create_views

Note: Warehouse creation and loading scripts use
a full-refresh strategy. Do not run them against
unrelated or production databases.

## Launch Application

    python -m streamlit run app.py

Open http://localhost:8501 in your browser.

## Machine Learning

Customer feedback classification:

- Character-level TF-IDF
- Logistic Regression
- Group-based train-test split
- Accuracy, precision, recall and macro F1-score

Predictive analytics:

- Naive forecasting baseline
- Holt's damped trend method
- Chronological train-test evaluation
- MAE and RMSE
- Model comparison and selection

## Data Quality

The ETL pipeline performs:

- Duplicate detection
- Missing value analysis
- Date standardization
- Data type conversion
- Business rule validation
- Referential integrity checks

The validation pass rate represents compliance
with implemented rules, not absolute data accuracy.

## Limitations

- Historical Olist data from 2016–2018.
- All monetary values are in Brazilian Real (BRL).
- Actual profit and inventory data are unavailable.
- Sentiment labels are derived from review ratings.
- Forecasts are historical-model estimates.

## Future Enhancements

- Incremental ETL processing
- Cloud data warehouse integration
- User-uploaded dataset support
- Advanced forecasting and anomaly detection
- Scheduled pipeline orchestration

## Author

Vedika Gupta

B.Tech Computer Science and Engineering (Data Science)

Amity University Madhya Pradesh
