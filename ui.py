"""Visual layer of the web GIS: brand, splash animation, header, page headers and styles (CSS only, no extra libraries)."""
# ui.py — GÖRSEL KATMAN (yalnızca görünüm; hesap yok)
# Açılış animasyonu, her sayfadaki başlık (proje adı, üyeler, danışman, uyarı), sayfa başlıkları, ana sayfa kahraman alanı
# ve tüm CSS stilleri (yazı tipi, renkler, buton animasyonları, menü) burada. Ek kütüphane kullanılmaz; sadece CSS + SVG.
import streamlit as st
import config

# Marka adı, slogan ve tek vurgu rengi (toprak yeşili).
BRAND = "ParselPusula"
TAGLINE = "Arsanın değerini haritada okuyun"
ACCENT = "#1F6F5C"

# Pusula logosu (SVG): halkalar çizilerek, ibre dönerek animasyonla gelir.
COMPASS_SVG = """
<svg class="pp-compass" viewBox="0 0 120 120" aria-hidden="true">
  <circle class="pp-ring" cx="60" cy="60" r="52"/>
  <circle class="pp-ring2" cx="60" cy="60" r="40"/>
  <g class="pp-ticks">
    <line x1="60" y1="4" x2="60" y2="16"/><line x1="60" y1="104" x2="60" y2="116"/>
    <line x1="4" y1="60" x2="16" y2="60"/><line x1="104" y1="60" x2="116" y2="60"/>
  </g>
  <g class="pp-needle">
    <polygon points="60,18 68,60 60,66 52,60" class="pp-north"/>
    <polygon points="60,102 68,60 60,54 52,60" class="pp-south"/>
    <circle cx="60" cy="60" r="5" class="pp-hub"/>
  </g>
</svg>"""

# Tüm sayfa stili. Bölümler: değişkenler (renkler), açılış animasyonu, başlık, sayfa menüsü (radyo butonları 'hap'
# görünümüne çevrilir), içerik giriş animasyonu, butonlar (üzerine gelince yükselir, basınca küçülür), kartlar, kenar çubuğu, ana sayfa.
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');
:root{
  --pp-bg:#F5F2EC; --pp-surface:#FFFFFF; --pp-ink:#1B2421; --pp-muted:#5E6B66; --pp-line:#E3DDD2;
  --pp-accent:%(accent)s; --pp-accent-2:#2C8A73; --pp-accent-soft:#E3EFEA; --pp-sand:#C9A66B;
  --pp-shadow:0 1px 2px rgba(31,62,52,.06), 0 8px 24px -12px rgba(31,62,52,.22);
  --pp-radius:18px; --pp-ease:cubic-bezier(.22,1,.36,1);
}
html, body, .stApp, .stMarkdown, p, li, label, h1, h2, h3, h4, button, input, textarea, select,
[data-baseweb="select"] div, [data-testid="stMetricValue"] div{
  font-family:'Outfit', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif;
}
[data-testid="stIconMaterial"], span[class*="material-symbols"], .material-symbols-rounded{
  font-family:'Material Symbols Rounded' !important; }
[data-testid="stMetricValue"]{ font-size:1.75rem; }
.stSlider p, [data-testid="stSlider"] p, [data-testid="stSliderThumbValue"]{ white-space:nowrap; text-wrap:nowrap; }
[data-testid="stAppViewContainer"]{
  background:
    radial-gradient(1200px 500px at 85% -10%, rgba(31,111,92,.10), transparent 60%),
    radial-gradient(900px 400px at -10% 10%, rgba(201,166,107,.12), transparent 60%),
    var(--pp-bg);
}
[data-testid="stAppViewContainer"]::before{ /* subtle grain */
  content:""; position:fixed; inset:0; pointer-events:none; z-index:0; opacity:.035;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
}
[data-testid="stHeader"]{ background:transparent; }
.block-container{ max-width:1680px; padding-top:1.2rem; padding-bottom:4rem; }
h1,h2,h3{ letter-spacing:-.02em; color:var(--pp-ink); text-wrap:balance; }
p, li{ text-wrap:pretty; }
[data-testid="stMetricValue"], .pp-num{ font-variant-numeric:tabular-nums; }

/* ---------- splash ---------- */
.pp-splash{ position:fixed; inset:0; z-index:1000; display:grid; place-items:center;
  background:radial-gradient(800px 500px at 50% 40%, #24443B 0%, #14221E 70%);
  animation:ppSplashOut .7s var(--pp-ease) 2.7s forwards; }
.pp-splash-inner{ text-align:center; color:#F2EEE6; }
.pp-splash .pp-compass{ width:132px; height:132px; }
.pp-splash .pp-ring, .pp-splash .pp-ring2{ fill:none; stroke:#CFE4DC; stroke-width:2.2; stroke-dasharray:330; stroke-dashoffset:330;
  animation:ppDraw 1.4s var(--pp-ease) .15s forwards; }
.pp-splash .pp-ring2{ stroke:#C9A66B; stroke-width:1.4; animation-delay:.35s; }
.pp-splash .pp-ticks line{ stroke:#CFE4DC; stroke-width:2.5; stroke-linecap:round; opacity:0; animation:ppFade .4s ease 1s forwards; }
.pp-splash .pp-needle{ transform-origin:60px 60px; animation:ppSpin 2.2s var(--pp-ease) .4s both; }
.pp-north{ fill:#E0B872; } .pp-south{ fill:#CFE4DC; } .pp-hub{ fill:#14221E; stroke:#E0B872; stroke-width:2; }
.pp-splash-brand{ font-size:clamp(2.4rem,5vw,3.6rem); font-weight:800; letter-spacing:-.035em; margin-top:.6rem;
  opacity:0; animation:ppRise .8s var(--pp-ease) .9s forwards; }
.pp-splash-brand span{ color:#E0B872; }
.pp-splash-tag{ font-size:1.05rem; color:#BFD3CB; opacity:0; animation:ppRise .8s var(--pp-ease) 1.15s forwards; }
.pp-splash-bar{ width:180px; height:3px; border-radius:3px; margin:1.4rem auto 0; background:rgba(255,255,255,.12); overflow:hidden; }
.pp-splash-bar i{ display:block; height:100%; width:100%; background:linear-gradient(90deg,#E0B872,#CFE4DC);
  transform:translateX(-100%); animation:ppLoad 2.3s var(--pp-ease) .3s forwards; }
.pp-splash-meta{ margin-top:1.1rem; font-size:.82rem; color:#8FA79F; opacity:0; animation:ppFade .6s ease 1.5s forwards; }
@keyframes ppDraw{ to{ stroke-dashoffset:0; } }
@keyframes ppSpin{ 0%{ transform:rotate(-200deg); } 70%{ transform:rotate(18deg); } 100%{ transform:rotate(0); } }
@keyframes ppRise{ from{ opacity:0; transform:translateY(14px); } to{ opacity:1; transform:none; } }
@keyframes ppFade{ to{ opacity:1; } }
@keyframes ppLoad{ to{ transform:translateX(0); } }
@keyframes ppSplashOut{ to{ opacity:0; visibility:hidden; transform:scale(1.02); } }

/* ---------- header ---------- */
.pp-header{ position:relative; display:grid; grid-template-columns:auto 1fr auto; gap:1.1rem; align-items:center;
  background:rgba(255,255,255,.72); backdrop-filter:blur(14px) saturate(140%); -webkit-backdrop-filter:blur(14px) saturate(140%);
  border:1px solid rgba(255,255,255,.9); box-shadow:var(--pp-shadow), inset 0 1px 0 rgba(255,255,255,.8);
  border-radius:22px; padding:.9rem 1.3rem; animation:ppRise .6s var(--pp-ease) both; }
.pp-header .pp-compass{ width:52px; height:52px; }
.pp-header .pp-ring{ fill:none; stroke:var(--pp-accent); stroke-width:3; } .pp-header .pp-ring2{ fill:none; stroke:var(--pp-sand); stroke-width:2; }
.pp-header .pp-ticks line{ stroke:var(--pp-accent); stroke-width:3; stroke-linecap:round; }
.pp-header .pp-needle{ transform-origin:60px 60px; transition:transform .9s var(--pp-ease); }
.pp-header:hover .pp-needle{ transform:rotate(38deg); }
.pp-header .pp-north{ fill:var(--pp-sand); } .pp-header .pp-south{ fill:var(--pp-accent); } .pp-header .pp-hub{ fill:#fff; stroke:var(--pp-accent); stroke-width:3; }
.pp-brand{ font-size:1.55rem; font-weight:800; letter-spacing:-.03em; color:var(--pp-ink); line-height:1.05; }
.pp-brand span{ color:var(--pp-accent); }
.pp-title{ font-size:.92rem; font-weight:500; color:var(--pp-muted); margin-top:.15rem; }
.pp-people{ font-size:.82rem; color:var(--pp-muted); text-align:right; line-height:1.45; }
.pp-people b{ color:var(--pp-ink); font-weight:600; }
.pp-disclaimer{ display:flex; gap:.6rem; align-items:flex-start; margin:.7rem 0 .2rem; padding:.55rem .9rem; border-radius:12px;
  background:#FBF4E6; border:1px solid #EEDFC0; color:#6B5526; font-size:.8rem; }
@media (max-width: 900px){ .pp-header{ grid-template-columns:auto 1fr; } .pp-people{ grid-column:1/-1; text-align:left; } }

/* ---------- navigation (styled st.radio) ---------- */
.st-key-navbar{ position:sticky; top:.4rem; z-index:20; }
.st-key-navbar [role="radiogroup"]{ gap:.35rem; flex-wrap:wrap; background:rgba(255,255,255,.75); backdrop-filter:blur(12px);
  -webkit-backdrop-filter:blur(12px); padding:.4rem; border-radius:16px; border:1px solid var(--pp-line); box-shadow:var(--pp-shadow); }
.st-key-navbar [role="radiogroup"] label{ margin:0 !important; padding:.48rem .85rem; border-radius:11px; cursor:pointer;
  transition:background .25s var(--pp-ease), color .25s, transform .2s var(--pp-ease); color:var(--pp-muted); }
.st-key-navbar [role="radiogroup"] label > div > div:first-child{ display:none; }  /* hide radio dot */
.st-key-navbar [role="radiogroup"] label p{ font-weight:600; font-size:.9rem; }
.st-key-navbar [role="radiogroup"] label:hover{ background:var(--pp-accent-soft); color:var(--pp-ink); transform:translateY(-1px); }
.st-key-navbar [role="radiogroup"] label:has(input:checked){ background:var(--pp-accent); color:#fff; box-shadow:0 6px 16px -8px rgba(31,111,92,.8); }
.st-key-navbar [role="radiogroup"] label:has(input:checked) p{ color:#fff; }

/* ---------- page header ---------- */
.pp-page{ display:flex; gap:1rem; align-items:center; margin:1.3rem 0 .9rem; animation:ppRise .55s var(--pp-ease) both; }
.pp-page-ic{ width:52px; height:52px; border-radius:15px; display:grid; place-items:center; font-size:1.55rem;
  background:var(--pp-accent-soft); box-shadow:inset 0 0 0 1px rgba(31,111,92,.12); }
.pp-page h2{ margin:0; padding:0; font-size:1.7rem; font-weight:700; }
.pp-page p{ margin:.1rem 0 0; color:var(--pp-muted); font-size:.95rem; max-width:70ch; }

/* ---------- content entrance ---------- */
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div{ animation:ppRise .5s var(--pp-ease) both; }
[data-testid="stHorizontalBlock"] > div:nth-child(2){ animation-delay:.06s; }
[data-testid="stHorizontalBlock"] > div:nth-child(3){ animation-delay:.12s; }
[data-testid="stHorizontalBlock"] > div:nth-child(4){ animation-delay:.18s; }

/* ---------- buttons ---------- */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button{
  border-radius:12px; font-weight:600; padding:.55rem 1.1rem; border:1px solid var(--pp-line); background:var(--pp-surface);
  color:var(--pp-ink); box-shadow:0 1px 2px rgba(31,62,52,.06);
  transition:transform .2s var(--pp-ease), box-shadow .25s var(--pp-ease), background .25s, border-color .25s; }
.stButton > button:hover, .stDownloadButton > button:hover{ transform:translateY(-2px); border-color:var(--pp-accent);
  box-shadow:0 10px 22px -12px rgba(31,111,92,.55); color:var(--pp-accent); }
.stButton > button:active, .stDownloadButton > button:active{ transform:translateY(0) scale(.98); }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"]{ background:linear-gradient(180deg,var(--pp-accent-2),var(--pp-accent));
  color:#fff; border-color:transparent; box-shadow:0 8px 20px -10px rgba(31,111,92,.9), inset 0 1px 0 rgba(255,255,255,.18); }
.stButton > button[kind="primary"]:hover{ color:#fff; filter:brightness(1.06); box-shadow:0 14px 28px -12px rgba(31,111,92,.95); }
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible{ outline:3px solid rgba(31,111,92,.35); outline-offset:2px; }
.stDownloadButton > button{ width:100%; justify-content:flex-start; }

/* ---------- metrics / cards ---------- */
[data-testid="stMetric"]{ background:var(--pp-surface); border-radius:16px; padding:.9rem 1rem; box-shadow:var(--pp-shadow);
  border:1px solid rgba(227,221,210,.7); transition:transform .25s var(--pp-ease), box-shadow .25s; }
[data-testid="stMetric"]:hover{ transform:translateY(-3px); box-shadow:0 2px 4px rgba(31,62,52,.06), 0 18px 32px -18px rgba(31,62,52,.4); }
[data-testid="stMetricLabel"] p{ color:var(--pp-muted); font-weight:500; font-size:.85rem; }
[data-testid="stMetricValue"]{ font-weight:700; letter-spacing:-.02em; color:var(--pp-ink); }
[data-testid="stExpander"], [data-testid="stDataFrame"], iframe[title="streamlit_folium.st_folium"]{ border-radius:16px; }
iframe[title="streamlit_folium.st_folium"]{ box-shadow:var(--pp-shadow); border:1px solid var(--pp-line) !important; }
[data-testid="stAlert"]{ border-radius:14px; }
[data-testid="stFileUploaderDropzone"]{ border-radius:16px; border:1.5px dashed #BFD3CB; background:rgba(227,239,234,.45); transition:background .25s; }
[data-testid="stFileUploaderDropzone"]:hover{ background:rgba(227,239,234,.85); }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"]{ background:linear-gradient(180deg,#14221E,#1B2E28); }
[data-testid="stSidebar"] *{ color:#E6EEEA; }
[data-testid="stSidebar"] [data-baseweb="select"] > div, [data-testid="stSidebar"] [data-baseweb="input"]{ background:#F5F2EC !important; border-radius:10px; }
[data-testid="stSidebar"] [data-baseweb="select"] *, [data-testid="stSidebar"] input, [data-testid="stSidebar"] [data-testid="stNumberInput"] button *{ color:var(--pp-ink) !important; }
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3{ color:#F2EEE6; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{ color:#9DB4AC; }
.pp-side-brand{ display:flex; gap:.6rem; align-items:center; font-weight:800; font-size:1.25rem; letter-spacing:-.02em; margin-bottom:.4rem; }
.pp-side-brand .pp-compass{ width:34px; height:34px; } .pp-side-brand .pp-ring{ fill:none; stroke:#CFE4DC; stroke-width:4; }
.pp-side-brand .pp-ring2{ fill:none; stroke:#E0B872; stroke-width:3; } .pp-side-brand .pp-ticks line{ stroke:#CFE4DC; stroke-width:4; }
.pp-side-brand .pp-north{ fill:#E0B872; } .pp-side-brand .pp-south{ fill:#CFE4DC; } .pp-side-brand .pp-hub{ fill:#14221E; stroke:#E0B872; stroke-width:3; }

/* ---------- home ---------- */
.pp-hero{ position:relative; overflow:hidden; border-radius:28px; padding:2.6rem 2.6rem 2.3rem; margin-top:1.1rem; color:#F2EEE6;
  background:radial-gradient(700px 380px at 92% 10%, rgba(224,184,114,.30), transparent 60%),
             radial-gradient(600px 400px at 0% 100%, rgba(44,138,115,.45), transparent 60%), #16261F;
  box-shadow:0 30px 60px -30px rgba(20,34,30,.7); animation:ppRise .7s var(--pp-ease) both; }
.pp-hero::after{ content:""; position:absolute; right:-60px; top:-60px; width:360px; height:360px; border-radius:50%;
  border:1px solid rgba(224,184,114,.25); box-shadow:0 0 0 40px rgba(224,184,114,.05), 0 0 0 90px rgba(224,184,114,.035); }
.pp-hero h1{ color:#F7F3EA; font-size:clamp(2.2rem,4.4vw,3.6rem); font-weight:800; line-height:1.02; letter-spacing:-.04em; margin:0 0 .7rem; max-width:16ch; }
.pp-hero h1 em{ font-style:normal; color:#E0B872; }
.pp-hero .pp-compass{ position:absolute; right:6%; top:50%; width:300px; height:300px; transform:translateY(-50%); opacity:.9; }
.pp-hero .pp-ring{ fill:none; stroke:rgba(207,228,220,.35); stroke-width:1.2; } .pp-hero .pp-ring2{ fill:none; stroke:rgba(224,184,114,.45); stroke-width:1; }
.pp-hero .pp-ticks line{ stroke:rgba(207,228,220,.5); stroke-width:1.5; }
.pp-hero .pp-needle{ transform-origin:60px 60px; animation:ppSway 7s ease-in-out infinite; } .pp-hero .pp-north{ fill:rgba(224,184,114,.85); }
.pp-hero .pp-south{ fill:rgba(207,228,220,.45); } .pp-hero .pp-hub{ fill:#16261F; stroke:#E0B872; stroke-width:1.5; }
@keyframes ppSway{ 0%,100%{ transform:rotate(-14deg); } 50%{ transform:rotate(22deg); } }
@media (max-width: 1100px){ .pp-hero .pp-compass{ display:none; } }
.pp-hero p{ color:#C5D6CF; font-size:1.08rem; max-width:58ch; margin:0; }
.pp-kicker{ display:inline-block; font-size:.78rem; font-weight:600; letter-spacing:.08em; color:#E0B872; margin-bottom:.9rem;
  padding:.25rem .6rem; border:1px solid rgba(224,184,114,.4); border-radius:6px; }
.pp-stats{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:.8rem; margin-top:1.8rem; max-width:760px; }
.pp-stat{ background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.10); border-radius:14px; padding:.8rem .9rem;
  animation:ppRise .6s var(--pp-ease) both; }
.pp-stat:nth-child(2){ animation-delay:.08s } .pp-stat:nth-child(3){ animation-delay:.16s } .pp-stat:nth-child(4){ animation-delay:.24s }
.pp-stat b{ display:block; font-size:1.55rem; font-weight:700; color:#fff; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
.pp-stat span{ font-size:.8rem; color:#A9C1B8; }
@media (max-width: 800px){ .pp-stats{ grid-template-columns:repeat(2,minmax(0,1fr)); } .pp-hero{ padding:1.8rem; } }
.pp-section-title{ font-size:1.15rem; font-weight:700; margin:1.6rem 0 .6rem; color:var(--pp-ink); }
.st-key-home_nav .stButton > button{ width:100%; min-height:86px; text-align:left; justify-content:flex-start; align-items:flex-start;
  padding:.85rem 1rem; border-radius:16px; background:var(--pp-surface); box-shadow:var(--pp-shadow); border:1px solid rgba(227,221,210,.8); }
.st-key-home_nav .stButton > button p{ font-size:.92rem; line-height:1.4; text-align:left; }
.st-key-home_nav .stButton > button > div{ width:100%; justify-content:flex-start !important; text-align:left !important; }
.st-key-home_nav .stButton > button *{ white-space:normal !important; text-align:left !important; overflow:visible !important; text-overflow:clip !important; }
.st-key-home_nav .stButton > button p strong{ font-size:1.02rem; color:var(--pp-ink); }
.st-key-home_nav .stButton > button:hover{ background:linear-gradient(180deg,#fff,var(--pp-accent-soft)); }
.pp-steps{ counter-reset:s; list-style:none; padding:0; margin:0; }
.pp-steps li{ counter-increment:s; position:relative; padding:.55rem 0 .55rem 2.6rem; color:var(--pp-muted); border-bottom:1px dashed var(--pp-line); }
.pp-steps li::before{ content:counter(s); position:absolute; left:0; top:.5rem; width:1.8rem; height:1.8rem; border-radius:9px; display:grid;
  place-items:center; font-weight:700; color:var(--pp-accent); background:var(--pp-accent-soft); }
.pp-steps li b{ color:var(--pp-ink); }
.pp-foot{ margin-top:2.4rem; padding-top:1rem; border-top:1px solid var(--pp-line); color:var(--pp-muted); font-size:.8rem;
  display:flex; justify-content:space-between; gap:1rem; flex-wrap:wrap; }

</style>
""".replace("%(accent)s", ACCENT)


# CSS'i sayfaya ekler.
def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# Açılış animasyonu; session_state sayesinde oturum başına yalnızca bir kez gösterilir.
def splash():
    """Opening animation, shown once per browser session."""
    if st.session_state.get("_splash_done"):
        return
    st.session_state["_splash_done"] = True
    st.markdown(f"""
<div class="pp-splash" role="presentation">
  <div class="pp-splash-inner">
    {COMPASS_SVG}
    <div class="pp-splash-brand">Parsel<span>Pusula</span></div>
    <div class="pp-splash-tag">{TAGLINE}</div>
    <div class="pp-splash-bar"><i></i></div>
    <div class="pp-splash-meta">{config.PROJECT_TITLE} · {config.STUDY_AREA}</div>
  </div>
</div>""", unsafe_allow_html=True)


# Her sayfadaki başlık: proje adı, grup üyeleri ve numaraları, danışman, ders ve yasal uyarı.
def header():
    """Project title, all group members and the supervisor: shown on every page (assignment requirement)."""
    people = " · ".join(m.split(" (")[0] for m in config.MEMBERS)
    nums = " · ".join(m.split("(")[1].rstrip(")") for m in config.MEMBERS if "(" in m)
    st.markdown(f"""
<header class="pp-header">
  {COMPASS_SVG}
  <div>
    <div class="pp-brand">Parsel<span>Pusula</span></div>
    <div class="pp-title">{config.PROJECT_TITLE}</div>
  </div>
  <div class="pp-people">
    <b>Grup / Group:</b> {people}<br><span class="pp-num">{nums}</span><br>
    <b>Danışman / Supervisor:</b> {config.SUPERVISOR}<br>{config.COURSE}
  </div>
</header>
<div class="pp-disclaimer"><span>⚠️</span><span>{config.DISCLAIMER}</span></div>
""", unsafe_allow_html=True)


# Kenar çubuğundaki küçük logo.
def sidebar_brand():
    st.markdown(f'<div class="pp-side-brand">{COMPASS_SVG}<span>ParselPusula</span></div>', unsafe_allow_html=True)


# Her sayfanın simgeli başlığı ve kısa açıklaması.
def page_header(icon, title, desc):
    st.markdown(f'<div class="pp-page"><div class="pp-page-ic">{icon}</div><div><h2>{title}</h2><p>{desc}</p></div></div>',
                unsafe_allow_html=True)


# Ana sayfadaki büyük tanıtım alanı ve 4 özet sayı.
def hero(n_listings, n_feats, r2_log, n_cells):
    st.markdown(f"""
<section class="pp-hero">
  {COMPASS_SVG}
  <div class="pp-kicker">YUNUSEMRE · MANİSA · 30 m ÇÖZÜNÜRLÜK</div>
  <h1>Arsanın değeri, <em>haritada</em>.</h1>
  <p>Elle toplanan {n_listings} arsa ilanı, uydu görüntüleri ve OpenStreetMap verisiyle eğitilen makine öğrenmesi modeli;
  her konum için tahmini TL/m², fiyat indeksi ve "bu fiyat adil mi?" sorusuna yanıt verir.</p>
  <div class="pp-stats">
    <div class="pp-stat"><b>{n_listings}</b><span>elle toplanan ilan</span></div>
    <div class="pp-stat"><b>{n_feats}</b><span>uydu + GIS özelliği</span></div>
    <div class="pp-stat"><b>{r2_log:.2f}</b><span>R² (log), mekânsal CV</span></div>
    <div class="pp-stat"><b>{n_cells / 1000:,.0f}k</b><span>30 m tahmin hücresi</span></div>
  </div>
</section>""", unsafe_allow_html=True)


# Sayfa altı: künye ve veri kaynakları.
def footer():
    st.markdown(f'<div class="pp-foot"><span>© 2026 {BRAND} · {config.COURSE}</span>'
                f'<span>Veri: elle toplanan ilanlar · Copernicus Sentinel-2 · NOAA VIIRS · NASA SRTM · ESA WorldCover · JRC GHSL · © OpenStreetMap</span></div>',
                unsafe_allow_html=True)
