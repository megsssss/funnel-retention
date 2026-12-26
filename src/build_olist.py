"""Run the Olist SQL over the raw CSVs and save small aggregate tables to data/olist/."""
import re, sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
TABLES = {"orders": "orders", "customers": "customers", "items": "order_items",
          "pay": "order_payments", "reviews": "order_reviews"}

def build(raw: Path, out: Path = ROOT / "data" / "olist"):
    con = duckdb.connect()
    for table, name in TABLES.items():
        f = raw / f"olist_{name}_dataset.csv"
        if not f.exists():
            sys.exit(f"Missing {f}. Download the Olist dataset from Kaggle and unzip it there.")
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv(?)", [str(f)])
    for path in sorted((ROOT / "sql" / "olist").glob("*.sql")):
        sql = path.read_text()
        if "-- name:" not in sql:
            con.execute(sql)
            continue
        for block in re.split(r"^-- name: ", sql, flags=re.M)[1:]:
            name, query = block.split("\n", 1)
            con.execute(query).df().to_csv(out / f"{name.strip()}.csv", index=False)
    rows = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchall()[0][0] for t in TABLES}
    (out / "source_rows.csv").write_text("table,rows\n" + "".join(f"{k},{v}\n" for k, v in rows.items()))
    return rows

if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "olist"))
