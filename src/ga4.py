"""Funnel, segment, value and ranking logic for the GA4 extract. SQL runs in DuckDB."""
import duckdb
import pandas as pd

STAGES = ["view_item", "add_to_cart", "begin_checkout", "add_shipping_info", "add_payment_info", "purchase"]
# (from, to, label, effort 1-5). Effort is a judgement call: edit it in the app.
STEPS = [(None, "view_item", "Session → product view", 3),
         ("view_item", "add_to_cart", "Product view → add to cart", 3),
         ("add_to_cart", "begin_checkout", "Cart → checkout", 2),
         ("begin_checkout", "purchase", "Checkout → purchase", 2)]
FIXES = {"Session → product view": "Improve landing pages and on-site search",
         "Product view → add to cart": "Improve product pages (price, stock, size, delivery cost)",
         "Cart → checkout": "Simplify cart and surface total cost early",
         "Checkout → purchase": "Reduce friction in checkout, especially before payment"}

def load(source) -> pd.DataFrame:
    df = pd.read_csv(source)
    need = {"row_type", "device", "medium", "user_type", "n", "revenue", *STAGES}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"Not the output of sql/ga4/01_extract.sql; missing columns {sorted(missing)}")
    return df

def _q(df, sql):
    con = duckdb.connect()
    con.register("t", df)
    return con.execute(sql).df()

def funnel(df) -> pd.DataFrame:
    """Closed funnel: a session counts at a stage only if it also has every earlier stage."""
    s = df[df.row_type == "session"]
    stages = [c for c in STAGES if s.loc[s[c] == 1, "n"].sum() > 0]
    rows, cond = [("session", int(s.n.sum()))], "row_type = 'session'"
    for st in stages:
        cond += f" AND {st} = 1"
        rows.append((st, int(_q(df, f"SELECT COALESCE(SUM(n), 0) AS n FROM t WHERE {cond}").n[0])))
    out = pd.DataFrame(rows, columns=["stage", "sessions"])
    out["from_previous"] = out.sessions / out.sessions.shift()
    return out

def reach(df) -> pd.DataFrame:
    """Sessions with each event, whether or not earlier events fired in the same session."""
    s = df[df.row_type == "session"]
    rows = [("session", int(s.n.sum()))] + [(c, int(s.loc[s[c] == 1, "n"].sum())) for c in STAGES]
    return pd.DataFrame([r for r in rows if r[1] > 0], columns=["stage", "sessions"])

def checkout_detail(df) -> dict:
    s = df[(df.row_type == "session") & (df.begin_checkout == 1)]
    total = s.n.sum()
    return {"sessions": int(total),
            "payment": s.loc[s.add_payment_info == 1, "n"].sum() / total,
            "purchase": s.loc[s.purchase == 1, "n"].sum() / total,
            "no_cart": s.loc[s.add_to_cart == 0, "n"].sum() / total}

def step_stats(df, where="TRUE") -> list[dict]:
    out = []
    for a, b, label, effort in STEPS:
        entered = f"{a} = 1" if a else "TRUE"
        r = _q(df, f"""SELECT COALESCE(SUM(n) FILTER (WHERE {entered}), 0) AS entered,
                              COALESCE(SUM(n) FILTER (WHERE {entered} AND {b} = 1), 0) AS advanced,
                              COALESCE(SUM(n) FILTER (WHERE {entered} AND purchase = 1), 0) AS bought,
                              COALESCE(SUM(revenue) FILTER (WHERE {entered}), 0) AS revenue,
                              COALESCE(SUM(n) FILTER (WHERE {entered} AND revenue > 0), 0) AS paid
                       FROM t WHERE row_type = 'session' AND {where}""").iloc[0]
        rate = r.advanced / r.entered if r.entered else 0.0
        # Share of sessions that pass this step and go on to buy.
        downstream = 1.0 if b == "purchase" else _q(df, f"""SELECT COALESCE(SUM(n) FILTER (WHERE purchase = 1), 0)
                  / NULLIF(SUM(n), 0) AS d FROM t WHERE row_type = 'session' AND {entered} AND {b} = 1 AND {where}""").d[0]
        out.append(dict(step=label, to=b, effort=effort, entered=float(r.entered), advanced=float(r.advanced),
                        rate=rate, downstream=0.0 if pd.isna(downstream) else float(downstream),
                        aov=float(r.revenue / r.paid) if r.paid else 0.0))
    return out

def rank_fixes(df, lift_points=2.0, efforts=None) -> pd.DataFrame:
    """value_usd: revenue in the data window if a step rose by lift_points percentage points.
    Ranking uses an equal 5% RELATIVE improvement per step, because +2 points on a 20% step
    is a far bigger ask than +2 points on a 44% step."""
    rows = []
    for s in step_stats(df):
        lift = min(lift_points / 100, 1 - s["rate"])
        extra = s["entered"] * lift * s["downstream"]
        effort = (efforts or {}).get(s["step"], s["effort"])
        rows.append({"step": s["step"], "fix": FIXES[s["step"]], "rate": s["rate"], "extra_orders": extra,
                     "value_usd": extra * s["aov"], "effort": effort,
                     "value_equal_lift": s["entered"] * s["rate"] * 0.05 * s["downstream"] * s["aov"],
                     "value_per_effort": s["entered"] * s["rate"] * 0.05 * s["downstream"] * s["aov"] / effort})
    return pd.DataFrame(rows).sort_values("value_per_effort", ascending=False, ignore_index=True)

def segments(df, dim, min_n=200) -> pd.DataFrame:
    s = df[df.row_type == "session"]
    rows = []
    for value in sorted(s[dim].dropna().unique()):
        safe = str(value).replace("'", "''")
        for st in step_stats(df, f"{dim} = '{safe}'"):
            rows.append({"segment": value, "step": st["step"], "entered": st["entered"],
                         "rate": st["rate"], "small_sample": st["entered"] < min_n})
    return pd.DataFrame(rows)

def user_step(df, step) -> tuple[int, int]:
    r = df[(df.row_type == "user_step") & (df.device == step)]
    return (int(r.n.iloc[0]), int(r.revenue.iloc[0])) if len(r) else (0, 0)
