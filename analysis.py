import sqlite3
import matplotlib.pyplot as plt
import pandas as pd

DB_PATH = "treasury_debt.db"

# Load the data from SQLite into DataFrame
with sqlite3.connect(DB_PATH) as conn:
  df = pd.read_sql_query(
      "SELECT * FROM daily_debt ORDER BY record_date ASC", conn
  )

# Convert date strings to real datetime objects
df["record_date"] = pd.to_datetime(df["record_date"])

# Useful analysis columns
df["total_trillions"] = df["tot_pub_debt_out_amt"] / 1e12
df["daily_change_billions"] = df["tot_pub_debt_out_amt"].diff() / 1e9
df["pct_held_by_public"] = (
    df["debt_held_public_amt"] / df["tot_pub_debt_out_amt"]
) * 100
df["rolling_7d_avg_change_b"] = df["daily_change_billions"].rolling(7).mean()


# Plot total debt over time
plt.figure(figsize=(10, 5))
plt.plot(
    df["record_date"], df["total_trillions"], linewidth=2, color="#1f77b4"
)
plt.title("U.S. Total Public Debt Outstanding")
plt.xlabel("Date")
plt.ylabel("Trillions of Dollars ($)")
plt.grid(True, linestyle="--", alpha=0.5)
plt.tight_layout()
plt.savefig("debt_trend.png")
plt.show()
