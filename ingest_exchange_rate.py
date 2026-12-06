
"""
Naijastores Currency Exchange Rate Ingestor

What does it do?
1. Fetches the USD to NGN exchange rate from ExchangeRate-API.
2. Extracts and validates the exchange rate.
3. Records when the data was fetched.
4. Loads the exchange rate into PostgreSQL.

Target table: exchange_rates
"""

import argparse
import sys
import os

from datetime import datetime, timezone

import requests
import psycopg2
from dotenv import load_dotenv


# Load environment variables from .env
load_dotenv()


# API endpoint
API_URL = "https://open.er-api.com/v6/latest"


# SQL statement to create the exchange_rates table
CREATE_TABLE_SQL = """
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.exchange_rates (
    id              SERIAL PRIMARY KEY,
    base_currency   VARCHAR(3) NOT NULL,
    quote_currency  VARCHAR(3) NOT NULL,
    rate            NUMERIC(14, 6) NOT NULL,
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    source          VARCHAR(60) NOT NULL DEFAULT 'open.er-api.com'
);
"""


# SQL statement to insert exchange rate data
INSERT_SQL = """
INSERT INTO raw.exchange_rates
(base_currency, quote_currency, rate, fetched_at, source)
VALUES (%s, %s, %s, %s, %s)
"""


def fetch_rate(base_currency: str, quote_currency: str) -> dict:
    """
    Fetches the exchange rate from ExchangeRate-API.
    """

    resp = requests.get(
        f"{API_URL}/{base_currency}",
        timeout=20,
    )

    resp.raise_for_status()

    data = resp.json()

    # Check whether the API request was successful
    if data.get("result") != "success":
        raise ValueError(
            f"API request was unsuccessful: {data}"
        )

    # Check whether the API returned exchange rates
    if "rates" not in data:
        raise ValueError(
            f"API response does not contain rates: {data}"
        )

    # Check whether the requested currency exists
    if quote_currency not in data["rates"]:
        raise ValueError(
            f"{quote_currency} not found in API response"
        )

    # Extract the exchange rate
    rate = data["rates"][quote_currency]

    # Validate the exchange rate
    if not isinstance(rate, (int, float)) or rate <= 0:
        raise ValueError(f"Invalid exchange rate: {rate}")

    return {
        "base": data["base_code"],
        "quote": quote_currency,
        "rate": rate,
        "date": data.get("time_last_update_utc"),
    }


def load_to_postgres(
    dsn: str,
    base_currency: str,
    quote_currency: str,
    rate: float,
    fetched_at: datetime,
):
    """
    Creates the table if it does not exist
    and inserts the exchange rate into PostgreSQL.
    """

    conn = psycopg2.connect(dsn)

    try:
        with conn:
            with conn.cursor() as cur:

                # Create the table if it does not exist
                cur.execute(CREATE_TABLE_SQL)

                # Insert exchange rate data
                cur.execute(
                    INSERT_SQL,
                    (
                        base_currency,
                        quote_currency,
                        rate,
                        fetched_at,
                        "open.er-api.com",
                    ),
                )

    finally:
        conn.close()


def main():

    # Read command-line arguments
    parser = argparse.ArgumentParser(
        description="Naijastores Currency Exchange Rate Ingestor"
    )

    parser.add_argument(
        "--base_currency",
        default="USD",
        help="Base currency (default: USD)",
    )

    parser.add_argument(
        "--quote_currency",
        default="NGN",
        help="Quote currency (default: NGN)",
    )

    parser.add_argument(
        "--dsn",
        default=os.getenv("POSTGRES_DSN"),
        help="PostgreSQL connection string",
    )

    args = parser.parse_args()

    # Check whether database credentials are available
    if not args.dsn:
        print(
            "ERROR: POSTGRES_DSN not found. Check your .env file.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(
        f"Fetching {args.base_currency} to "
        f"{args.quote_currency} exchange rate"
    )

    # EXTRACT: Fetch exchange rate from API
    try:

        data = fetch_rate(
            args.base_currency,
            args.quote_currency,
        )

    except Exception as e:

        print(
            f"ERROR: could not fetch exchange rate: {e}",
            file=sys.stderr,
        )

        sys.exit(1)

    # TRANSFORM: Extract the rate
    rate = data["rate"]

    # Record when the data was fetched
    fetched_at = datetime.now(timezone.utc)

    rate_date = data.get("date") or "Not provided by API"

    print(
        f"1 {args.base_currency} = {rate} "
        f"{args.quote_currency} (rate date: {rate_date})"
    )

    print(f"Fetched at: {fetched_at}")

    # LOAD: Insert exchange rate into PostgreSQL
    try:

        load_to_postgres(
            args.dsn,
            args.base_currency,
            args.quote_currency,
            rate,
            fetched_at,
        )

    except Exception as e:

        print(
            f"ERROR: could not load exchange rate into Postgres: {e}",
            file=sys.stderr,
        )

        sys.exit(1)

    print("Loaded into exchange_rates table successfully.")


if __name__ == "__main__":
    main()
