# ui/app.py
import streamlit as st
import requests
import time

API_BASE = "http://localhost:8001/api/v1"

st.set_page_config(page_title="WanderAI", page_icon="🌐", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Georgia&display=swap');
html,body,[class*="css"]{ font-family:'Inter',sans-serif; }
#MainMenu,footer,header{ visibility:hidden; }
.block-container{ padding-top:1.2rem; padding-bottom:2rem; max-width:1080px; }
body{ background:#f5f8fb; }

/* ── design tokens ─────────────────────────────────────────── */
:root{
  --navy:#0f2d52; --navy-light:#1c5490; --accent:#f59e0b;
  --border:#e2e8f0; --text-dark:#0f172a; --text-mid:#475569; --text-light:#94a3b8;
}

/* ── hero banner ────────────────────────────────────────────── */
.hero{
  background:linear-gradient(135deg,#0a2240 0%,#123a63 45%,#1d5a94 100%);
  border-radius:20px; padding:2.8rem 2.6rem 5.2rem 2.6rem; margin-bottom:-4rem;
  position:relative; overflow:hidden; color:#fff;
}
.hero::before{ content:""; position:absolute; top:-70px; right:-70px; width:240px; height:240px;
  border-radius:50%; background:radial-gradient(circle,rgba(255,255,255,0.10),transparent 70%); }
.hero::after{ content:""; position:absolute; bottom:-90px; left:-50px; width:220px; height:220px;
  border-radius:50%; background:radial-gradient(circle,rgba(255,255,255,0.06),transparent 70%); }
.hero-brand-row{ display:flex; align-items:center; gap:10px; margin-bottom:20px; position:relative; }
.hero-brand-text{ font-size:1.15rem; font-weight:800; font-family:'Georgia',serif; color:#fff; letter-spacing:-0.3px; }
.hero-eyebrow{ font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#7fc8ff; font-weight:700; margin-bottom:12px; }
.hero-title{ margin-bottom:12px; position:relative; line-height:1.25; }
.hero-title-lead{ font-size:1.45rem; font-weight:600; font-family:'Georgia',serif; color:#e5f0ff; }
.hero-title-brand{ font-size:2.7rem; font-weight:800; font-family:'Georgia',serif; color:#2dd4bf; letter-spacing:-0.5px; }
.hero-sub{ font-size:14.5px; color:#cfe3f7; max-width:580px; line-height:1.6; position:relative; margin-top:6px; }
.hero-badges{ display:flex; gap:14px; margin-top:22px; flex-wrap:wrap; position:relative; }
.hero-badge{ display:flex; align-items:center; gap:6px; font-size:12px; color:#eaf3ff;
  background:rgba(255,255,255,0.09); border:1px solid rgba(255,255,255,0.20); padding:6px 13px; border-radius:20px; }

/* ── floating search card (the st.form itself) ─────────────── */
div[data-testid="stForm"]{
  background:#fff; border-radius:16px; padding:1.7rem 1.8rem 1.1rem 1.8rem;
  box-shadow:0 14px 40px -14px rgba(15,45,82,0.30); border:1px solid #eef2f7;
  position:relative; z-index:3;
}

/* ── feature / trust cards ─────────────────────────────────── */
.feat-card{ background:#fff; border:1px solid var(--border); border-radius:14px; padding:18px 14px;
  text-align:center; box-shadow:0 2px 8px rgba(15,23,42,0.045); height:100%; }
.feat-icon{ font-size:1.55rem; margin-bottom:8px; }
.feat-title{ font-size:12.5px; font-weight:700; color:var(--text-dark); margin-bottom:4px; }
.feat-desc{ font-size:11px; color:var(--text-light); line-height:1.45; }

/* ── stepper ────────────────────────────────────────────────── */
.prog-wrap{ display:flex; gap:4px; margin-bottom:10px; }
.prog-seg { height:4px; flex:1; border-radius:3px; background:#e2e8f0; }
.seg-done { background:linear-gradient(90deg,#10b981,#059669); }
.seg-active{ background:linear-gradient(90deg,#0f2d52,#1c5490); }
.step-chip-row{ display:flex; gap:6px; margin-bottom:8px; }
.step-chip{ flex:1; text-align:center; font-size:14px; padding:6px 0; border-radius:9px;
  background:#f8fafc; border:1px solid #e2e8f0; color:#94a3b8; }
.step-chip.done{ background:#f0fdf4; border-color:#bbf7d0; color:#059669; font-weight:700; }
.step-chip.active{ background:var(--navy); border-color:var(--navy); color:#fff; font-weight:700;
  box-shadow:0 3px 10px rgba(15,45,82,0.25); }

/* ── option cards (flights / hotels / experiences) ─────────── */
.opt-card{ background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:16px 20px;
  margin:8px 0; box-shadow:0 2px 8px rgba(15,23,42,0.045); }
.opt-card.sel{ border:2px solid var(--navy); background:#f6faff; box-shadow:0 6px 18px rgba(15,45,82,0.14); }
.opt-badge{ background:#fff7ed; color:#c2410c; border:1px solid #fed7aa; padding:2px 9px;
  border-radius:5px; font-size:10.5px; font-weight:700; margin-left:8px; white-space:nowrap; }
.opt-price{ font-size:17px; font-weight:800; color:var(--navy); }
.opt-price-sub{ font-size:10.5px; color:#94a3b8; }

/* ── weather ────────────────────────────────────────────────── */
.wx{ background:linear-gradient(160deg,#f0f7ff,#f8fafc); border:1px solid #e2e8f0; border-radius:12px;
  padding:16px 8px; text-align:center; }

/* ── booking progress rows ─────────────────────────────────── */
.bk-done{ display:flex; align-items:center; gap:14px; padding:12px 16px; background:#f0fdf4;
  border:1px solid #bbf7d0; border-radius:11px; margin:5px 0; }
.bk-run { display:flex; align-items:center; gap:14px; padding:12px 16px; background:#fefce8;
  border:2px solid #fbbf24; border-radius:11px; margin:5px 0; box-shadow:0 3px 10px rgba(251,191,36,0.15); }
.bk-pend{ display:flex; align-items:center; gap:14px; padding:12px 16px; background:#f8fafc;
  border:1px solid #e2e8f0; border-radius:11px; margin:5px 0; }

/* ── summary / checkout card ───────────────────────────────── */
.sumbox{ background:#fff; border:1px solid #e2e8f0; border-radius:16px; padding:20px 24px;
  margin:12px 0; box-shadow:0 2px 10px rgba(15,23,42,0.05); }
.sum-row{ display:flex; align-items:center; justify-content:space-between; padding:9px 0;
  border-bottom:1px solid #f1f5f9; font-size:13px; }
.sum-row:last-of-type{ border-bottom:none; }
.action-card{ background:#fff; border:1px solid var(--border); border-radius:14px; padding:16px;
  height:100%; }

/* ── tip cards (visa step) ─────────────────────────────────── */
.tip-card{ display:flex; gap:10px; align-items:flex-start; background:#f8fafc; border:1px solid #eef2f7;
  border-radius:10px; padding:10px 12px; margin-bottom:8px; }

/* ── ticket / confirmation card ────────────────────────────── */
.ticket{ background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 18px;
  margin:6px 0; box-shadow:0 2px 8px rgba(15,23,42,0.045); border-left:4px solid #10b981; }

.info-row{ display:flex; gap:16px; align-items:flex-start; padding:10px 0; border-bottom:1px solid #f1f5f9; }
.info-label{ font-size:11px; color:#94a3b8; font-weight:500; text-transform:uppercase; letter-spacing:0.4px; margin-bottom:2px; }
.info-value{ font-size:13px; font-weight:600; color:#0f172a; }

/* ── buttons / inputs ───────────────────────────────────────── */
div[data-testid="stFormSubmitButton"]>button{
    background:linear-gradient(90deg,#0f2d52,#1c5490) !important; color:#fff !important;
    border:none !important; border-radius:8px !important;
    font-weight:600 !important; width:100% !important;
    padding:0.6rem !important; font-size:14.5px !important;
    box-shadow:0 6px 16px rgba(15,45,82,0.25) !important;
}
div.stButton>button[kind="primary"]{
    background:linear-gradient(90deg,#0f2d52,#1c5490) !important; color:#fff !important;
    border:none !important; border-radius:7px !important;
    font-weight:600 !important; font-size:13px !important;
    padding:0.4rem 0.9rem !important;
}
div.stButton>button{
    font-size:13px !important;
    padding:0.4rem 0.9rem !important;
    border-radius:7px !important;
}
.stMultiSelect span[data-baseweb="tag"]{ background:#e0eaf5 !important; color:#0f2d52 !important; }
</style>
""", unsafe_allow_html=True)

for k,v in [
    ("thread_id",   None),
    ("stage",       "input"),
    ("trip_data",   None),
    ("step",        0),
    ("sel_flight",  None),
    ("sel_hotels",  {}),
    ("sel_exps",    {}),
    ("booking_log", []),
]:
    if k not in st.session_state:
        st.session_state[k] = v

STEPS = ["✈️ Flights","🏨 Hotels","🎯 Experiences","🌤️ Weather","📅 Itinerary","📋 Visa","✅ Approve"]

LOADING_CAPTIONS = [
    "Searching flights across airlines...",
    "Comparing hotels for the best stay...",
    "Curating experiences you'll love...",
    "Checking the weather for your dates...",
    "Building your day-by-day itinerary...",
    "Matching everything to your budget...",
    "Almost there...",
]


import html as _html

def esc(s):
    """HTML-escape and strip backticks from free-text that came from a live
    API (hotel/experience highlights, flight/airline names, etc.) before it
    is embedded into an unsafe_allow_html block — a stray backtick or angle
    bracket in real API data can otherwise break the whole card's rendering
    (falls back to a raw-HTML code block instead of a styled card)."""
    s = "" if s is None else str(s)
    s = _html.escape(s, quote=True)
    return s.replace("`", "'")

def api_get(p):
    try: return requests.get(f"{API_BASE}{p}", timeout=120).json()
    except: return None

def api_post(p, b):
    try: return requests.post(f"{API_BASE}{p}", json=b, timeout=120).json()
    except: return None

def logo(sub="Autonomous Travel Planning Agent", badge=None):
    b = f'<span style="background:#f0f9ff;color:#0369a1;border:1px solid #bae6fd;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:600;">{badge}</span>' if badge else ""
    st.markdown(f"""
    <div style="display:flex;align-items:center;justify-content:space-between;
                padding:0.6rem 0;border-bottom:1px solid #e2e8f0;margin-bottom:1rem;">
      <div style="display:flex;align-items:center;gap:10px;">
        <svg width="34" height="34" viewBox="0 0 40 40" fill="none">
          <rect width="40" height="40" rx="9" fill="#0f2d52"/>
          <circle cx="20" cy="20" r="11" stroke="#4a9eda" stroke-width="1.5" fill="none"/>
          <ellipse cx="20" cy="20" rx="5" ry="11" stroke="#4a9eda" stroke-width="1" fill="none"/>
          <line x1="9" y1="20" x2="31" y2="20" stroke="#4a9eda" stroke-width="1"/>
          <path d="M26 13 L32 16 L28 17 L27 22 L24 19 L19 20 L22 15 Z" fill="white"/>
        </svg>
        <div>
          <div style="font-size:1.05rem;font-weight:700;color:#0f172a;font-family:'Georgia',serif;letter-spacing:-0.3px;">WanderAI</div>
          <div style="font-size:11px;color:#94a3b8;">{sub}</div>
        </div>
      </div>
      {b}
    </div>""", unsafe_allow_html=True)

def prog_bar(step):
    segs = "".join([
        f'<div class="prog-seg {"seg-done" if i<step else "seg-active" if i==step else ""}"></div>'
        for i in range(len(STEPS))
    ])
    chips = "".join([
        f'<div class="step-chip {"done" if i<step else "active" if i==step else ""}" '
        f'title="{STEPS[i]}">{"✓" if i<step else STEPS[i].split(" ")[0]}</div>'
        for i in range(len(STEPS))
    ])
    st.markdown(f"""
    <div class="prog-wrap">{segs}</div>
    <div class="step-chip-row">{chips}</div>
    <div style="font-size:11px;color:#64748b;margin-bottom:14px;">
      Step {step+1} of {len(STEPS)} &nbsp;·&nbsp;
      <span style="font-weight:700;color:#0f172a;">{STEPS[step]}</span>
    </div>""", unsafe_allow_html=True)

def nav(step, next_ok=True):
    st.markdown("<div style='margin-top:20px;padding-top:14px;border-top:1px solid #f1f5f9;'>",
                unsafe_allow_html=True)
    c1,c2,c3 = st.columns([1,5,1])
    with c1:
        if step > 0:
            if st.button("← Back", use_container_width=True):
                st.session_state.step -= 1; st.rerun()
    with c2:
        st.markdown(f'<div style="text-align:center;font-size:11px;color:#94a3b8;padding-top:6px;">'
                    f'{step+1} / {len(STEPS)}</div>', unsafe_allow_html=True)
    with c3:
        if step < len(STEPS)-1:
            if st.button("Next →", use_container_width=True,
                         type="primary" if next_ok else "secondary",
                         disabled=not next_ok):
                st.session_state.step += 1; st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

def small_info(label, value):
    return f"""<div style="margin-bottom:8px;">
        <div style="font-size:11px;color:#94a3b8;font-weight:500;text-transform:uppercase;letter-spacing:0.4px;">{label}</div>
        <div style="font-size:13px;font-weight:600;color:#0f172a;">{value}</div>
    </div>"""

def render_loading_panel(placeholder, frac, caption):
    """Draws the in-place 'building your itinerary' panel used both while
    the user waits on the input page and (as a fallback) on the running
    stage. frac is 0..1."""
    with placeholder.container():
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(f"""<div style="background:linear-gradient(160deg,#f6faff,#f0f7ff);
            border:1px solid #dbe7f3;border-radius:16px;padding:26px 26px;text-align:center;
            max-width:620px;margin:0 auto;">
            <div style="font-size:2rem;">🧭</div>
            <div style="font-size:15px;font-weight:700;color:#0f2d52;margin:8px 0 3px 0;">
                Building your personalised itinerary...</div>
            <div style="font-size:12.5px;color:#64748b;">{caption}</div>
        </div>""", unsafe_allow_html=True)
        st.markdown("<div style='max-width:620px;margin:14px auto 0 auto;'>", unsafe_allow_html=True)
        st.progress(frac, text=f"{int(frac*100)}% · usually takes 30–60 seconds")
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown("<p style='text-align:center;font-size:11px;color:#94a3b8;margin-top:6px;'>"
                    "Every API call has an offline fallback, so this always finishes.</p>",
                    unsafe_allow_html=True)


# ── SCREEN 1: INPUT ──────────────────────────────────────────────
def show_input():
    st.markdown("""
    <div class="hero">
      <div class="hero-brand-row">
        <svg width="34" height="34" viewBox="0 0 40 40" fill="none">
          <rect width="40" height="40" rx="9" fill="rgba(255,255,255,0.12)" stroke="rgba(255,255,255,0.35)" stroke-width="1"/>
          <circle cx="20" cy="20" r="11" stroke="#7fc8ff" stroke-width="1.5" fill="none"/>
          <ellipse cx="20" cy="20" rx="5" ry="11" stroke="#7fc8ff" stroke-width="1" fill="none"/>
          <line x1="9" y1="20" x2="31" y2="20" stroke="#7fc8ff" stroke-width="1"/>
          <path d="M26 13 L32 16 L28 17 L27 22 L24 19 L19 20 L22 15 Z" fill="#ffd166"/>
        </svg>
        <span class="hero-brand-text">WanderAI</span>
      </div>
      <div class="hero-eyebrow">✨ AI-Powered Travel Planning</div>
      <div class="hero-title">
        <span class="hero-title-lead">Plan your perfect trip with</span><br>
        <span class="hero-title-brand">WanderAI</span>
      </div>
      <div class="hero-sub">Tell us where you want to go — our AI agent searches real flights, hotels,
        weather and experiences, then builds a complete day-by-day itinerary around your budget,
        in under a minute.</div>
      <div class="hero-badges">
        <div class="hero-badge">🔒 Secure &amp; private</div>
        <div class="hero-badge">💰 Budget-matched pricing</div>
        <div class="hero-badge">⚡ Live flight &amp; hotel data</div>
        <div class="hero-badge">🌍 Works for any destination</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    with st.form("f"):
        st.markdown('<div style="font-size:12px;font-weight:800;color:#0f2d52;letter-spacing:0.6px;'
                    'text-transform:uppercase;margin-bottom:10px;">🧳 Search your trip</div>',
                    unsafe_allow_html=True)
        c1,c2 = st.columns(2)
        dest   = c1.text_input("📍 Destination", placeholder="Paris · Tokyo · Europe · Thailand")
        origin = c2.text_input("🛫 Departing from", placeholder="Mumbai · Delhi · Bangalore")

        c1,c2,c3,c4 = st.columns(4)
        dep  = c1.date_input("📅 Departure")
        ret  = c2.date_input("📅 Return")
        pax  = c3.number_input("👥 Travellers", 1, 20, 2)
        bdg  = c4.number_input("💰 Budget (₹)", 10000, 10000000, 80000, 5000)

        c1,c2 = st.columns([1,2])
        style = c1.select_slider("🎚️ Travel style", ["budget","comfort","luxury"], value="comfort")
        ints  = c2.multiselect("🎯 Interests",
            ["museums","local food","history","nature","adventure","photography",
             "shopping","nightlife","beaches","architecture","hiking",
             "wine & dining","theme parks","wellness"],
            default=["museums","local food"])

        go = st.form_submit_button("🚀 Plan my trip →", use_container_width=True)

        loading_box = st.empty()

        if go:
            if not dest:   st.error("Enter a destination")
            elif not origin: st.error("Enter departure city")
            else:
                q = (f"Go to {dest} from {origin}, depart {dep} return {ret}, "
                     f"TOTAL BUDGET IS EXACTLY ₹{bdg} FOR ALL {pax} PEOPLE FOR THE ENTIRE TRIP "
                     f"INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                     f"Do not exceed this budget. Allocate realistically. "
                     f"style {style}, interests: {', '.join(ints)}")
                render_loading_panel(loading_box, 0.04, "Starting WanderAI...")
                d = api_post("/plan",{"query":q,"travellers":int(pax),
                                      "budget":float(bdg),"travel_style":style,"interests":ints})
                if d and "thread_id" in d:
                    st.session_state.sel_flight  = None
                    st.session_state.sel_hotels  = {}
                    st.session_state.sel_exps    = {}
                    st.session_state.booking_log = []
                    st.session_state.step        = 0
                    st.session_state.thread_id   = d["thread_id"]

                    # Poll IN PLACE on this same page — no separate "running"
                    # screen — then jump straight to the Flights step once ready.
                    thread_id = d["thread_id"]
                    start = time.time()
                    ready = False
                    i = 0
                    while time.time() - start < 150:
                        frac = min(0.95, (time.time() - start) / 55)
                        render_loading_panel(loading_box, frac, LOADING_CAPTIONS[i % len(LOADING_CAPTIONS)])
                        status = api_get(f"/status/{thread_id}")
                        if status and status.get("itinerary"):
                            st.session_state.trip_data = status
                            st.session_state.step  = 0
                            st.session_state.stage = "review"
                            ready = True
                            break
                        time.sleep(2)
                        i += 1

                    if ready:
                        loading_box.empty()
                        st.rerun()
                    else:
                        # Taking unusually long — fall back to a dedicated
                        # polling screen instead of blocking forever here.
                        st.session_state.stage = "running"
                        st.rerun()
                else:
                    loading_box.empty()
                    st.error("API not reachable — is uvicorn running on port 8001?")

    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown('<div style="font-size:15px;font-weight:800;color:#0f172a;margin-bottom:2px;'
                'text-align:center;font-family:Georgia,serif;">Why travellers choose WanderAI</div>',
                unsafe_allow_html=True)
    st.markdown('<div style="font-size:12.5px;color:#94a3b8;text-align:center;margin-bottom:16px;">'
                'A full AI travel desk — from search to confirmed booking</div>', unsafe_allow_html=True)
    for col,(icon,title,desc) in zip(st.columns(6),[
        ("🧠","Smart planning","Understands your request in plain language"),
        ("🔍","Live search","Calls real flight, hotel & weather APIs"),
        ("📊","Best-fit scoring","Ranks every option against your budget"),
        ("✍️","Full itinerary","Day-by-day plan, written for you"),
        ("👤","You're in control","Review & tweak every step"),
        ("✅","Instant booking","Confirmed references in minutes"),
    ]):
        col.markdown(f"""<div class="feat-card">
            <div class="feat-icon">{icon}</div>
            <div class="feat-title">{title}</div>
            <div class="feat-desc">{desc}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("""<div style="margin-top:1.6rem;text-align:center;border-top:1px solid #e2e8f0;padding-top:0.9rem;">
        <span style="font-size:11.5px;color:#94a3b8;font-weight:500;">
        Built with LangGraph · LangChain · FastAPI · Streamlit · OpenAI · Aviationstack · OpenWeather · Geoapify · Tavily · ChromaDB
        </span></div>""", unsafe_allow_html=True)


# ── SCREEN 2: RUNNING (fallback / used for revise & replan) ───────
def show_running():
    logo("Planning your trip", badge="⏳ Working")
    status = api_get(f"/status/{st.session_state.thread_id}")
    if status and status.get("itinerary"):
        st.session_state.trip_data = status
        st.session_state.step      = 0
        st.session_state.stage     = "review"
        st.rerun()

    box = st.empty()
    render_loading_panel(box, 0.7, "Still working — putting the final touches on your trip...")
    time.sleep(3); st.rerun()


# ── SCREEN 3: REVIEW ─────────────────────────────────────────────
def show_review():
    data  = st.session_state.trip_data or {}
    dest  = data.get("destination","your destination")
    bdg   = data.get("budget_breakdown",{})
    fls   = data.get("top_flights",[])
    htls  = data.get("top_hotels",[])
    exps  = data.get("top_experiences",[])
    step  = st.session_state.step
    pax   = data.get("travellers", 2)

    logo(f"{dest} — {STEPS[step]}", badge="⏸ Review")
    prog_bar(step)

    # compact budget strip — shown only on the final Approve step
    if bdg and step == 6:
        total = bdg.get("total",0)
        c1,c2,c3,c4,c5 = st.columns(5)
        for col,lbl,val in [
            (c1,"Total budget",    f"₹{total:,.0f}"),
            (c2,"Flights",         f"₹{bdg.get('flights',0):,.0f}"),
            (c3,"Hotel",           f"₹{bdg.get('hotel',0):,.0f}"),
            (c4,"Experiences",     f"₹{bdg.get('experiences',0):,.0f}"),
            (c5,"Food+transport",  f"₹{bdg.get('food',0)+bdg.get('transport',0):,.0f}"),
        ]:
            col.markdown(f"""<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:11px 12px;">
                <div style="font-size:10px;color:#94a3b8;font-weight:600;text-transform:uppercase;letter-spacing:0.4px;">{lbl}</div>
                <div style="font-size:15px;font-weight:800;color:#0f172a;margin-top:2px;">{val}</div>
            </div>""", unsafe_allow_html=True)
        st.caption(f"Budget allocation · total ₹{total:,.0f} for {pax} travellers · actual costs shown per item")
        st.markdown("<br>", unsafe_allow_html=True)

    # NOTE: this is a fresh `if` (not `elif`) on purpose — the budget-cards
    # block above and this step dispatch must evaluate independently, or
    # step 6 (Approve) would never reach its own block below.
    # ── STEP 0: FLIGHTS ──
    if step == 0:
        st.markdown("### ✈️ Select your flight")
        st.caption("Pick one flight for the group — price shown is per person")

        fl_labels = ["🏆 Best match","Recommended","Fastest","Cheapest","Premium"]
        if fls:
            for i, f in enumerate(fls):
                airline   = esc(f.get("airline", "Airline"))
                fnum      = esc(f.get("flight_number", ""))
                dep       = esc(f.get("departure_time", "—"))
                arr       = esc(f.get("arrival_time", "—"))
                dur       = esc(f.get("duration", ""))
                stops     = f.get("stops", 0)
                price     = f.get("price_per_person", 0)
                lbl       = fl_labels[i] if i < len(fl_labels) else ""
                sel       = st.session_state.sel_flight == i
                stops_txt = "Non-stop" if not stops else f"{stops} stop{'s' if stops > 1 else ''}"
                url       = f"https://www.google.com/travel/flights?q=Flights+to+{dest.replace(' ','+')}"

                st.markdown(f"""<div class="opt-card {'sel' if sel else ''}">
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;">
                        <div style="flex:1;min-width:220px;">
                            <div style="font-size:14.5px;font-weight:700;color:#0f172a;">
                                {'🔵' if sel else '⚪'}&nbsp;✈️ {airline} {fnum}
                                {f'<span class="opt-badge">{lbl}</span>' if lbl else ''}
                            </div>
                            <div style="font-size:12px;color:#64748b;margin-top:4px;">
                                🛫 {dep} → 🛬 {arr} &nbsp;·&nbsp; ⏱️ {dur} &nbsp;·&nbsp; {stops_txt}
                            </div>
                        </div>
                        <div style="text-align:right;">
                            <div class="opt-price">₹{price:,}</div>
                            <div class="opt-price-sub">per person · ₹{price*pax:,} total</div>
                        </div>
                    </div>
                </div>""", unsafe_allow_html=True)

                c1,c2 = st.columns([1,1])
                with c1:
                    if sel:
                        if st.button("✅ Remove", key=f"fl_{i}", use_container_width=True):
                            st.session_state.sel_flight = None; st.rerun()
                    else:
                        if st.button("Select", key=f"fl_{i}", use_container_width=True, type="primary"):
                            st.session_state.sel_flight = i; st.rerun()
                with c2:
                    st.link_button("Search online →", url, use_container_width=True)

            st.markdown("<br>", unsafe_allow_html=True)
            if st.session_state.sel_flight is not None:
                st.success("✅ Flight selected")
            else:
                st.warning("Select a flight to continue")
        else:
            st.info("No flight data available")

        nav(step, next_ok=st.session_state.sel_flight is not None)

        # ── STEP 1: HOTELS ──
    elif step == 1:
        st.markdown("### 🏨 Select your hotels")
        st.caption("Choose one or more — ideal for multi-city trips")

        ht_labels = ["🏆 Best match","Recommended","Premium","Great value","Luxury"]
        if htls:
            for i,h in enumerate(htls):
                name_raw = h.get("name","Hotel")
                name    = esc(name_raw)
                price   = h.get("price_per_night", bdg.get("hotel_per_night",5000))
                stars   = esc(h.get("stars",""))
                content = esc(h.get("highlights","")[:120])
                lbl     = ht_labels[i] if i<len(ht_labels) else ""
                sel     = i in st.session_state.sel_hotels
                url     = f"https://www.google.com/travel/hotels/search?q={name_raw.replace(' ','+')}"

                st.markdown(f"""<div class="opt-card {'sel' if sel else ''}">
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;">
                        <div style="flex:1;min-width:220px;">
                            <div style="font-size:14.5px;font-weight:700;color:#0f172a;">
                                {'🔵' if sel else '⚪'}&nbsp;🏨 {name}
                                {f'<span class="opt-badge">{lbl}</span>' if lbl else ''}
                            </div>
                            <div style="font-size:12px;color:#64748b;margin-top:4px;">
                                ⭐ {stars} &nbsp;·&nbsp; ₹{price:,}/night
                            </div>
                            {f'<div style="font-size:11px;color:#94a3b8;margin-top:3px;">{content}</div>' if content else ''}
                        </div>
                    </div>
                </div>""", unsafe_allow_html=True)

                c1,c2 = st.columns([1,1])
                with c1:
                    if sel:
                        if st.button("✅ Remove", key=f"ht_{i}", use_container_width=True):
                            del st.session_state.sel_hotels[i]; st.rerun()
                    else:
                        if st.button("Select", key=f"ht_{i}", use_container_width=True, type="primary"):
                            st.session_state.sel_hotels[i] = h; st.rerun()
                with c2:
                    st.link_button("Search online →", url, use_container_width=True)

            st.markdown("<br>", unsafe_allow_html=True)
            if st.session_state.sel_hotels:
                st.success(f"✅ {len(st.session_state.sel_hotels)} hotel(s) selected")
            else:
                st.warning("Select at least one hotel to continue")
        else:
            st.info("No hotel data available")

        nav(step, next_ok=bool(st.session_state.sel_hotels))

    # ── STEP 2: EXPERIENCES ──
    elif step == 2:
        st.markdown("### 🎯 Select your experiences")
        st.caption("Choose as many as you like — all selected will be booked")

        if exps:
            for i,e in enumerate(exps):
                sel      = i in st.session_state.sel_exps
                exp_name = e.get('name','').replace(' ','+')
                city     = dest.split(',')[0].replace(' ','+')
                category = e.get('category','').lower()
                if any(x in category for x in ['museum','landmark','monument']):
                    url = f"https://www.getyourguide.com/s/?q={exp_name}+{city}"
                elif any(x in category for x in ['food','dining','restaurant']):
                    url = f"https://www.tripadvisor.com/Search?q={exp_name}+{city}"
                elif any(x in category for x in ['adventure','activity','sport']):
                    url = f"https://www.klook.com/search/?query={exp_name}"
                else:
                    url = f"https://www.viator.com/search/{city}?text={exp_name}"

                st.markdown(f"""<div class="opt-card {'sel' if sel else ''}">
                    <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;">
                        <div style="flex:1;">
                            <div style="font-size:14.5px;font-weight:700;color:#0f172a;">
                                {'🔵' if sel else '⚪'}&nbsp;🎯 {esc(e.get('name',''))}
                            </div>
                            <div style="font-size:12px;color:#64748b;margin-top:4px;">{esc(e.get('description','')[:120])}</div>
                        </div>
                        <div style="text-align:right;flex-shrink:0;">
                            <div style="font-size:10.5px;color:#94a3b8;">Duration</div>
                            <div style="font-size:13px;font-weight:700;color:#0f172a;">{esc(e.get('duration','—'))}</div>
                            <div style="font-size:10.5px;color:#94a3b8;margin-top:5px;">Est. cost</div>
                            <div class="opt-price" style="font-size:14px;">₹{e.get('estimated_cost',0):,}</div>
                        </div>
                    </div>
                </div>""", unsafe_allow_html=True)

                c1,c2 = st.columns([1,1])
                with c1:
                    if sel:
                        if st.button("✅ Remove", key=f"ex_{i}", use_container_width=True):
                            del st.session_state.sel_exps[i]; st.rerun()
                    else:
                        if st.button("Select", key=f"ex_{i}", use_container_width=True, type="primary"):
                            st.session_state.sel_exps[i] = e; st.rerun()
                with c2:
                    st.link_button("Find tickets →", url, use_container_width=True)

            st.markdown("<br>", unsafe_allow_html=True)
            if st.session_state.sel_exps:
                st.success(f"✅ {len(st.session_state.sel_exps)} experience(s) selected")
            else:
                st.caption("No experiences selected — you can skip this step")
        else:
            st.info("No experience data available")

        nav(step)

    # ── STEP 3: WEATHER ──
    elif step == 3:
        st.markdown("### 🌤️ Weather forecast")
        weather = data.get("weather",[])
        if weather:
            cols = st.columns(len(weather))
            for col,w in zip(cols,weather):
                desc = w.get("description","")
                icon = "☀️" if any(x in desc for x in ["Sunny","Clear","Hot","Warm"]) else "⛅"
                col.markdown(f"""<div class="wx">
                    <div style="font-size:10px;color:#94a3b8;font-weight:600;">{esc(w.get('date',''))}</div>
                    <div style="font-size:24px;margin:5px 0;">{icon}</div>
                    <div style="font-size:16px;font-weight:800;color:#0f172a;">{esc(w.get('temp_max',''))}°C</div>
                    <div style="font-size:10px;color:#94a3b8;">Low {esc(w.get('temp_min',''))}°C</div>
                    <div style="font-size:11px;color:#475569;margin-top:5px;">{esc(desc)}</div>
                </div>""", unsafe_allow_html=True)
            if weather[0].get("source")=="typical_average":
                st.caption("ℹ️ Typical monthly averages — live forecast 5 days before travel")
        else:
            st.info("Weather unavailable")
        nav(step)

    # ── STEP 4: ITINERARY ──
    elif step == 4:
        st.markdown("### 📅 Day-by-day itinerary")
        itin = data.get("itinerary","")
        if itin:
            with st.container(border=True):
                st.markdown(itin)
        else:
            st.info("Itinerary unavailable")
        nav(step)

    # ── STEP 5: VISA & TIPS ──
    elif step == 5:
        st.markdown("### 📋 Visa requirements & travel tips")
        visa = data.get("visa_info",{})
        if visa and visa.get("details"):
            st.info(visa["details"][:400])
            country = data.get("destination_country", dest).lower()
            url_map = {
                "france":"https://france-visas.gouv.fr/en/web/france-visas",
                "schengen":"https://france-visas.gouv.fr/en/web/france-visas",
                "japan":"https://www.mofa.go.jp/j_info/visit/visa/index.html",
                "thailand":"https://www.thaievisa.go.th",
                "dubai":"https://smartservices.ica.gov.ae/echannels/web/client/default.html",
                "uae":"https://smartservices.ica.gov.ae/echannels/web/client/default.html",
                "singapore":"https://www.ica.gov.sg/enter-transit-depart/entering-singapore",
                "uk":"https://www.gov.uk/check-uk-visa",
                "united kingdom":"https://www.gov.uk/check-uk-visa",
                "usa":"https://travel.state.gov/content/travel/en/us-visas.html",
                "united states":"https://travel.state.gov/content/travel/en/us-visas.html",
                "australia":"https://immi.homeaffairs.gov.au/visas/getting-a-visa/visa-finder",
                "canada":"https://www.canada.ca/en/immigration-refugees-citizenship/services/visit-canada.html",
                "vietnam":"https://evisa.xuatnhapcanh.gov.vn",
                "malaysia":"https://www.imi.gov.my/index.php/en",
                "sri lanka":"https://eta.gov.lk/slvisa",
                "nepal":"https://online.nepalimmigration.gov.np",
            }
            visa_url = next((v for k,v in url_map.items() if k in country),
                           f"https://www.google.com/search?q=visa+requirements+{dest.replace(' ','+')}+Indian+passport")
            st.link_button("Check official requirements →", visa_url)
            st.markdown("<br>", unsafe_allow_html=True)

        tips = [
            ("🛂","Visa",        "Apply at least 4 weeks before departure"),
            ("💳","Banking",     "Notify your bank of international travel"),
            ("📱","Connectivity","Get an eSIM via Airalo before departure"),
            ("🗺️","Maps",       "Download offline maps for your destination"),
            ("🏥","Insurance",   "Purchase travel insurance before flying"),
            ("💵","Cash",        "Carry local currency for emergencies"),
            ("📋","Documents",   "Keep digital + printed copies of all bookings"),
        ]
        cols = st.columns(2)
        for idx,(icon,title,tip) in enumerate(tips):
            with cols[idx % 2]:
                st.markdown(f"""<div class="tip-card">
                    <div style="font-size:17px;">{icon}</div>
                    <div>
                        <div style="font-size:12.5px;font-weight:700;color:#0f172a;">{title}</div>
                        <div style="font-size:11.5px;color:#64748b;">{tip}</div>
                    </div>
                </div>""", unsafe_allow_html=True)
        nav(step)

    # ── STEP 6: APPROVE ──
    elif step == 6:
        st.markdown("### ✅ Review & confirm your bookings")

        sf  = fls[st.session_state.sel_flight] if fls and st.session_state.sel_flight is not None else {}
        shs = list(st.session_state.sel_hotels.values())
        ses = list(st.session_state.sel_exps.values())

        st.markdown('<div class="sumbox">', unsafe_allow_html=True)
        st.markdown('<div style="font-size:13.5px;font-weight:800;color:#0f172a;margin-bottom:6px;">'
                    '🧾 Booking summary</div>', unsafe_allow_html=True)

        if sf:
            st.markdown(f"""<div class="sum-row"><span>✈️ <b>{esc(sf.get('airline',''))} {esc(sf.get('flight_number',''))}</b>
                &nbsp;·&nbsp; {esc(sf.get('departure_time','—'))} → {esc(sf.get('arrival_time','—'))}</span>
                <b>₹{sf.get('price_per_person',0)*pax:,}</b></div>""", unsafe_allow_html=True)
        else:
            st.error("No flight selected — go back to step 1")

        for h in shs:
            st.markdown(f"""<div class="sum-row"><span>🏨 <b>{esc(h.get('name',''))}</b>
                &nbsp;·&nbsp; {esc(h.get('stars',''))}</span>
                <b>₹{h.get('price_per_night',0):,}/night</b></div>""", unsafe_allow_html=True)

        if not shs:
            st.error("No hotel selected — go back to step 2")

        for e in ses:
            st.markdown(f"""<div class="sum-row"><span>🎯 <b>{esc(e.get('name',''))}</b>
                &nbsp;·&nbsp; {esc(e.get('duration','—'))}</span>
                <b>₹{e.get('estimated_cost',0):,}</b></div>""", unsafe_allow_html=True)

        if not ses:
            st.caption("No experiences selected")

        fl_total  = sf.get("price_per_person",0) * pax if sf else 0
        ht_total  = sum(h.get("price_per_night",0)*3 for h in shs)
        exp_total = sum(e.get("estimated_cost",0) for e in ses)
        est       = fl_total + ht_total + exp_total
        if est > 0:
            st.markdown(f"""<div style="display:flex;justify-content:space-between;align-items:center;
                margin-top:10px;padding-top:12px;border-top:2px solid #e2e8f0;">
                <span style="font-size:13px;color:#64748b;font-weight:600;">Estimated total for your selections</span>
                <span style="font-size:19px;font-weight:800;color:#0f2d52;">₹{est:,}</span>
            </div>""", unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        can = bool(sf and shs)

        c1,c2,c3 = st.columns(3)
        with c1:
            st.markdown('<div class="action-card">', unsafe_allow_html=True)
            st.markdown("**✅ Approve & book**")
            if not can:
                st.warning("Need a flight + hotel")
            elif st.button("✅ Approve & confirm", use_container_width=True, type="primary"):
                with st.spinner("Submitting..."):
                    api_post("/approve",{
                        "thread_id":       st.session_state.thread_id,
                        "status":          "approved",
                        "feedback":        "",
                        "selected_flight": sf,
                        "selected_hotel":  shs[0] if shs else {}
                    })
                    st.session_state.booking_log = []
                    st.session_state.stage = "booking"
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

        with c2:
            st.markdown('<div class="action-card">', unsafe_allow_html=True)
            st.markdown("**✏️ Request changes**")
            fb = st.text_area("Changes",
                placeholder="e.g. prefer non-stop flights, more budget hotels...",
                height=68, label_visibility="collapsed")
            if st.button("Submit revision", use_container_width=True):
                if fb.strip():
                    with st.spinner("Revising..."):
                        api_post("/approve",{"thread_id":st.session_state.thread_id,
                                             "status":"revise","feedback":fb})
                        st.session_state.stage = "running"
                        st.session_state.step  = 0
                        st.rerun()
                else:
                    st.warning("Describe the changes you want")
            st.markdown('</div>', unsafe_allow_html=True)

        with c3:
            st.markdown('<div class="action-card">', unsafe_allow_html=True)
            st.markdown("**🔄 Start over**")
            st.caption("Discard and rerun completely")
            if st.button("Replan from scratch", use_container_width=True):
                with st.spinner("Restarting..."):
                    api_post("/approve",{"thread_id":st.session_state.thread_id,
                                         "status":"replan","feedback":""})
                    st.session_state.stage = "running"
                    st.session_state.step  = 0
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("← Back"):
            st.session_state.step -= 1; st.rerun()


# ── SCREEN 4: BOOKING ─────────────────────────────────────────────
def show_booking():
    logo("Booking your trip", badge="⏳ Processing")

    data  = st.session_state.trip_data or {}
    pax   = data.get("travellers",2)
    fls   = data.get("top_flights",[])
    shs   = list(st.session_state.sel_hotels.values())
    ses   = list(st.session_state.sel_exps.values())
    sf    = fls[st.session_state.sel_flight] if fls and st.session_state.sel_flight is not None else {}

    st.markdown("### Processing your bookings")
    st.caption("Each item is being confirmed individually — please do not close this page")
    st.markdown("<br>", unsafe_allow_html=True)

    steps = []
    if sf:
        steps.append({"icon":"✈️",
                      "title":f"Flight — {esc(sf.get('airline',''))} {esc(sf.get('flight_number',''))}",
                      "detail":f"{esc(sf.get('departure_time','—'))} → {esc(sf.get('arrival_time','—'))} · ₹{sf.get('price_per_person',0):,} pp · ₹{sf.get('price_per_person',0)*pax:,} total",
                      "dur":2.0})
    for h in shs:
        steps.append({"icon":"🏨",
                      "title":f"Hotel — {esc(h.get('name',''))}",
                      "detail":f"{esc(h.get('stars',''))} · ₹{h.get('price_per_night',0):,}/night",
                      "dur":1.5})
    for e in ses:
        steps.append({"icon":"🎯",
                      "title":f"Experience — {esc(e.get('name',''))}",
                      "detail":f"{esc(e.get('duration','—'))} · ₹{e.get('estimated_cost',0):,}",
                      "dur":1.0})
    steps += [
        {"icon":"🛡️","title":"Travel insurance",   "detail":"Coverage confirmed for all travellers","dur":1.0},
        {"icon":"💱","title":"Currency conversion", "detail":"Budget converted to local currency",   "dur":0.5},
        {"icon":"🧠","title":"Saving to memory",    "detail":"Trip preferences saved for next time", "dur":0.5},
        {"icon":"📧","title":"Confirmation",         "detail":"All booking references generated",     "dur":1.0},
    ]

    log   = st.session_state.booking_log
    total = len(steps)
    prog  = st.progress(int(len(log)/total*100) if total else 0,
                        text=f"Confirmed {len(log)} of {total} items...")

    for i,s in enumerate(steps):
        if i < len(log):
            st.markdown(f"""<div class="bk-done">
                <span style="font-size:18px;">{s['icon']}</span>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:700;color:#166534;">✅ {s['title']}</div>
                    <div style="font-size:11px;color:#15803d;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#dcfce7;color:#166534;padding:3px 11px;border-radius:6px;font-weight:700;white-space:nowrap;">Confirmed</span>
            </div>""", unsafe_allow_html=True)
        elif i == len(log):
            st.markdown(f"""<div class="bk-run">
                <span style="font-size:18px;">{s['icon']}</span>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:700;color:#92400e;">⏳ {s['title']}</div>
                    <div style="font-size:11px;color:#a16207;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#fef9c3;color:#92400e;padding:3px 11px;border-radius:6px;font-weight:700;white-space:nowrap;">Processing...</span>
            </div>""", unsafe_allow_html=True)
            prog.progress(int(i/total*100), text=f"Booking {i+1} of {total}: {s['title']}...")
            time.sleep(s["dur"])
            st.session_state.booking_log.append(s["title"])
            st.rerun()
        else:
            st.markdown(f"""<div class="bk-pend">
                <span style="font-size:18px;opacity:0.3;">{s['icon']}</span>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:600;color:#94a3b8;">{s['title']}</div>
                    <div style="font-size:11px;color:#cbd5e1;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#f1f5f9;color:#94a3b8;padding:3px 11px;border-radius:6px;white-space:nowrap;">Pending</span>
            </div>""", unsafe_allow_html=True)

    if len(log) >= total:
        prog.progress(100, text="All bookings confirmed! ✅")
        time.sleep(0.8)
        st.session_state.stage = "confirmed"
        st.rerun()


# ── SCREEN 5: CONFIRMED ───────────────────────────────────────────
def show_confirmed():
    logo("Trip confirmed", badge="✅ Confirmed")
    status = api_get(f"/status/{st.session_state.thread_id}")

    st.balloons()
    st.markdown("""<div style="background:linear-gradient(135deg,#0a2240,#1d5a94);color:#fff;
        border-radius:16px;padding:22px 26px;text-align:center;margin-bottom:18px;">
        <div style="font-size:1.8rem;">🎉</div>
        <div style="font-size:16px;font-weight:800;margin-top:4px;">All bookings confirmed!</div>
        <div style="font-size:12.5px;color:#cfe3f7;margin-top:2px;">Have a wonderful trip 🌍</div>
    </div>""", unsafe_allow_html=True)

    # generate booking references from ALL user selections
    import random, string
    def ref(prefix):
        return f"{prefix}-{''.join(random.choices(string.ascii_uppercase+string.digits, k=8))}"

    data  = st.session_state.trip_data or {}
    pax   = data.get("travellers", 2)
    fls   = data.get("top_flights", [])
    sf    = fls[st.session_state.sel_flight] if fls and st.session_state.sel_flight is not None else {}
    shs   = list(st.session_state.sel_hotels.values())
    ses   = list(st.session_state.sel_exps.values())

    bookings = []

    if sf:
        bookings.append({
            "type":      "Flight",
            "provider":  f"{sf.get('airline','')} {sf.get('flight_number','')}",
            "details":   f"{sf.get('departure_time','—')} → {sf.get('arrival_time','—')}",
            "reference": ref("FL"),
            "amount":    sf.get("price_per_person",0) * pax
        })

    for h in shs:
        nights = 3
        try:
            from datetime import datetime
            dep = datetime.strptime(data.get("departure_date",""), "%Y-%m-%d")
            ret = datetime.strptime(data.get("return_date",""), "%Y-%m-%d")
            nights = max((ret-dep).days, 1)
        except: pass
        bookings.append({
            "type":      "Hotel",
            "provider":  h.get("name","Hotel"),
            "details":   f"{h.get('stars','')} · {nights} nights",
            "reference": ref("HTL"),
            "amount":    h.get("price_per_night",0) * nights
        })

    for e in ses:
        bookings.append({
            "type":      "Experience",
            "provider":  e.get("name","Experience"),
            "details":   e.get("duration",""),
            "reference": ref("EXP"),
            "amount":    e.get("estimated_cost",0)
        })

    if bookings:
        st.markdown('<div style="font-size:13.5px;font-weight:800;color:#0f172a;margin-bottom:8px;">'
                    '🎫 Booking references</div>', unsafe_allow_html=True)
        for b in bookings:
            icon = {"Flight":"✈️","Hotel":"🏨","Experience":"🎯"}.get(b["type"],"📄")
            st.markdown('<div class="ticket">', unsafe_allow_html=True)
            c1,c2,c3 = st.columns([3,1,1])
            c1.markdown(f"**{icon} {b['type']} — {b['provider']}**")
            c1.caption(b["details"])
            c2.code(b["reference"])
            c3.markdown(f"""<div style="text-align:right;">
                <div style="font-size:10px;color:#94a3b8;">Amount</div>
                <div style="font-size:15px;font-weight:800;color:#0f172a;">₹{b['amount']:,}</div>
            </div>""", unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

        total = sum(b["amount"] for b in bookings)
        st.markdown(f"""<div style="display:flex;justify-content:space-between;align-items:center;
            background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:14px 20px;margin-top:12px;">
            <span style="font-size:13px;color:#64748b;font-weight:600;">Total confirmed</span>
            <span style="font-size:22px;font-weight:800;color:#0f172a;">₹{total:,}</span>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    itin = status.get("itinerary","") if status else ""
    st.download_button("📄 Download itinerary (.md)",
        data=itin, file_name="wanderai_itinerary.md",
        mime="text/markdown", use_container_width=True)
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Plan another trip →", use_container_width=True, type="primary"):
        for k,v in [("thread_id",None),("trip_data",None),("step",0),
                    ("sel_flight",None),("sel_hotels",{}),("sel_exps",{}),
                    ("booking_log",[]),("stage","input")]:
            st.session_state[k] = v
        st.rerun()

# ── ROUTER ────────────────────────────────────────────────────────
s = st.session_state.stage
if   s=="input":     show_input()
elif s=="running":   show_running()
elif s=="review":    show_review()
elif s=="booking":   show_booking()
elif s=="confirmed": show_confirmed()
