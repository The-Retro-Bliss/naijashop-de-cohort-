"""
NaijaShop marketing spend ingestion - Method A: Published Google Sheet (CSV)

SCENARIO: NaijaShop's marketing team tracks campaign spend in a Google Sheet.
This script pulls that sheet into Postgres so it can later be joined with
orders/revenue data in dbt to calculate marketing ROI.

HOW TO GET THE SHEET URL:
1. Open the Google Sheet
2. File -> Share -> Publish to web
3. Choose the specific tab, select "Comma-separated values (.csv)"
4. Click Publish -> copy the URL it gives you
   (looks like: https://docs.google.com/spreadsheets/d/e/2PACX-.../pub?output=csv)

This method is free and needs no API key/credentials - but the sheet (or
that published version of it) is then readable by anyone with the link.

RUN:
python marketing_spend_ingest_csv.py --sheet-url "https://docs.google.com/spreadsheets/d/e/2PACX-1vQAcaPM4Xksm5ayDlNbnd7o1pxpZGkvYMPhDBSEDU1zZe49f2Z71f6CcwH-7ku88rSWAujGDyMDkHmJ/pub?gid=689751545&single=true&output=csv"

"""

import argparse
import sys
import pandas as pd

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS marketing_spend (
    campaign_id     VARCHAR(20) NOT NULL,
    campaign_name   VARCHAR(150) NOT NULL,
    channel         VARCHAR(50) NOT NULL,
    spend_date      DATE NOT NULL,
    amount_ngn      NUMERIC(12, 2) NOT NULL,
    clicks          INTEGER,
    conversions     INTEGER,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    
    PRIMARY KEY (campaign_id, spend_date)
);
"""

# ON CONFLICT lets us re-run this script safely - if a campaign_id already
# exists, it updates the row instead of erroring or duplicating it. This
# matters because marketing will edit the sheet over time (they'll fix typos,
# update spend totals), and we want our table to reflect the latest version.

UPSERT_SQL = """
INSERT INTO marketing_spend
    (campaign_id, campaign_name, channel, spend_date, amount_ngn, clicks, conversions)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (campaign_id, spend_date) DO UPDATE SET
    campaign_name = EXCLUDED.campaign_name,
    channel       = EXCLUDED.channel,
    spend_date    = EXCLUDED.spend_date,
    amount_ngn    = EXCLUDED.amount_ngn,
    clicks        = EXCLUDED.clicks,
    conversions   = EXCLUDED.conversions,
    loaded_at     = now();
"""


def fetch_sheet(sheet_url: str) -> pd.DataFrame:
    """Read the published Google Sheet directly as a CSV into a DataFrame."""
    df = pd.read_csv(sheet_url)
    required_cols = {"campaign_id", "campaign_name", "channel", "spend_date",
                      "amount_ngn", "clicks", "conversions"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Sheet is missing expected columns: {missing}")
    return df


def load_to_postgres(dsn: str, df: pd.DataFrame):
    import psycopg2

    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    cur.execute(CREATE_TABLE_SQL)

    for _, row in df.iterrows():
        cur.execute(UPSERT_SQL, (
            str(row["campaign_id"]),
            row["campaign_name"],
            row["channel"],
            row["spend_date"],
            float(row["amount_ngn"]),
            int(row["clicks"]) if pd.notna(row["clicks"]) else None,
            int(row["conversions"]) if pd.notna(row["conversions"]) else None,
        ))

    conn.commit()
    cur.close()
    conn.close()



def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sheet-url",
        required=True,
        help="Published Google Sheet CSV URL"
    )

    parser.add_argument(
        "--dsn",
        default="dbname=naijastores user=naijastores_user password=catalyst7 host=localhost port=5433",
        help="PostgreSQL connection string"
    )

    args = parser.parse_args()

    print("Fetching marketing sheet...")

    try:
        df = fetch_sheet(args.sheet_url)
    except Exception as e:
        print(f"ERROR: could not read sheet: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"  found {len(df)} campaign rows")

    try:
        load_to_postgres(args.dsn, df)
    except Exception as e:
        print(f"ERROR: could not load into Postgres: {e}", file=sys.stderr)
        sys.exit(1)

    print("Loaded into marketing_spend table.")


if __name__ == "__main__":
    main()
