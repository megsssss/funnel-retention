import pandas as pd
from src import ga4
from src.stats import sample_size, diff_ci

def extract():
    base = dict(row_type="session", device="mobile", medium="organic", user_type="new")
    def row(k, n, revenue=0.0):
        return {**base, **{s: int(i < k) for i, s in enumerate(ga4.STAGES)}, "n": n, "revenue": revenue}
    # 1000 sessions: 500 stop at start, 200 view, 100 cart, 100 checkout, 100 buy at $50
    return pd.DataFrame([row(0, 500), row(1, 200), row(2, 100), row(5, 100), row(6, 100, 5000.0)])

def test_funnel_counts():
    assert list(ga4.funnel(extract()).sessions) == [1000, 500, 300, 200, 200, 200, 100]

def test_checkout_lift_value():
    r = ga4.rank_fixes(extract(), 2).set_index("step").loc["Checkout → purchase"]
    assert r.rate == 0.5 and abs(r.extra_orders - 4) < 1e-9 and abs(r.value_usd - 200) < 1e-9

def test_upstream_lift_uses_downstream_conversion():
    r = ga4.rank_fixes(extract(), 2).set_index("step").loc["Session → product view"]
    assert abs(r.extra_orders - 1000 * 0.02 * 100 / 500) < 1e-9

def test_sample_size_matches_textbook():
    assert sample_size(0.5, 0.52) == 9807 or abs(sample_size(0.5, 0.52) - 9806) <= 2

def test_diff_ci_brackets_point():
    d, lo, hi = diff_ci(914, 49533, 36, 2646)
    assert lo < d < hi
