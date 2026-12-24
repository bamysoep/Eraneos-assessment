"""Download the Olist CSVs from Kaggle and build a typed DuckDB file."""

from pathlib import Path

import duckdb
import kagglehub

from talk_to_data.config import DB_PATH, KAGGLE_DATASET

# table -> (csv file, {column: type}). Types are explicit so queries never
# need to cast strings. Zip prefixes stay VARCHAR to keep leading zeros.
TABLES: dict[str, tuple[str, dict[str, str]]] = {
    "customers": (
        "olist_customers_dataset.csv",
        {
            "customer_id": "VARCHAR",
            "customer_unique_id": "VARCHAR",
            "customer_zip_code_prefix": "VARCHAR",
            "customer_city": "VARCHAR",
            "customer_state": "VARCHAR",
        },
    ),
    "geolocation": (
        "olist_geolocation_dataset.csv",
        {
            "geolocation_zip_code_prefix": "VARCHAR",
            "geolocation_lat": "DOUBLE",
            "geolocation_lng": "DOUBLE",
            "geolocation_city": "VARCHAR",
            "geolocation_state": "VARCHAR",
        },
    ),
    "order_items": (
        "olist_order_items_dataset.csv",
        {
            "order_id": "VARCHAR",
            "order_item_id": "INTEGER",
            "product_id": "VARCHAR",
            "seller_id": "VARCHAR",
            "shipping_limit_date": "TIMESTAMP",
            "price": "DECIMAL(10,2)",
            "freight_value": "DECIMAL(10,2)",
        },
    ),
    "order_payments": (
        "olist_order_payments_dataset.csv",
        {
            "order_id": "VARCHAR",
            "payment_sequential": "INTEGER",
            "payment_type": "VARCHAR",
            "payment_installments": "INTEGER",
            "payment_value": "DECIMAL(10,2)",
        },
    ),
    "order_reviews": (
        "olist_order_reviews_dataset.csv",
        {
            "review_id": "VARCHAR",
            "order_id": "VARCHAR",
            "review_score": "INTEGER",
            "review_comment_title": "VARCHAR",
            "review_comment_message": "VARCHAR",
            "review_creation_date": "TIMESTAMP",
            "review_answer_timestamp": "TIMESTAMP",
        },
    ),
    "orders": (
        "olist_orders_dataset.csv",
        {
            "order_id": "VARCHAR",
            "customer_id": "VARCHAR",
            "order_status": "VARCHAR",
            "order_purchase_timestamp": "TIMESTAMP",
            "order_approved_at": "TIMESTAMP",
            "order_delivered_carrier_date": "TIMESTAMP",
            "order_delivered_customer_date": "TIMESTAMP",
            "order_estimated_delivery_date": "TIMESTAMP",
        },
    ),
    # "lenght" is the dataset's own spelling; kept so column names match the CSV.
    "products": (
        "olist_products_dataset.csv",
        {
            "product_id": "VARCHAR",
            "product_category_name": "VARCHAR",
            "product_name_lenght": "INTEGER",
            "product_description_lenght": "INTEGER",
            "product_photos_qty": "INTEGER",
            "product_weight_g": "INTEGER",
            "product_length_cm": "INTEGER",
            "product_height_cm": "INTEGER",
            "product_width_cm": "INTEGER",
        },
    ),
    "sellers": (
        "olist_sellers_dataset.csv",
        {
            "seller_id": "VARCHAR",
            "seller_zip_code_prefix": "VARCHAR",
            "seller_city": "VARCHAR",
            "seller_state": "VARCHAR",
        },
    ),
    "product_category_name_translation": (
        "product_category_name_translation.csv",
        {
            "product_category_name": "VARCHAR",
            "product_category_name_english": "VARCHAR",
        },
    ),
}


def load_table(
    con: duckdb.DuckDBPyConnection, name: str, csv: Path, columns: dict[str, str]
) -> int:
    con.execute(
        f"CREATE OR REPLACE TABLE {name} AS "
        "SELECT * FROM read_csv(?, header=true, columns=?)",
        [str(csv), columns],
    )
    row = con.execute(f"SELECT count(*) FROM {name}").fetchone()
    assert row is not None  # count(*) always returns one row
    return row[0]


def main() -> None:
    csv_dir = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for name, (file, columns) in TABLES.items():
        rows = load_table(con, name, csv_dir / file, columns)
        print(f"{name}: {rows} rows")
    con.close()
    print(f"Built {DB_PATH}")


if __name__ == "__main__":
    main()
