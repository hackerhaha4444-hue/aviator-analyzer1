import os
import sqlite3
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Aviator Analyzer", page_icon="✈️", layout="wide", initial_sidebar_state="collapsed")

# ---------- Theme ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root { color-scheme: dark; }
html, body, [class*="css"] { font-family: Inter, sans-serif; }
.stApp { background: radial-gradient(ellipse at 85% 0%, #25133f 0%, #11101a 38%, #0b0b11 78%); color: #f4f1fa; }
.block-container { max-width: 1250px; padding: 1.2rem 1rem 3rem; }
[data-testid="stMetric"] { background: linear-gradient(145deg, rgba(38,29,57,.92), rgba(20,19,30,.96)); border: 1px solid rgba(177,130,255,.18); padding: 15px 16px; border-radius: 16px; }
[data-testid="stMetricLabel"] { color: #b8adc9 !important; }
[data-testid="stMetricValue"] { color: #fff !important; }
div[data-testid="stTabs"] button { color: #cfc5dc; font-weight: 650; }
div[data-testid="stTabs"] button[aria-selected="true"] { color: #d7a8ff; border-bottom-color: #a855f7; }
.stButton > button, .stDownloadButton > button { border-radius: 12px; border: 1px solid #7141a0; background: linear-gradient(100deg,#7436a8,#9b45c8); color: white; font-weight: 700; min-height: 2.7rem; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: #d3a2ff; color: white; }
div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input { background:#171522; color:#fff; border-radius:12px; }
section[data-testid="stSidebar"] { background:#11101a; border-right:1px solid #30233e; }
div[data-testid="stAlert"] { border-radius: 14px; }
.hero { padding: 22px 22px 18px; border-radius: 22px; border:1px solid rgba(193,140,255,.25); background:linear-gradient(115deg,rgba(87,39,130,.34),rgba(22,20,34,.88)); margin-bottom:18px; }
.hero-kicker { color:#d4a7ff; font-size:.78rem; font-weight:800; letter-spacing:.16em; text-transform:uppercase; }
.hero-title { font-size: clamp(2rem,5vw,3rem); font-weight:800; line-height:1.05; margin:.35rem 0; color:#fff; }
.hero-sub { color:#bdb3ca; font-size:.95rem; }
.section-card { background:rgba(26,23,37,.82); border:1px solid rgba(177,130,255,.16); border-radius:18px; padding:16px; }
.pill { display:inline-block; padding:5px 10px; border-radius:999px; background:#2b1b3b; border:1px solid #7141a0; color:#e4c9ff; font-size:.75rem; font-weight:700; }
.small-muted { color:#9c93a9; font-size:.84rem; }
@media(max-width:640px) {
 .block-container { padding: .7rem .65rem 2rem; }
 .hero { padding:17px; border-radius:17px; }
 [data-testid="stMetric"] { padding:11px; }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div class="hero-kicker">Personal analytics workspace</div>
  <div class="hero-title">✈️ Aviator Analyzer</div>
  <div class="hero-sub">Track rounds · Explore distributions · Validate statistical baselines</div>
  <div style="margin-top:12px"><span class="pill">V3 · Mobile dashboard</span> &nbsp; <span class="pill">No fake predictions</span></div>
</div>
""", unsafe_allow_html=True)

# ---------- Storage ----------
DB_PATH = "aviator_analyzer.db"

def use_supabase():
    try:
        return bool(st.secrets.get("SUPABASE_URL") and st.secrets.get("SUPABASE_KEY"))
    except Exception:
        return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))

def supabase_client():
    from supabase import create_client
    try:
        url, key = st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"]
    except Exception:
        url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    return create_client(url, key)

def local_conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.execute("""CREATE TABLE IF NOT EXISTS rounds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        multiplier REAL NOT NULL CHECK(multiplier >= 1.0),
        recorded_at TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'manual'
    )""")
    c.commit()
    return c

LOCAL = local_conn()

def load_data():
    if use_supabase():
        try:
            rows = supabase_client().table("rounds").select("*").order("id").execute().data
            return pd.DataFrame(rows, columns=["id","multiplier","recorded_at","source"]) if rows else pd.DataFrame(columns=["id","multiplier","recorded_at","source"])
        except Exception as e:
            st.error(f"Cloud database connection failed: {e}")
            return pd.DataFrame(columns=["id","multiplier","recorded_at","source"])
    return pd.read_sql_query("SELECT id,multiplier,recorded_at,source FROM rounds ORDER BY id", LOCAL, parse_dates=["recorded_at"])

def add_rows(frame, source):
    if frame.empty: return 0
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    payload = []
    for _, row in frame.iterrows():
        v = float(row["multiplier"])
        if np.isfinite(v) and v >= 1:
            ts = row.get("recorded_at")
            payload.append({"multiplier":v, "recorded_at":now if pd.isna(ts) else pd.Timestamp(ts).isoformat(), "source":source})
    if not payload: return 0
    if use_supabase():
        supabase_client().table("rounds").insert(payload).execute()
    else:
        LOCAL.executemany("INSERT INTO rounds(multiplier,recorded_at,source) VALUES (:multiplier,:recorded_at,:source)", payload)
        LOCAL.commit()
    return len(payload)

def delete_latest():
    if use_supabase():
        client = supabase_client()
        latest = client.table("rounds").select("id").order("id", desc=True).limit(1).execute().data
        if latest: client.table("rounds").delete().eq("id", latest[0]["id"]).execute()
    else:
        LOCAL.execute("DELETE FROM rounds WHERE id=(SELECT MAX(id) FROM rounds)")
        LOCAL.commit()

def clear_all():
    if use_supabase(): supabase_client().table("rounds").delete().neq("id", -1).execute()
    else:
        LOCAL.execute("DELETE FROM rounds")
        LOCAL.commit()

def parse_manual(raw):
    values=[]
    for token in raw.replace(",", "\n").replace(";", "\n").splitlines():
        token=token.strip().lower().replace("x","")
        if not token: continue
        try:
            v=float(token)
            if np.isfinite(v) and v>=1: values.append(v)
        except ValueError: pass
    return pd.DataFrame({"multiplier":values,"recorded_at":[pd.NaT]*len(values)})

def parse_csv(file):
    raw=pd.read_csv(file)
    cols={c.strip().lower():c for c in raw.columns}
    if "multiplier" not in cols: raise ValueError("CSV must contain a 'multiplier' column.")
    out=pd.DataFrame()
    out["multiplier"]=pd.to_numeric(raw[cols["multiplier"]],errors="coerce")
    out["recorded_at"]=pd.to_datetime(raw[cols["recorded_at"]],errors="coerce") if "recorded_at" in cols else pd.NaT
    out=out.dropna(subset=["multiplier"])
    return out[out.multiplier>=1].reset_index(drop=True)

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("## ✈️ Analyzer menu")
    st.caption("Add and manage your historical results.")
    manual=st.text_area("Manual multipliers",placeholder="1.24\n2.15\n1.00\n8.72",height=125)
    if st.button("＋ Save manual results",use_container_width=True):
        try:
            count=add_rows(parse_manual(manual),"manual")
            st.success(f"Saved {count} results." if count else "No valid multipliers found.")
            st.rerun()
        except Exception as e: st.error(str(e))
    upload=st.file_uploader("Import CSV",type=["csv"])
    if upload and st.button("Import CSV",use_container_width=True):
        try:
            count=add_rows(parse_csv(upload),"csv")
            st.success(f"Imported {count} rows.")
            st.rerun()
        except Exception as e: st.error(str(e))
    st.divider()
    st.markdown("**Storage**")
    st.caption("☁️ Supabase cloud" if use_supabase() else "💾 Local SQLite fallback")
    if st.button("Undo latest result",use_container_width=True):
        try: delete_latest(); st.rerun()
        except Exception as e: st.error(str(e))
    if st.button("Delete all results",use_container_width=True):
        st.session_state.confirm_clear=True
    if st.session_state.get("confirm_clear"):
        st.warning("Permanently delete all saved results?")
        a,b=st.columns(2)
        if a.button("Confirm"):
            try: clear_all(); st.session_state.confirm_clear=False; st.rerun()
            except Exception as e: st.error(str(e))
        if b.button("Cancel"):
            st.session_state.confirm_clear=False; st.rerun()

# ---------- Main data ----------
data=load_data()
if data.empty:
    st.info("Your dashboard is ready. Add results from the sidebar or load sample data to explore.")
    if st.button("Load sample dataset"):
        sample=[1.07,1.00,1.22,2.51,1.32,1.17,1.86,9.43,2.14,8.71,1.45,7.11,1.08,28.79,1.63,2.05,1.12,3.42,1.29,1.91,1.44,2.26,1.08,4.18,1.67,3.03,1.21,1.92,6.4,1.14]
        try:
            add_rows(pd.DataFrame({"multiplier":sample,"recorded_at":[pd.NaT]*len(sample)}),"sample")
            st.rerun()
        except Exception as e: st.error(str(e))
    st.stop()

data["round_no"]=np.arange(1,len(data)+1)
with st.expander("⚙️ Filter dashboard",expanded=False):
    lo=float(data.multiplier.min()); hi=float(data.multiplier.max())
    if hi==lo: hi=lo+0.01
    low,high=st.slider("Multiplier range",lo,hi,(lo,hi))
    sources=st.multiselect("Source",["manual","csv","sample"],default=["manual","csv","sample"])
filtered=data[data.multiplier.between(low,high)&data.source.isin(sources)].copy()
if filtered.empty:
    st.warning("No results match these filters.")
    st.stop()
v=filtered.multiplier.to_numpy()
n=len(v)
below2=float(np.mean(v<2)*100)
over5=float(np.mean(v>=5)*100)
st.caption(f"Showing {n:,} selected rounds · {len(data):,} total saved")

m1,m2,m3,m4=st.columns(4)
m1.metric("Rounds tracked",f"{n:,}")
m2.metric("Average",f"{np.mean(v):.2f}x")
m3.metric("Below 2x",f"{below2:.1f}%")
m4.metric("5x or higher",f"{over5:.1f}%")

overview,patterns,analysis,records=st.tabs(["📊 Overview","🧩 Patterns","🧪 Analysis lab","🗂️ Records"])
with overview:
    left,right=st.columns([1.5,1])
    with left:
        st.markdown("### Multiplier timeline")
        fig=px.line(filtered,x="round_no",y="multiplier",markers=True,labels={"round_no":"Entry","multiplier":"Multiplier (x)"})
        fig.update_traces(line=dict(color="#b66cff",width=3),marker=dict(color="#e6c8ff",size=7))
        fig.update_layout(height=350,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_color="#d9d0e5",margin=dict(l=5,r=5,t=15,b=5))
        st.plotly_chart(fig,use_container_width=True)
    with right:
        st.markdown("### Latest rounds")
        recent=filtered.tail(10).iloc[::-1][["round_no","multiplier"]].copy()
        recent["multiplier"]=recent.multiplier.map(lambda x:f"{x:.2f}x")
        st.dataframe(recent,hide_index=True,use_container_width=True,height=330)
    st.markdown("### Distribution bands")
    bins=[1,1.5,2,3,5,10,np.inf]
    labels=["1.00–1.49x","1.50–1.99x","2.00–2.99x","3.00–4.99x","5.00–9.99x","10x+"]
    band=pd.cut(filtered.multiplier,bins=bins,labels=labels,right=False,include_lowest=True)
    counts=band.value_counts(sort=False).reindex(labels,fill_value=0)
    band_df=pd.DataFrame({"Multiplier band":counts.index,"Rounds":counts.values,"Share (%)":(counts.values/n*100).round(1)})
    st.dataframe(band_df,hide_index=True,use_container_width=True)

with patterns:
    st.markdown("### Observed streaks")
    categories=np.where(v<2,"Below 2x","2x or higher")
    current=categories[-1]; streak=0
    for item in categories[::-1]:
        if item==current: streak+=1
        else: break
    a,b=st.columns(2)
    a.metric("Current streak",str(streak))
    b.metric("Latest category",current)
    runs=[]; start=0
    for i in range(1,len(categories)+1):
        if i==len(categories) or categories[i]!=categories[start]:
            runs.append({"Start":int(filtered.iloc[start].round_no),"End":int(filtered.iloc[i-1].round_no),"Category":categories[start],"Length":i-start})
            start=i
    st.dataframe(pd.DataFrame(runs[::-1]).head(30),hide_index=True,use_container_width=True)
    st.info("Streaks describe past outcomes only. They do not make the opposite outcome due on the next round.")

with analysis:
    st.markdown("### Historical event-rate explorer")
    st.write("Choose an event to inspect its frequency in the rounds you've recorded. This is a description of your sample, not a forecast.")
    event=st.selectbox("Historical event",["Multiplier below 2x","Multiplier at least 2x","Multiplier at least 5x","Multiplier at least 10x"])
    event_mask={"Multiplier below 2x":v<2,"Multiplier at least 2x":v>=2,"Multiplier at least 5x":v>=5,"Multiplier at least 10x":v>=10}[event]
    hits=int(event_mask.sum()); rate=hits/n
    # Wilson interval, useful for displaying uncertainty around the sample proportion.
    z=1.96; den=1+z*z/n
    center=(rate+z*z/(2*n))/den
    half=z*np.sqrt((rate*(1-rate)/n)+(z*z/(4*n*n)))/den
    p1,p2,p3=st.columns(3)
    p1.metric("Observed frequency",f"{rate*100:.1f}%")
    p2.metric("Matching rounds",f"{hits}/{n}")
    p3.metric("95% interval",f"{max(0,center-half)*100:.1f}–{min(1,center+half)*100:.1f}%")
    st.caption("The interval quantifies sampling uncertainty under a simple binomial model. It does not guarantee that future rounds follow the same rate.")
    st.markdown("### Holdout baseline check")
    if n<30:
        st.warning("Add at least 30 results for a basic time-ordered holdout check.")
    else:
        split=int(n*.75)
        train=v[:split]; test=v[split:]
        train_mask=train<2
        test_mask=test<2
        probability=float(np.mean(train_mask))
        brier=float(np.mean((np.full(len(test),probability)-test_mask.astype(float))**2))
        base=float(np.mean(test_mask))
        x,y,zcol=st.columns(3)
        x.metric("Training below-2x rate",f"{probability*100:.1f}%")
        y.metric("Holdout below-2x rate",f"{base*100:.1f}%")
        zcol.metric("Brier score",f"{brier:.4f}")
        st.caption("This is a simple frequency baseline, not an AI predictor. A single holdout split is weak evidence; repeat tests across larger, untouched samples.")
    st.warning("No next-round multiplier or betting signal is generated. Past outcomes cannot reliably reveal the next independent crash result.")

with records:
    st.markdown("### Saved round history")
    st.dataframe(filtered[["id","multiplier","recorded_at","source"]].iloc[::-1],hide_index=True,use_container_width=True,height=400)
    st.download_button("⬇ Download CSV backup",data=data[["multiplier","recorded_at","source"]].to_csv(index=False).encode(),file_name="aviator_analyzer_backup.csv",mime="text/csv")

st.markdown("---")
st.markdown('<div class="small-muted">Aviator Analyzer is an educational statistics and record-keeping tool. It does not connect to betting accounts, automate wagers, or claim to predict future multipliers.</div>',unsafe_allow_html=True)
