from datetime import datetime, timezone
import logging
import sqlite3
import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

DB_PATH = "treasury_debt.db"
BASE_URL = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
    "v2/accounting/od/debt_to_penny"
)

"""Create the SQLite table if it doesn't exist."""
def init_db(conn):
  create_table_sql = """
    CREATE TABLE IF NOT EXISTS daily_debt (
        record_date TEXT PRIMARY KEY,
        debt_held_public_amt REAL,
        intragov_hold_amt REAL,
        tot_pub_debt_out_amt REAL,
        ingested_at TEXT NOT NULL
    );
    """
  conn.execute(create_table_sql)
  conn.commit()
  logging.info("Verified 'daily_debt' table exists in %s.", DB_PATH)


"""Fetch the most recent daily debt records from the Treasury FiscalData API."""
def extract(page_size=100):
  params = {
      "fields": (
          "record_date,debt_held_public_amt,intragov_hold_amt,tot_pub_debt_out_amt"
      ),
      "sort": "-record_date",
      "page[size]": page_size,
  }
  headers = {"Accept": "application/json"}

  logging.info("Extracting %d recent records from Treasury API...", page_size)
  response = requests.get(BASE_URL, params=params, headers=headers, timeout=15)
  response.raise_for_status()
  return response.json()


"""Clean API records and cast numeric strings to floats."""
def transform(raw_json):
  records = raw_json.get("data", [])
  ingested_at = datetime.now(timezone.utc).isoformat()
  rows = []

  for item in records:
    record_date = item.get("record_date")
    if not record_date:
      continue

    try:
      public_debt = float(item.get("debt_held_public_amt") or 0.0)
      intragov_debt = float(item.get("intragov_hold_amt") or 0.0)
      total_debt = float(item.get("tot_pub_debt_out_amt") or 0.0)
    except ValueError:
      logging.warning("Skipping row with invalid numbers on %s", record_date)
      continue

    rows.append(
        (record_date, public_debt, intragov_debt, total_debt, ingested_at)
    )

  logging.info("Transformed %d valid records.", len(rows))
  return rows


"""Insert rows into SQLite idempotently, ignoring duplicate dates."""
def load(conn, rows):
  if not rows:
    logging.warning("No rows to load.")
    return

  insert_sql = """
    INSERT OR IGNORE INTO daily_debt (
        record_date,
        debt_held_public_amt,
        intragov_hold_amt,
        tot_pub_debt_out_amt,
        ingested_at
    )
    VALUES (?, ?, ?, ?, ?);
    """
  cursor = conn.executemany(insert_sql, rows)
  conn.commit()
  logging.info(
      "Loaded %d new rows (duplicate dates skipped automatically).",
      cursor.rowcount,
  )


def run_pipeline():
  try:
    raw_data = extract(page_size=100)
    clean_rows = transform(raw_data)

    with sqlite3.connect(DB_PATH) as conn:
      init_db(conn)
      load(conn, clean_rows)

    logging.info("Pipeline run completed successfully.")
  except requests.RequestException as e:
    logging.error("API extraction failed: %s", e)
  except sqlite3.DatabaseError as e:
    logging.error("SQLite error: %s", e)


if __name__ == "__main__":
  run_pipeline()