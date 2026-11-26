import os, sqlite3
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="Aviator Analyzer", page_icon="✈️", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:Inter,sans-serif}
.stApp{background:radial-gradient(ellipse at 85% 0%,#25133f 0%,#11101a 38%,#0b0b11 78%);color:#f4f1fa}
.block-container{max-width:1250px;padding:1.2rem 1rem 3rem}
[data-testid="stMetric"]{background:linear-gradient(145deg,rgba(38,29,57,.92),rgba(20,19,30,.96));border:1px solid rgba(177,130,255,.18);padding:14px;border-radius:16px}
[data-testid="stMetricLabel"]{color:#b8adc9!important}[data-testid="stMetricValue"]{color:#fff!important}
.stButton>button,.stDownloadButton>button{border-radius:12px;border:1px solid #7141a0;background:linear-gradient(100deg,#7436a8,#9b45c8);color:white;font-weight:700;min-height:2.7rem}
section[data-testid="stSidebar"]{background:#11101a;border-right:1px solid #30233e}
div[data-testid="stTextInput"] input,div[data-testid="stTextArea"] textarea{background:#171522;color:#fff;border-radius:12px}
.hero{padding:20px;border-radius:22px;border:1px solid rgba(193,140,255,.25);background:linear-gradient(115deg,rgba(87,39,130,.34),rgba(22,20,34,.88));margin-bottom:18px}
.kicker{color:#d4a7ff;font-size:.78rem;font-weight:800;letter-spacing:.16em;text-transform:uppercase}
.title{font-size:clamp(2rem,5vw,3rem);font-weight:800;line-height:1.05;margin:.35rem 0;color:#fff}
.sub{color:#bdb3ca;font-size:.95rem}
</style>
""",unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="kicker">Personal analytics workspace</div><div class="title">✈️ Aviator Analyzer</div><div class="sub">Track rounds · Explore distributions · Validate statistical baselines</div></div>',unsafe_allow_html=True)

def get_secret(name):
    try: return st.secrets[name]
    except Exception: return os.getenv(name)

URL=get_secret("SUPABASE_URL")
KEY=get_secret("SUPABASE_KEY")
if not URL or not KEY:
    st.error("Supabase is not configured yet. Add SUPABASE_URL and SUPABASE_KEY in Streamlit app Secrets.")
    st.stop()

def base_client(url,key):
    # Create a per-session client; never share authenticated client state across users.
    return create_client(url,key)

client=base_client(URL,KEY)

# Restore the authenticated Supabase session on each Streamlit rerun.
if "sb_access" in st.session_state and "sb_refresh" in st.session_state:
    try:
        client.auth.set_session(st.session_state.sb_access,st.session_state.sb_refresh)
    except Exception:
        st.session_state.pop("sb_access",None)
        st.session_state.pop("sb_refresh",None)
        st.session_state.pop("sb_user",None)

def store_session(response):
    session=getattr(response,"session",None)
    user=getattr(response,"user",None)
    if session:
        st.session_state.sb_access=session.access_token
        st.session_state.sb_refresh=session.refresh_token
    if user:
        st.session_state.sb_user={"id":user.id,"email":user.email}

def auth_screen():
    st.subheader("🔐 Sign in to your private dashboard")
    login_tab, signup_tab=st.tabs(["Sign in","Create account"])
    with login_tab:
        email=st.text_input("Email address",key="login_email")
        password=st.text_input("Password",type="password",key="login_password")
        if st.button("Sign in",use_container_width=True):
            try:
                response=client.auth.sign_in_with_password({"email":email.strip(),"password":password})
                store_session(response)
                st.rerun()
            except Exception as e: st.error(f"Sign-in failed: {e}")
    with signup_tab:
        new_email=st.text_input("Email address",key="signup_email")
        new_password=st.text_input("Create password (at least 8 characters)",type="password",key="signup_password")
        if st.button("Create account",use_container_width=True):
            if len(new_password)<8: st.error("Use at least 8 characters.")
            else:
                try:
                    response=client.auth.sign_up({"email":new_email.strip(),"password":new_password})
                    store_session(response)
                    if getattr(response,"session",None):
                        st.success("Account created. You're signed in.")
                        st.rerun()
                    else:
                        st.success("Account created. Check your email to confirm, then sign in here.")
                except Exception as e: st.error(f"Sign-up failed: {e}")
    st.caption("Your rounds are isolated by your signed-in account using Supabase Row Level Security.")

if not st.session_state.get("sb_access"):
    auth_screen()
    st.stop()

try:
    client.auth.get_user()
except Exception:
    st.session_state.pop("sb_access",None); st.session_state.pop("sb_refresh",None); st.session_state.pop("sb_user",None)
    st.warning("Your session expired. Please sign in again.")
    auth_screen()
    st.stop()

user=st.session_state.get("sb_user",{})
with st.sidebar:
    st.markdown("## ✈️ Analyzer menu")
    st.caption(f"Signed in: {user.get('email','')}")
    if st.button("Sign out",use_container_width=True):
        try: client.auth.sign_out()
        except Exception: pass
        for k in ["sb_access","sb_refresh","sb_user"]: st.session_state.pop(k,None)
        st.rerun()
    manual=st.text_area("Manual multipliers",placeholder="1.24\n2.15\n1.00\n8.72",height=120)
    if st.button("＋ Save manual results",use_container_width=True):
        vals=[]
        for token in manual.replace(",","\n").replace(";","\n").splitlines():
            try:
                v=float(token.strip().lower().replace("x",""))
                if np.isfinite(v) and v>=1: vals.append(v)
            except: pass
        if vals:
            try:
                payload=[{"multiplier":v,"source":"manual","user_id":user["id"]} for v in vals]
                client.table("rounds").insert(payload).execute()
                st.success(f"Saved {len(vals)} results."); st.rerun()
            except Exception as e: st.error(f"Could not save results: {e}")
        else: st.warning("Enter valid multipliers of 1.00x or higher.")
    upload=st.file_uploader("Import CSV",type=["csv"])
    if upload and st.button("Import CSV",use_container_width=True):
        try:
            raw=pd.read_csv(upload)
            if "multiplier" not in raw.columns: raise ValueError("CSV must contain a multiplier column.")
            raw["multiplier"]=pd.to_numeric(raw["multiplier"],errors="coerce")
            raw=raw.dropna(subset=["multiplier"]); raw=raw[raw.multiplier>=1]
            payload=[]
            for _,r in raw.iterrows():
                payload.append({"multiplier":float(r.multiplier),"source":"csv","user_id":user["id"]})
            if payload: client.table("rounds").insert(payload).execute()
            st.success(f"Imported {len(payload)} results."); st.rerun()
        except Exception as e: st.error(str(e))

def fetch():
    rows=client.table("rounds").select("id,multiplier,recorded_at,source").order("id").execute().data
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id","multiplier","recorded_at","source"])

data=fetch()
if data.empty:
    st.info("No rounds saved yet. Add your results in the sidebar or import a CSV.")
    st.stop()
data["multiplier"]=pd.to_numeric(data.multiplier)
data["round_no"]=np.arange(1,len(data)+1)
lo=float(data.multiplier.min()); hi=float(data.multiplier.max())
if hi<=lo: hi=lo+0.01
with st.expander("⚙️ Filter dashboard"):
    low,high=st.slider("Multiplier range",lo,hi,(lo,hi))
    sources=st.multiselect("Source",["manual","csv","sample"],default=["manual","csv","sample"])
f=data[data.multiplier.between(low,high)&data.source.isin(sources)]
if f.empty: st.warning("No rows match your filters."); st.stop()
v=f.multiplier.to_numpy(); n=len(v)
m1,m2,m3,m4=st.columns(4)
m1.metric("Rounds tracked",n); m2.metric("Average",f"{np.mean(v):.2f}x")
m3.metric("Below 2x",f"{np.mean(v<2)*100:.1f}%"); m4.metric("5x or higher",f"{np.mean(v>=5)*100:.1f}%")
overview,distribution,analysis,records=st.tabs(["📊 Overview","📈 Distribution","🧪 Analysis lab","🗂️ Records"])
with overview:
    left,right=st.columns([1.5,1])
    with left:
        fig=px.line(f,x="round_no",y="multiplier",markers=True,labels={"round_no":"Entry","multiplier":"Multiplier (x)"})
        fig.update_traces(line=dict(color="#b66cff",width=3),marker=dict(color="#e6c8ff",size=7))
        fig.update_layout(height=340,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_color="#ddd",margin=dict(l=5,r=5,t=10,b=5))
        st.plotly_chart(fig,use_container_width=True)
    with right:
        recent=f.tail(10).iloc[::-1][["round_no","multiplier"]].copy()
        recent.multiplier=recent.multiplier.map(lambda x:f"{x:.2f}x")
        st.dataframe(recent,hide_index=True,use_container_width=True)
with distribution:
    fig=px.histogram(f,x="multiplier",nbins=30)
    fig.update_layout(height=350,paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_color="#ddd")
    st.plotly_chart(fig,use_container_width=True)
    st.write(f"Median: **{np.median(v):.2f}x** · 90th percentile: **{np.quantile(v,.9):.2f}x** · Maximum: **{np.max(v):.2f}x**")
with analysis:
    event=st.selectbox("Historical event",["Below 2x","At least 2x","At least 5x","At least 10x"])
    mask={"Below 2x":v<2,"At least 2x":v>=2,"At least 5x":v>=5,"At least 10x":v>=10}[event]
    hits=int(mask.sum()); rate=hits/n; z=1.96; den=1+z*z/n
    center=(rate+z*z/(2*n))/den; half=z*np.sqrt(rate*(1-rate)/n+z*z/(4*n*n))/den
    a,b,c=st.columns(3); a.metric("Observed rate",f"{rate*100:.1f}%"); b.metric("Matches",f"{hits}/{n}"); c.metric("95% interval",f"{max(0,center-half)*100:.1f}–{min(1,center+half)*100:.1f}%")
    st.warning("Historical rates describe your saved sample. They cannot reliably predict the next independent round.")
with records:
    st.dataframe(f[["id","multiplier","recorded_at","source"]].iloc[::-1],hide_index=True,use_container_width=True)
    st.download_button("Download CSV backup",f[["multiplier","recorded_at","source"]].to_csv(index=False).encode(),"aviator_backup.csv","text/csv")
    if st.button("Delete my latest result"):
        try:
            latest=client.table("rounds").select("id").order("id",desc=True).limit(1).execute().data
            if latest: client.table("rounds").delete().eq("id",latest[0]["id"]).execute()
            st.rerun()
        except Exception as e: st.error(str(e))
st.caption("Private, account-based historical analytics. No next-round predictions or betting signals.")
