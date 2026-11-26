import io
import sqlite3
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

APP_TITLE = "Aviator Analyzer"
DB_PATH = "aviator_analyzer.db"
st.set_page_config(page_title=APP_TITLE, page_icon="✈️", layout="wide")

st.markdown("""
<style>
.block-container {max-width: 1380px; padding-top: 1.6rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {background: rgba(128,128,128,.09); padding: 13px 15px; border-radius: 12px;}
div[data-testid="stTabs"] button {font-weight: 600;}
.muted {color: #9298a5; font-size: .88rem;}
</style>
""", unsafe_allow_html=True)

def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS rounds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        multiplier REAL NOT NULL CHECK(multiplier >= 1.0),
        recorded_at TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'manual'
    )""")
    conn.commit()
    return conn

CONN = db()

def load_data():
    return pd.read_sql_query(
        "SELECT id, multiplier, recorded_at, source FROM rounds ORDER BY id ASC",
        CONN, parse_dates=["recorded_at"]
    )

def add_rows(frame, source):
    if frame.empty:
        return 0
    rows = []
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    for _, row in frame.iterrows():
        val = float(row["multiplier"])
        if np.isfinite(val) and val >= 1:
            ts = row.get("recorded_at")
            ts = now if pd.isna(ts) else pd.Timestamp(ts).isoformat()
            rows.append((val, ts, source))
    if rows:
        CONN.executemany("INSERT INTO rounds(multiplier, recorded_at, source) VALUES (?, ?, ?)", rows)
        CONN.commit()
    return len(rows)

def parse_manual(raw):
    vals = []
    for token in raw.replace(",", "\n").replace(";", "\n").splitlines():
        token = token.strip().lower().replace("x", "")
        if not token:
            continue
        try:
            v = float(token)
            if np.isfinite(v) and v >= 1:
                vals.append(v)
        except ValueError:
            continue
    return pd.DataFrame({"multiplier": vals, "recorded_at": [pd.NaT] * len(vals)})

def parse_csv(file):
    raw = pd.read_csv(file)
    cols = {c.strip().lower(): c for c in raw.columns}
    if "multiplier" not in cols:
        raise ValueError("CSV needs a column named 'multiplier'.")
    out = pd.DataFrame()
    out["multiplier"] = pd.to_numeric(raw[cols["multiplier"]], errors="coerce")
    out["recorded_at"] = pd.to_datetime(raw[cols["recorded_at"]], errors="coerce") if "recorded_at" in cols else pd.NaT
    out = out.dropna(subset=["multiplier"])
    out = out[out["multiplier"] >= 1]
    return out.reset_index(drop=True)

def streak_summary(values):
    if len(values) == 0:
        return 0, "No data"
    low = values[-1] < 2
    count = 0
    for x in values[::-1]:
        if (x < 2) == low:
            count += 1
        else:
            break
    return count, "Below 2x" if low else "2x or higher"

def fmt_pct(x):
    return f"{x:.1f}%"

st.title("✈️ Aviator Analyzer")
st.caption("A personal results log, statistics workspace and model-validation lab. Not a next-round predictor.")

with st.sidebar:
    st.header("Add results")
    manual = st.text_area("Manual entry", placeholder="1.24\n2.15\n1.00\n8.72", height=120,
                          help="One multiplier per line. You can include an x suffix.")
    if st.button("Save manual results", type="primary", use_container_width=True):
        parsed = parse_manual(manual)
        count = add_rows(parsed, "manual")
        if count:
            st.success(f"Saved {count} results.")
            st.rerun()
        st.warning("No valid values found. Multipliers must be 1.00x or higher.")

    st.divider()
    upload = st.file_uploader("Import results CSV", type=["csv"])
    if upload and st.button("Import CSV", use_container_width=True):
        try:
            parsed = parse_csv(upload)
            count = add_rows(parsed, "csv")
            st.success(f"Imported {count} rows.")
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("Data controls")
    data = load_data()
    if st.button("Undo latest entry", use_container_width=True, disabled=data.empty):
        CONN.execute("DELETE FROM rounds WHERE id = (SELECT MAX(id) FROM rounds)")
        CONN.commit()
        st.rerun()
    if st.button("Delete all saved data", use_container_width=True, disabled=data.empty):
        st.session_state.confirm_delete = True
    if st.session_state.get("confirm_delete", False):
        st.warning("This permanently deletes the local database records.")
        a, b = st.columns(2)
        if a.button("Confirm delete"):
            CONN.execute("DELETE FROM rounds")
            CONN.commit()
            st.session_state.confirm_delete = False
            st.rerun()
        if b.button("Cancel"):
            st.session_state.confirm_delete = False
            st.rerun()
    st.caption("Data is saved locally in aviator_analyzer.db on the machine running this app.")

data = load_data()
if data.empty:
    st.info("No rounds saved yet. Add multipliers in the sidebar or load sample data to explore the app.")
    if st.button("Load sample dataset"):
        sample = [1.07,1.00,1.22,2.51,1.32,1.17,1.86,9.43,2.14,8.71,1.45,7.11,1.08,28.79,1.63,2.05,1.12,3.42,1.29,1.91]
        add_rows(pd.DataFrame({"multiplier": sample, "recorded_at": [pd.NaT]*len(sample)}), "sample")
        st.rerun()
    st.stop()

data["round_no"] = np.arange(1, len(data)+1)
with st.expander("Filters", expanded=False):
    f1, f2 = st.columns(2)
    min_mult = float(data.multiplier.min())
    max_mult = float(data.multiplier.max())
    low, high = f1.slider("Multiplier range", min_value=min_mult, max_value=max_mult,
                          value=(min_mult, max_mult), step=max((max_mult-min_mult)/100, 0.01))
    source_options = ["manual", "csv", "sample"]
    chosen_sources = f2.multiselect("Entry source", source_options, default=source_options)
filtered = data[data.multiplier.between(low, high) & data.source.isin(chosen_sources)].copy()
if filtered.empty:
    st.warning("No results match these filters.")
    st.stop()

n = len(filtered)
vals = filtered.multiplier.to_numpy()
mean = float(np.mean(vals))
median = float(np.median(vals))
below2 = float(np.mean(vals < 2) * 100)
above5 = float(np.mean(vals >= 5) * 100)
st.caption(f"Showing {n:,} of {len(data):,} saved rounds")

m1,m2,m3,m4,m5 = st.columns(5)
m1.metric("Rounds", f"{n:,}")
m2.metric("Mean", f"{mean:.2f}x")
m3.metric("Median", f"{median:.2f}x")
m4.metric("Below 2x", fmt_pct(below2))
m5.metric("5x or higher", fmt_pct(above5))

overview, distribution, streaks, validation, records = st.tabs(
    ["Overview", "Distribution", "Streaks", "Model validation", "Records & export"]
)

with overview:
    l, r = st.columns([1.65, 1])
    with l:
        st.subheader("Multiplier timeline")
        chart = px.line(filtered, x="round_no", y="multiplier", markers=True,
                        labels={"round_no":"Entry order", "multiplier":"Multiplier (x)"})
        chart.update_layout(height=380, margin=dict(l=5,r=5,t=15,b=5))
        st.plotly_chart(chart, use_container_width=True)
    with r:
        st.subheader("Latest entries")
        recent = filtered.tail(12).iloc[::-1][["round_no","multiplier","recorded_at"]].copy()
        recent["multiplier"] = recent.multiplier.map(lambda x:f"{x:.2f}x")
        st.dataframe(recent, hide_index=True, use_container_width=True, height=330)
    st.subheader("Multiplier bands")
    bins = [1,1.5,2,3,5,10,np.inf]
    labels = ["1.00–1.49x","1.50–1.99x","2.00–2.99x","3.00–4.99x","5.00–9.99x","10x+"]
    band = pd.cut(filtered.multiplier, bins=bins, labels=labels, right=False, include_lowest=True)
    band_counts = band.value_counts(sort=False).reindex(labels, fill_value=0)
    band_df = pd.DataFrame({"Band":band_counts.index, "Rounds":band_counts.values})
    band_df["Share"] = (band_df.Rounds/n*100).round(1)
    st.dataframe(band_df, hide_index=True, use_container_width=True)

with distribution:
    st.subheader("Observed distribution")
    fig = px.histogram(filtered, x="multiplier", nbins=35,
                       labels={"multiplier":"Multiplier (x)"})
    fig.update_layout(height=380, margin=dict(l=5,r=5,t=15,b=5))
    st.plotly_chart(fig, use_container_width=True)
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("25th percentile", f"{np.quantile(vals,.25):.2f}x")
    q2.metric("75th percentile", f"{np.quantile(vals,.75):.2f}x")
    q3.metric("90th percentile", f"{np.quantile(vals,.90):.2f}x")
    q4.metric("Maximum", f"{np.max(vals):.2f}x")
    st.caption("These are summaries of the selected historical sample, not forecasts or guaranteed probabilities for future rounds.")

with streaks:
    st.subheader("Recent streaks")
    streak_n, streak_type = streak_summary(vals)
    s1,s2 = st.columns(2)
    s1.metric("Current observed streak", str(streak_n))
    s2.metric("Streak category", streak_type)
    labels_streak = np.where(vals < 2, "Below 2x", "2x or higher")
    runs = []
    start = 0
    for i in range(1, len(labels_streak)+1):
        if i == len(labels_streak) or labels_streak[i] != labels_streak[start]:
            runs.append({"Start entry":int(filtered.iloc[start].round_no),
                         "End entry":int(filtered.iloc[i-1].round_no),
                         "Category":labels_streak[start], "Length":i-start})
            start = i
    st.dataframe(pd.DataFrame(runs[::-1]).head(30), hide_index=True, use_container_width=True)
    st.caption("A streak describes what happened. It does not make the opposite outcome more likely on the next independent round.")

with validation:
    st.subheader("Baseline validation")
    st.write("This section tests a simple historical-frequency estimate against a holdout segment. It does not forecast an individual round.")
    threshold = st.selectbox("Event to evaluate", [("Below 2x", 2.0, "lt"), ("At least 5x", 5.0, "ge"), ("At least 10x", 10.0, "ge")], format_func=lambda x:x[0])
    test_size = st.slider("Holdout size (%)", 10, 40, 25)
    if len(vals) < 30:
        st.warning("Add at least 30 results before interpreting a holdout test. With small samples, estimates are very noisy.")
    else:
        cut = int(len(vals)*(1-test_size/100))
        train, test = vals[:cut], vals[cut:]
        name, t, op = threshold
        train_events = train < t if op=="lt" else train >= t
        test_events = test < t if op=="lt" else test >= t
        p = float(np.mean(train_events))
        # Constant-rate baseline: predict the training event frequency for every holdout round.
        brier = float(np.mean((np.full(len(test), p)-test_events.astype(float))**2))
        prevalence = float(np.mean(test_events))
        acc_at_half = float(np.mean((np.full(len(test), p)>=.5)==test_events))
        a,b,c = st.columns(3)
        a.metric("Training event rate", fmt_pct(p*100))
        b.metric("Holdout event rate", fmt_pct(prevalence*100))
        c.metric("Brier score", f"{brier:.4f}")
        st.caption(f"Holdout rounds: {len(test)}. Constant-rate baseline accuracy at a 50% threshold: {fmt_pct(acc_at_half*100)}.")
        st.info("A lower Brier score is better for probability estimates, but this single split is not proof of predictive power. Compare against a suitable benchmark and repeat across many time-ordered splits.")
    st.warning("No ML signal or next-round recommendation is generated. Historical frequencies can shift and may not match the game's true underlying probabilities.")

with records:
    st.subheader("All saved records")
    view = filtered[["id","multiplier","recorded_at","source"]].copy()
    st.dataframe(view.sort_values("id", ascending=False), hide_index=True, use_container_width=True, height=400)
    csv_data = data[["multiplier","recorded_at","source"]].to_csv(index=False).encode("utf-8")
    st.download_button("Download all saved data (CSV)", csv_data, "aviator_analyzer_export.csv", "text/csv")
    st.download_button("Download filtered data (CSV)",
        filtered[["multiplier","recorded_at","source"]].to_csv(index=False).encode("utf-8"),
        "aviator_analyzer_filtered.csv", "text/csv")
    st.caption("CSV import requires a 'multiplier' column. Optional columns: 'recorded_at' and 'source'.")

st.divider()
st.markdown("""
<div class="muted">
Responsible-use note: Aviator-style crash-game outcomes are not reliably inferable from previous multipliers.
This app stores and describes results only. It does not connect to betting accounts, scrape private services,
recommend stakes, or promise winning predictions. Keep a copy of your CSV export as a backup.
</div>
""", unsafe_allow_html=True)
