import datetime as dt
import os

import requests
from sqlalchemy import create_engine, text

url = "https://open.er-api.com/v6/latest/USD"
rate = requests.get(url, timeout=30).json()["rates"]["NGN"]
today = dt.date.today()

engine = create_engine(
  f"postgresql+psycopg2://{os.environ['NEON_USER']}:{os.environ['NEON_PASSWORD']}"
  f"@{os.environ['NEON_HOST']}:5432/{os.environ['NEON_DB']}?sslmode=require"
)

with engine.begin() as c:
  c.execute(text("create schema if not exists raw"))
  c.execute(text("""create table if not exists raw.exchange_rate (rate_date date primary key, currency text, rate numeric)"""))
  c.execute(text("""insert into raw.exchange_rate values (:d, 'NGN', :r)
    on conflict (rate_date) do update set rate = excluded.rate"""),
    {"d": today, "r": rate})
print("saved", today, rate)
