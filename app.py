from math import ceil
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import ga4
from src.stats import diff_ci, sample_size

ROOT = Path(__file__).parent
BLUE = "#2a78d6"
st.set_page_config(page_title="Where is the store losing money?", layout="wide")

@st.cache_data
def olist(name):
    return pd.read_csv(ROOT / "data" / "olist" / f"{name}.csv")

def bar(x, y, title, fmt, horizontal=False):
    text = [fmt.format(v) for v in (x if horizontal else y)]
    fig = go.Figure(go.Bar(x=x, y=y, orientation="h" if horizontal else "v", marker_color=BLUE,
                           text=text, textposition="outside", cliponaxis=False, hovertemplate="%{text}<extra></extra>"))
    fig.update_layout(title=title, height=340, margin=dict(l=10, r=40, t=50, b=10), bargap=0.35)
    if horizontal:
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(visible=False)
    else:
        fig.update_yaxes(visible=False)
    st.plotly_chart(fig, width="stretch")

# ---------- Olist numbers ----------
head, leak, delay = olist("headline").iloc[0], olist("leak"), olist("delay_reviews")
link, cause, states = olist("repeat_link"), olist("late_cause"), olist("late_state")
base = olist("experiment_base").iloc[0]
value = leak.set_index("status")["value"]
leak_total, sales = value.sum(), leak.total_value.iloc[0]
stalled = value.reindex(["shipped", "processing", "invoiced"]).sum()
unavailable = value.get("unavailable", 0)
d = link[link.factor == "delivery"].set_index("level")
gap, lo, hi = diff_ci(d.repeats["on time"], d.customers["on time"], d.repeats["late"], d.customers["late"])
late_orders = delay[delay.bucket.str[0].astype(int) >= 3]
late_n = late_orders.orders.sum()
late_low_share = late_orders.low_reviews.sum() / delay.low_reviews.sum()
retention_value = late_n * gap * d.aov["late"]
not_seller = cause.set_index("cause").late_orders.get("Seller on time, late after handoff", 0) / cause.late_orders.sum()

# ---------- GA4 input ----------
st.sidebar.header("GA4 funnel data")
upload = st.sidebar.file_uploader("Output of sql/ga4/01_extract.sql (CSV)", type="csv")
lift = st.sidebar.slider("Lift scenario (percentage points)", 0.5, 5.0, 2.0, 0.5)
recovery = st.sidebar.slider("Olist: share of stalled order value recovered (%)", 5, 60, 25, 5) / 100
source = upload or (ROOT / "data" / "ga4" / "funnel.csv")
g = None
if upload or source.exists():
    try:
        g = ga4.load(source)
    except ValueError as err:
        st.sidebar.error(str(err))
ranked = None
if g is not None:
    with st.sidebar.expander("Effort scores (1 easy, 5 hard)"):
        efforts = {s[2]: st.number_input(s[2], 1, 5, s[3]) for s in ga4.STEPS}
    ranked = ga4.rank_fixes(g, lift, efforts)

# ---------- Decision memo ----------
st.title("Where is the store losing money, and what should it fix first?")
st.caption("Two different businesses, analysed separately. Their numbers are never combined.")
left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Olist (Brazil marketplace, 2016-18)")
    st.markdown(f"""
**Losing:** R\\${leak_total/1000:,.0f}k of paid orders in 12 months never reached delivery ({leak_total/sales:.1%} of order value).

**Fix first:** chase stalled orders (R\\${stalled/1000:,.0f}k). Recovering {recovery:.0%} is about **R\\${stalled*recovery/1000:,.0f}k a year**.

**Then:** fix late delivery for review scores: late orders are {late_n/delay.orders.sum():.0%} of deliveries but {late_low_share:.0%} of 1-2 star reviews.

**Don't:** sell this as a retention fix. Only {head.repeat_rate:.1%} of customers ever return, and eliminating lateness would add about R\\${retention_value/1000:,.0f}k of repeat orders.
""")
with right, st.container(border=True):
    st.subheader("Google Merchandise Store (GA4, Nov 2020 - Jan 2021)")
    if ranked is None:
        st.warning("Waiting for data. Run `sql/ga4/01_extract.sql` in BigQuery and upload the CSV in the sidebar. "
                   "No funnel numbers are shown until then.")
    else:
        top, second, third = ranked.iloc[0], ranked.iloc[1], ranked.iloc[2]
        ck = ga4.checkout_detail(g)
        by_user = ga4.segments(g, "user_type").query("step == 'Checkout → purchase'").set_index("segment").rate
        checkout = ranked[ranked.step == "Checkout → purchase"].iloc[0]
        st.markdown(f"""
**Losing:** {1-ck['purchase']:.0%} of sessions that start checkout don't buy; {1-ck['payment']:.0%} never reach payment details.

**Fix first:** {top.fix} ({top.step}, now {top.rate:.1%}).

**Worth:** +{lift:g} points of checkout completion = about **US\\${checkout.value_usd:,.0f}** over 3 months.

**Who:** new visitors complete {by_user['new']:.0%} of checkouts, returning visitors {by_user['returning']:.0%}.

**Then:** {second.fix.lower()}, and {third.fix.lower()}.
""")

tab_olist, tab_ga4 = st.tabs(["Olist: delivery and retention", "Merchandise Store: funnel"])

# ---------- Olist section ----------
with tab_olist:
    st.header("Where the money leaks")
    bar(list(leak["value"]), list(leak.status), "Paid value never delivered, Jul 2017 - Jun 2018 (R$)", "R${:,.0f}", True)
    st.caption("Status at data export. The data has no refund field, so this is value at risk, not confirmed loss.")

    st.header("Why don't customers come back?")
    a, b = st.columns(2)
    with a:
        bar(list(delay.bucket.str[3:]), list(delay.low_share), "Late delivery: share of 1-2 star reviews", "{:.0%}")
    with b:
        r = link[link.factor == "review"]
        bar([f"{int(float(s))}★" for s in r.level], list(r.repeats / r.customers), "Repeat within 180 days, by first-order review", "{:.1%}")
    st.markdown(f"""
Repeat rate after an **on-time** first order: **{d.repeats['on time']/d.customers['on time']:.2%}**. After a **late** one:
**{d.repeats['late']/d.customers['late']:.2%}** (gap {gap*100:.2f} points, 95% interval {lo*100:.2f} to {hi*100:.2f};
{int(d.repeats['late'])} repeaters in the late group). The link is real but weak, and it is a correlation.
Even happy customers rarely return, so lateness is not the main reason. A likely cause, which this data cannot test,
is that shoppers buy through a marketplace and do not think of Olist as the store.
""")

    st.header("What causes late delivery?")
    a, b = st.columns(2)
    with a:
        bar(list(cause.late_orders), list(cause.cause), f"{not_seller:.0%} of late orders left the seller on time", "{:,.0f}", True)
    with b:
        s = states.head(6)
        bar(list(s.state), list(s.late_rate), "Worst late rates (states with 1,000+ orders)", "{:.0%}")

    st.header("Impact and effort")
    st.dataframe(pd.DataFrame([
        ["1", "Alert and escalate paid orders that miss shipping or delivery dates", f"R${stalled*recovery:,.0f} a year at {recovery:.0%} recovery", "Low", "Money"],
        ["2", "Sync seller stock to stop 'unavailable' orders", f"Up to R${unavailable:,.0f} a year", "Medium", "Money"],
        ["3", "Realistic delivery dates and carrier review in the worst states", f"Targets {late_low_share:.0%} of 1-2 star reviews", "Medium", "Reviews"],
    ], columns=["Rank", "Fix", "Impact", "Effort (judgement)", "Protects"]), hide_index=True, width="stretch")

    st.header("Experiment for fix 1")
    mde = st.slider("Smallest drop worth detecting (points)", 1.0, 5.0, 3.0, 0.5)
    p1 = base.undelivered_rate
    n = sample_size(p1, p1 - mde / 100)
    weeks = ceil(2 * n / base.per_week)
    st.markdown(f"""
* **Hypothesis:** an alert to the seller and an ops follow-up on the day an order misses its shipping limit will cut the share not delivered within 45 days from {p1:.1%} to {p1-mde/100:.1%}.
* **Unit and split:** randomise by seller (50/50), so one seller does not get both treatments.
* **Success metric:** share not delivered 45 days after the shipping limit. **Guardrails:** cancellations, review score.
* **Sample:** at least **{n:,} orders per arm** (95% confidence, 80% power).
* **Duration:** about **{weeks} weeks** of enrolment at {base.per_week:.0f} eligible orders a week, plus 45 days of follow-up.
* Randomising by seller groups orders together, so the real sample needed is higher than this order-level figure.
""")

    with st.expander("Cohort retention (sparse by nature, shown for completeness)"):
        c = olist("cohort")
        c["rate"] = c.active / c.cohort_size
        m = c.pivot(index="cohort", columns="month_number", values="rate")
        fig = go.Figure(go.Heatmap(z=m.values, x=[f"Month {i}" for i in m.columns], y=m.index,
                                   colorscale=[[0, "#cde2fb"], [1, "#0d366b"]], xgap=2, ygap=2,
                                   texttemplate="%{z:.1%}", hovertemplate="%{y}, %{x}: %{z:.2%}<extra></extra>"))
        fig.update_layout(height=560, margin=dict(l=10, r=10, t=10, b=10))
        fig.update_yaxes(autorange="reversed", type="category")
        st.plotly_chart(fig, width="stretch")

# ---------- GA4 section ----------
with tab_ga4:
    if g is None:
        st.info("Upload the BigQuery extract to build this section. Steps are in README.md.")
    else:
        f, ck = ga4.reach(g), ga4.checkout_detail(g)
        st.header("Funnel")
        bar(list(f.sessions), list(f.stage), "Sessions with each event", "{:,.0f}", True)
        strict = ga4.funnel(g).sessions.iloc[-1] / f.sessions.iloc[-1]
        st.caption(f"Read with care: {ck['no_cart']:.0%} of checkout sessions have no add-to-cart event, so a strict "
                   f"step-by-step funnel keeps only {strict:.0%} of purchases. Shipping info fires for almost every checkout, "
                   "so it does not show a real step.")

        st.header("Who drops off?")
        names = {"Device": "device", "Traffic medium (first visit)": "medium", "New vs returning": "user_type"}
        dim = names[st.radio("Segment by", list(names), horizontal=True)]
        seg = ga4.segments(g, dim)
        order = [s[2] for s in ga4.STEPS]
        table = seg.assign(shown=[f"{r:.1%}{' *' if small else ''}" for r, small in zip(seg.rate, seg.small_sample)])
        st.dataframe(table.pivot(index="segment", columns="step", values="shown")[order], width="stretch")
        st.caption("\\* = fewer than 200 sessions entered the step; treat as noise.")

        st.header(f"What is +{lift:g} points worth, and which fix comes first?")
        st.dataframe(ranked.rename(columns={"step": "Step", "fix": "Fix", "rate": "Current rate", "extra_orders": "Extra orders",
                                            "value_usd": "Value (US$, 3 months)", "effort": "Effort",
                                            "value_equal_lift": "Value of 5% better", "value_per_effort": "5% value per effort"}).style.format(
            {"Current rate": "{:.1%}", "Extra orders": "{:,.0f}", "Value (US$, 3 months)": "{:,.0f}", "Value of 5% better": "{:,.0f}", "5% value per effort": "{:,.0f}"}),
            hide_index=True, width="stretch",
            column_order=["Step", "5% value per effort", "Effort", "Value (US$, 3 months)", "Current rate",
                          "Value of 5% better", "Extra orders", "Fix"])
        st.caption("Ranked on an equal 5% relative improvement divided by effort (a judgement call). Assumes extra shoppers convert later steps at today's rate and spend the average order value, so read it "
                   "as an upper estimate. The window includes holiday shopping; do not multiply by 4 for a yearly figure.")

        st.header("Experiment for the top fix")
        top = ranked.iloc[0]
        to = next(s[1] for s in ga4.STEPS if s[2] == top.step)
        key = {"add_to_cart": "view_item", "begin_checkout": "add_to_cart", "purchase": "begin_checkout"}.get(to)
        entered, advanced = ga4.user_step(g, key) if key else (0, 0)
        mde = st.slider("Smallest lift worth detecting (points)", 1.0, 10.0, 5.0, 0.5)
        if not entered or not 0 < advanced / entered < 1 - mde / 100:
            st.info("The top step has no user-level counts to size a test from. Size the next ranked step instead.")
        else:
            p1 = advanced / entered
            n = sample_size(p1, p1 + mde / 100)
            per_week = entered / (92 / 7)
            weeks = max(2, ceil(2 * n / per_week))
            st.markdown(f"""
* **Hypothesis:** if we {top.fix[0].lower() + top.fix[1:]}, the share of users completing "{top.step}" will rise from {p1:.1%} to {(p1+mde/100):.1%}.
* **Unit and split:** users, 50/50, on entering the step.
* **Success metric:** user conversion for that step. **Guardrails:** average order value, payment errors.
* **Sample:** **{n:,} users per arm** (95% confidence, 80% power).
* **Duration:** about **{weeks} weeks** (whole weeks, at least 2), at {per_week:,.0f} eligible users a week.
* **Trade-off:** detecting only +2 points would need about {ceil(2 * sample_size(p1, p1 + 0.02) / per_week)} weeks.
""")
