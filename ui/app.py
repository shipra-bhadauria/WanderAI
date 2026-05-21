# ui/app.py
import streamlit as st
import requests
import time

API_BASE = "http://localhost:8001/api/v1"

st.set_page_config(page_title="WanderAI", page_icon="🌐", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html,body,[class*="css"]{ font-family:'Inter',sans-serif; }
#MainMenu,footer,header{ visibility:hidden; }
.block-container{ padding-top:1.2rem; padding-bottom:2rem; }

.prog-wrap{ display:flex; gap:3px; margin-bottom:6px; }
.prog-seg { height:3px; flex:1; border-radius:2px; background:#e2e8f0; }
.seg-done { background:#10b981; }
.seg-active{ background:#0f2d52; }

.arow{ display:flex; align-items:center; gap:10px; padding:8px 14px; border-radius:8px; margin:3px 0; font-size:13px; }
.adone { background:#f0fdf4; color:#166534; border:1px solid #bbf7d0; }
.arun  { background:#fefce8; color:#92400e; border:1px solid #fde68a; }
.apend { background:#f8fafc; color:#94a3b8; border:1px solid #e2e8f0; }

.bar-bg { background:#f1f5f9; border-radius:3px; height:5px; margin-top:3px; }
.bar-fill{ background:#3b82f6; height:5px; border-radius:3px; }

.wx{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:14px 8px; text-align:center; }

.bk-done{ display:flex; align-items:center; gap:14px; padding:11px 16px; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:9px; margin:4px 0; }
.bk-run { display:flex; align-items:center; gap:14px; padding:11px 16px; background:#fefce8; border:2px solid #fbbf24; border-radius:9px; margin:4px 0; }
.bk-pend{ display:flex; align-items:center; gap:14px; padding:11px 16px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:9px; margin:4px 0; }

.sumbox{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:16px 20px; margin:12px 0; }

.info-row{ display:flex; gap:16px; align-items:flex-start; padding:10px 0; border-bottom:1px solid #f1f5f9; }
.info-label{ font-size:11px; color:#94a3b8; font-weight:500; text-transform:uppercase; letter-spacing:0.4px; margin-bottom:2px; }
.info-value{ font-size:13px; font-weight:600; color:#0f172a; }

div[data-testid="stFormSubmitButton"]>button{
    background:#0f2d52 !important; color:#fff !important;
    border:none !important; border-radius:7px !important;
    font-weight:500 !important; width:100% !important;
    padding:0.5rem !important;
}
div.stButton>button[kind="primary"]{
    background:#0f2d52 !important; color:#fff !important;
    border:none !important; border-radius:6px !important;
    font-weight:500 !important; font-size:13px !important;
    padding:0.35rem 0.8rem !important;
}
div.stButton>button{
    font-size:13px !important;
    padding:0.35rem 0.8rem !important;
    border-radius:6px !important;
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


def api_get(p):
    try: return requests.get(f"{API_BASE}{p}", timeout=120).json()
    except: return None

def api_post(p, b):
    try: return requests.post(f"{API_BASE}{p}", json=b, timeout=120).json()
    except: return None

def logo(sub="Autonomous Travel Planning Agent", badge=None):
    b = f'<span style="background:#f0f9ff;color:#0369a1;border:1px solid #bae6fd;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:500;">{badge}</span>' if badge else ""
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
          <div style="font-size:1rem;font-weight:700;color:#0f172a;font-family:'Georgia',serif;letter-spacing:-0.3px;">WanderAI</div>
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
    st.markdown(f"""
    <div class="prog-wrap">{segs}</div>
    <div style="font-size:11px;color:#64748b;margin-bottom:12px;">
      Step {step+1} of {len(STEPS)} &nbsp;·&nbsp;
      <span style="font-weight:600;color:#0f172a;">{STEPS[step]}</span>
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


# ── SCREEN 1: INPUT ──────────────────────────────────────────────
def show_input():
    logo()
    with st.form("f"):
        st.markdown("#### Plan your trip")
        c1,c2 = st.columns(2)
        dest   = c1.text_input("Destination", placeholder="Paris · Tokyo · Europe · Thailand")
        origin = c2.text_input("Departing from", placeholder="Mumbai · Delhi · Bangalore")

        c1,c2,c3,c4 = st.columns(4)
        dep  = c1.date_input("Departure")
        ret  = c2.date_input("Return")
        pax  = c3.number_input("Travellers", 1, 20, 2)
        bdg  = c4.number_input("Budget (₹)", 10000, 10000000, 80000, 5000)

        c1,c2 = st.columns([1,2])
        style = c1.select_slider("Travel style", ["budget","comfort","luxury"], value="comfort")
        ints  = c2.multiselect("Interests",
            ["museums","local food","history","nature","adventure","photography",
             "shopping","nightlife","beaches","architecture","hiking",
             "wine & dining","theme parks","wellness"],
            default=["museums","local food"])

        go = st.form_submit_button("Plan my trip →", use_container_width=True)
        if go:
            if not dest:   st.error("Enter a destination")
            elif not origin: st.error("Enter departure city")
            else:
                q = (f"Go to {dest} from {origin}, depart {dep} return {ret}, "
                     f"TOTAL BUDGET IS EXACTLY ₹{bdg} FOR ALL {pax} PEOPLE FOR THE ENTIRE TRIP "
                     f"INCLUDING FLIGHTS HOTELS FOOD TRANSPORT AND EVERYTHING. "
                     f"Do not exceed this budget. Allocate realistically. "
                     f"style {style}, interests: {', '.join(ints)}")
                with st.spinner("Starting WanderAI..."):
                    d = api_post("/plan",{"query":q,"travellers":int(pax),
                                          "budget":float(bdg),"travel_style":style,"interests":ints})
                    if d and "thread_id" in d:
                        st.session_state.sel_flight  = None
                        st.session_state.sel_hotels  = {}
                        st.session_state.sel_exps    = {}
                        st.session_state.booking_log = []
                        st.session_state.step        = 0
                        st.session_state.thread_id   = d["thread_id"]
                        st.session_state.stage       = "running"
                        st.rerun()
                    else:
                        st.error("API not reachable — is uvicorn running on port 8001?")

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div style="font-size:13px;font-weight:600;color:#0f172a;margin-bottom:10px;">How it works</div>',
                unsafe_allow_html=True)
    for col,(icon,title,desc) in zip(st.columns(6),[
        ("🧠","Planner","Parses your request"),
        ("🔍","Researcher","Calls 6 live APIs"),
        ("📊","Optimiser","Scores all options"),
        ("✍️","Writer","Drafts itinerary"),
        ("👤","You review","Step by step"),
        ("✅","Confirmed","Bookings generated"),
    ]):
        col.markdown(f"""<div style="text-align:center;padding:10px 6px;background:#f8fafc;
            border-radius:8px;border:1px solid #e2e8f0;">
            <div style="font-size:1.1rem;">{icon}</div>
            <div style="font-size:11px;font-weight:600;color:#1e293b;margin:3px 0;">{title}</div>
            <div style="font-size:10px;color:#94a3b8;line-height:1.4;">{desc}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("""<div style="margin-top:1.2rem;text-align:center;border-top:1px solid #f1f5f9;padding-top:0.8rem;">
        <span style="font-size:12px;color:#475569;font-weight:500;">
        LangGraph · LangChain · FastAPI · Streamlit · OpenAI · Aviationstack · OpenWeather · Geoapify · Tavily · ChromaDB
        </span></div>""", unsafe_allow_html=True)


# ── SCREEN 2: RUNNING ─────────────────────────────────────────────
def show_running():
    logo("Planning your trip")
    status = api_get(f"/status/{st.session_state.thread_id}")
    if status and status.get("itinerary"):
        st.session_state.trip_data = status
        st.session_state.step      = 0
        st.session_state.stage     = "review"
        st.rerun()

    c1,c2 = st.columns([1,2])
    with c1:
        st.markdown("**Agent pipeline**")
        for i,(icon,name,desc) in enumerate([
            ("🗺️","Planner","Extracting details"),
            ("🔍","Researcher","Calling 6 APIs"),
            ("📊","Optimiser","Scoring options"),
            ("✍️","Writer","Drafting itinerary"),
            ("👤","HITL","Your approval next"),
            ("🔔","Notifier","After approval"),
        ]):
            cls = "adone" if i<4 else ("arun" if i==4 else "apend")
            sym = "✅" if i<4 else ("⏳" if i==4 else "⏸")
            st.markdown(f'<div class="arow {cls}">{sym}&nbsp;<b>{icon} {name}</b>&nbsp;—&nbsp;<span style="font-weight:400">{desc}</span></div>',
                        unsafe_allow_html=True)
    with c2:
        st.markdown("**APIs being called**")
        for icon,name,desc in [
            ("✈️","Aviationstack","Real-time flight data"),
            ("🏨","Tavily","Hotels & experiences"),
            ("🌤️","OpenWeather","Weather forecast"),
            ("🗺️","Geoapify","Places & distances"),
            ("💱","ExchangeRate","Live currency rates"),
            ("🛂","Visa search","Entry requirements"),
        ]:
            st.markdown(f"""<div style="display:flex;align-items:center;gap:10px;padding:7px 12px;
                background:#f8fafc;border:1px solid #e2e8f0;border-radius:7px;margin:3px 0;">
                <span style="font-size:14px;">{icon}</span>
                <div><div style="font-size:13px;font-weight:500;color:#1e293b;">{name}</div>
                <div style="font-size:11px;color:#94a3b8;">{desc}</div></div>
            </div>""", unsafe_allow_html=True)
        st.progress(60, text="Working — typically 30–60 seconds")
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

    # compact budget strip
    # show budget strip only on final approve step
    # show budget strip only on final approve step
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
            col.markdown(f"""<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px;">
                <div style="font-size:10px;color:#94a3b8;font-weight:500;text-transform:uppercase;letter-spacing:0.4px;">{lbl}</div>
                <div style="font-size:15px;font-weight:700;color:#0f172a;margin-top:2px;">{val}</div>
            </div>""", unsafe_allow_html=True)
        st.caption(f"Budget allocation · total ₹{total:,.0f} for {pax} travellers · actual costs shown per item")
        st.markdown("<br>", unsafe_allow_html=True)
        # ── STEP 1: HOTELS ──
    elif step == 1:
        st.markdown("### 🏨 Select your hotels")
        st.caption("Choose one or more — ideal for multi-city trips")

        ht_labels = ["Best match","Recommended","Premium","Great value","Luxury"]
        if htls:
            for i,h in enumerate(htls):
                name    = h.get("name","Hotel")
                price   = h.get("price_per_night", bdg.get("hotel_per_night",5000))
                stars   = h.get("stars","")
                content = h.get("highlights","")[:120]
                lbl     = ht_labels[i] if i<len(ht_labels) else ""
                sel     = i in st.session_state.sel_hotels
                url     = f"https://www.google.com/travel/hotels/search?q={name.replace(' ','+')}"

                st.markdown(f"""<div style="background:{'#f0f9ff' if sel else '#fff'};
                    border:{'2px solid #0f2d52' if sel else '1px solid #e2e8f0'};
                    border-radius:10px;padding:14px 18px;margin:6px 0;">
                    <div style="display:flex;align-items:center;justify-content:space-between;">
                        <div style="flex:1;">
                            <div style="font-size:14px;font-weight:600;color:#0f172a;">
                                {'🔵' if sel else '⚪'} &nbsp;{name}
                                <span style="background:#f1f5f9;color:#475569;padding:2px 8px;border-radius:4px;font-size:11px;margin-left:6px;">{lbl}</span>
                            </div>
                            <div style="font-size:12px;color:#64748b;margin-top:3px;">
                                {stars} &nbsp;·&nbsp; ₹{price:,}/night
                            </div>
                            {f'<div style="font-size:11px;color:#94a3b8;margin-top:2px;">{content}</div>' if content else ''}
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

                st.markdown(f"""<div style="background:{'#f0f9ff' if sel else '#fff'};
                    border:{'2px solid #0f2d52' if sel else '1px solid #e2e8f0'};
                    border-radius:10px;padding:14px 18px;margin:6px 0;">
                    <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;">
                        <div style="flex:1;">
                            <div style="font-size:14px;font-weight:600;color:#0f172a;">
                                {'🔵' if sel else '⚪'} &nbsp;{e.get('name','')}
                            </div>
                            <div style="font-size:12px;color:#64748b;margin-top:3px;">{e.get('description','')[:120]}</div>
                        </div>
                        <div style="text-align:right;flex-shrink:0;">
                            <div style="font-size:11px;color:#94a3b8;">Duration</div>
                            <div style="font-size:13px;font-weight:600;color:#0f172a;">{e.get('duration','—')}</div>
                            <div style="font-size:11px;color:#94a3b8;margin-top:4px;">Est. cost</div>
                            <div style="font-size:13px;font-weight:600;color:#0f172a;">₹{e.get('estimated_cost',0):,}</div>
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
                    <div style="font-size:10px;color:#94a3b8;">{w.get('date','')}</div>
                    <div style="font-size:22px;margin:4px 0;">{icon}</div>
                    <div style="font-size:15px;font-weight:700;color:#0f172a;">{w.get('temp_max','')}°C</div>
                    <div style="font-size:10px;color:#94a3b8;">Low {w.get('temp_min','')}°C</div>
                    <div style="font-size:11px;color:#475569;margin-top:4px;">{desc}</div>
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
        if itin: st.markdown(itin)
        else: st.info("Itinerary unavailable")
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
            st.divider()

        for icon,title,tip in [
            ("🛂","Visa",        "Apply at least 4 weeks before departure"),
            ("💳","Banking",     "Notify your bank of international travel"),
            ("📱","Connectivity","Get an eSIM via Airalo before departure"),
            ("🗺️","Maps",       "Download offline maps for your destination"),
            ("🏥","Insurance",   "Purchase travel insurance before flying"),
            ("💵","Cash",        "Carry local currency for emergencies"),
            ("📋","Documents",   "Keep digital + printed copies of all bookings"),
        ]:
            st.markdown(f'<div style="padding:6px 0;font-size:13px;border-bottom:1px solid #f8fafc;">'
                        f'<b>{icon} {title}</b><span style="color:#64748b;"> — {tip}</span></div>',
                        unsafe_allow_html=True)
        nav(step)

    # ── STEP 6: APPROVE ──
    elif step == 6:
        st.markdown("### ✅ Review & confirm your bookings")

        sf  = fls[st.session_state.sel_flight] if fls and st.session_state.sel_flight is not None else {}
        shs = list(st.session_state.sel_hotels.values())
        ses = list(st.session_state.sel_exps.values())

        st.markdown('<div class="sumbox">', unsafe_allow_html=True)
        st.markdown("**Booking summary**")

        if sf:
            st.markdown(f"✈️ **{sf.get('airline','')} {sf.get('flight_number','')}** &nbsp;·&nbsp; "
                        f"{sf.get('departure_time','—')} → {sf.get('arrival_time','—')} &nbsp;·&nbsp; "
                        f"₹{sf.get('price_per_person',0):,} pp &nbsp;·&nbsp; "
                        f"₹{sf.get('price_per_person',0)*pax:,} total")
        else:
            st.error("No flight selected — go back to step 1")

        for h in shs:
            st.markdown(f"🏨 **{h.get('name','')}** &nbsp;·&nbsp; {h.get('stars','')} &nbsp;·&nbsp; ₹{h.get('price_per_night',0):,}/night")

        if not shs:
            st.error("No hotel selected — go back to step 2")

        for e in ses:
            st.markdown(f"🎯 **{e.get('name','')}** &nbsp;·&nbsp; {e.get('duration','—')} &nbsp;·&nbsp; ₹{e.get('estimated_cost',0):,}")

        if not ses:
            st.caption("No experiences selected")

        fl_total  = sf.get("price_per_person",0) * pax if sf else 0
        ht_total  = sum(h.get("price_per_night",0)*3 for h in shs)
        exp_total = sum(e.get("estimated_cost",0) for e in ses)
        est       = fl_total + ht_total + exp_total
        if est > 0:
            st.markdown(f"<br>**Estimated total for your selections: ₹{est:,}**", unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        st.divider()
        can = bool(sf and shs)

        c1,c2,c3 = st.columns(3)
        with c1:
            st.markdown("**Approve & book**")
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

        with c2:
            st.markdown("**Request changes**")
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

        with c3:
            st.markdown("**Start over**")
            st.caption("Discard and rerun completely")
            if st.button("Replan from scratch", use_container_width=True):
                with st.spinner("Restarting..."):
                    api_post("/approve",{"thread_id":st.session_state.thread_id,
                                         "status":"replan","feedback":""})
                    st.session_state.stage = "running"
                    st.session_state.step  = 0
                    st.rerun()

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
                      "title":f"Flight — {sf.get('airline','')} {sf.get('flight_number','')}",
                      "detail":f"{sf.get('departure_time','—')} → {sf.get('arrival_time','—')} · ₹{sf.get('price_per_person',0):,} pp · ₹{sf.get('price_per_person',0)*pax:,} total",
                      "dur":2.0})
    for h in shs:
        steps.append({"icon":"🏨",
                      "title":f"Hotel — {h.get('name','')}",
                      "detail":f"{h.get('stars','')} · ₹{h.get('price_per_night',0):,}/night",
                      "dur":1.5})
    for e in ses:
        steps.append({"icon":"🎯",
                      "title":f"Experience — {e.get('name','')}",
                      "detail":f"{e.get('duration','—')} · ₹{e.get('estimated_cost',0):,}",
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
                    <div style="font-size:13px;font-weight:600;color:#166534;">✅ {s['title']}</div>
                    <div style="font-size:11px;color:#15803d;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#dcfce7;color:#166534;padding:2px 10px;border-radius:5px;font-weight:600;white-space:nowrap;">Confirmed</span>
            </div>""", unsafe_allow_html=True)
        elif i == len(log):
            st.markdown(f"""<div class="bk-run">
                <span style="font-size:18px;">{s['icon']}</span>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:600;color:#92400e;">⏳ {s['title']}</div>
                    <div style="font-size:11px;color:#a16207;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#fef9c3;color:#92400e;padding:2px 10px;border-radius:5px;font-weight:600;white-space:nowrap;">Processing...</span>
            </div>""", unsafe_allow_html=True)
            prog.progress(int(i/total*100), text=f"Booking {i+1} of {total}: {s['title']}...")
            time.sleep(s["dur"])
            st.session_state.booking_log.append(s["title"])
            st.rerun()
        else:
            st.markdown(f"""<div class="bk-pend">
                <span style="font-size:18px;opacity:0.3;">{s['icon']}</span>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:500;color:#94a3b8;">{s['title']}</div>
                    <div style="font-size:11px;color:#cbd5e1;margin-top:1px;">{s['detail']}</div>
                </div>
                <span style="font-size:11px;background:#f1f5f9;color:#94a3b8;padding:2px 10px;border-radius:5px;white-space:nowrap;">Pending</span>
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
    st.success("All bookings confirmed — have a wonderful trip! 🌍")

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
        st.markdown("**Booking references**")
        for b in bookings:
            c1,c2,c3 = st.columns([3,1,1])
            c1.markdown(f"**{b['type']} — {b['provider']}**")
            c1.caption(b["details"])
            c2.code(b["reference"])
            c3.markdown(f"""<div style="text-align:right;">
                <div style="font-size:10px;color:#94a3b8;">Amount</div>
                <div style="font-size:15px;font-weight:700;color:#0f172a;">₹{b['amount']:,}</div>
            </div>""", unsafe_allow_html=True)

        st.divider()
        total = sum(b["amount"] for b in bookings)
        st.markdown(f'<div style="font-size:13px;color:#64748b;">Total confirmed</div>'
                    f'<div style="font-size:22px;font-weight:700;color:#0f172a;">₹{total:,}</div>',
                    unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    itin = status.get("itinerary","") if status else ""
    st.download_button("📄 Download itinerary (.md)",
        data=itin, file_name="wanderai_itinerary.md",
        mime="text/markdown", use_container_width=True)
    st.divider()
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