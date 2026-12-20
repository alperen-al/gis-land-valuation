"""Streamlit web GIS: land parcel valuation decision-support system (Yunusemre, Manisa)."""
# =====================================================================================
# app.py — WEB ARAYÜZÜ (Streamlit). Çalıştırma: streamlit run app.py  -> tarayıcıda açılır.
# Streamlit'te her tıklama/buton bu dosyayı yukarıdan aşağı yeniden çalıştırır; pahalı hesaplar st.cache_* ile
# önbelleğe alınır. Hesapların hepsi core.py'de, görünüm ui.py'de, kod görüntüleyici code_viewer.py'de.
# Sayfalar: Ana sayfa, Harita, Adil fiyat, İlan arama, Filtre, Senaryo, Fiyat indeksi, Veri ve model, İndir, Hakkında, Kodlar.
# =====================================================================================
import base64, json
import numpy as np, pandas as pd, streamlit as st, folium
import branca.colormap as bcm
from matplotlib import colormaps, colors as mcolors
from streamlit_folium import st_folium
import core, config, ui, code_viewer

# Tarayıcı sekmesindeki başlık ve simge; geniş sayfa düzeni.
st.set_page_config(page_title="ParselPusula · " + config.PROJECT_TITLE, page_icon="🧭", layout="wide")

# ------------------------------------------------------------------ header (shown on every page)
# Her sayfada: stil (CSS), ilk açılışta pusula animasyonu, başlık (proje adı, üyeler, danışman, uyarı).
ui.inject_css()
ui.splash()
ui.header()

# ------------------------------------------------------------------ cached backend objects
# ÖNBELLEK: model ve 30 m tahmin ızgarası bir kez hesaplanıp saklanır. Model sürümü (VER) ya da referans parsel
# değişirse otomatik yeniden hesaplanır; böylece sayfalar arasında gezinmek hızlıdır.
VER = core.versions()[-1]["version"]

@st.cache_resource
def get_model(ver): return core.latest()
@st.cache_data
def get_scored(ver): return pd.read_csv(core.RESULTS / "listings_scored.csv")
@st.cache_data(show_spinner="Değer haritası hesaplanıyor / computing value map …")
def get_grid(ver, m2, imar, tapu, kimden):
    model, meta, _ = get_model(ver); S = get_scored(ver)
    mask = core.study_mask(S); ref = dict(m2=m2, imar_durumu=imar, tapu_durumu=tapu, kimden=kimden)
    pred = core.predict_grid(model, meta, ref, mask); return pred, core.to_index(pred)
@st.cache_data
def get_overlay(ver, m2, imar, tapu, kimden, vmin, vmax):
    _, idx = get_grid(ver, m2, imar, tapu, kimden); return core.overlay_png(idx, core.stack()[1], vmin, vmax, center=100)

# Model, puanlanmış ilan tablosu ve raster dönüşümü yüklenir.
# Q10 / Q90: modelin ilanlardaki hata dağılımından %80 olası aralık (tahmin aralığı metninde kullanılır).
model, meta, vinfo = get_model(VER); S = get_scored(VER); T = core.stack()[1]
lv = meta["levels"]
resid = np.log(S.unit_tl_m2 / S.pred_unit_tl_m2); Q10, Q90 = np.exp(np.quantile(resid, [0.1, 0.9]))

# ------------------------------------------------------------------ sidebar
# KENAR ÇUBUĞU: 'referans parsel' seçimi. Değer haritası bu parsel tipi (m², imar, tapu, kimden) için hesaplanır.
# 'Çevrimiçi altlık' kapatılırsa uygulama internetsiz çalışır (yalnızca kendi katmanlarımız gösterilir).
with st.sidebar:
    ui.sidebar_brand()
    st.header("Referans parsel / Reference parcel")
    st.caption("Harita ve tıklama tahminleri bu parsel tipi için hesaplanır.")
    REF_M2 = st.number_input("Alan / Area (m²)", 50, 500000, int(S.m2.median()), step=50)
    REF_IMAR = st.selectbox("İmar durumu", lv["imar_durumu"], index=lv["imar_durumu"].index("Tarla") if "Tarla" in lv["imar_durumu"] else 0)
    REF_TAPU = st.selectbox("Tapu durumu", lv["tapu_durumu"], index=lv["tapu_durumu"].index("Müstakil Tapulu") if "Müstakil Tapulu" in lv["tapu_durumu"] else 0)
    REF_KIM = st.selectbox("Kimden", lv["kimden"], index=lv["kimden"].index("Emlak Ofisinden") if "Emlak Ofisinden" in lv["kimden"] else 0)
    ONLINE = st.checkbox("Çevrimiçi altlık harita (isteğe bağlı)", True,
                         help="Kapalıysa sistem tamamen çevrimdışı çalışır / the app works without it.")
    st.divider()
    st.caption(f"Model v{vinfo['version']} · {vinfo['date']} · n={vinfo['n_train']}")
    st.caption(f"Mekânsal CV: R²(log)={vinfo['cv']['R2_log']:.2f}, RMSE={vinfo['cv']['RMSE_TLm2']:.0f} TL/m²")

# Seçilen referans parsel ve önbellek anahtarı; session_state oturum boyunca seçili noktayı hatırlar.
REF = dict(m2=float(REF_M2), imar_durumu=REF_IMAR, tapu_durumu=REF_TAPU, kimden=REF_KIM)
GRID_KEY = (VER, float(REF_M2), REF_IMAR, REF_TAPU, REF_KIM)
w_, s_, e_, n_ = core.study_bounds_ll()
if "pt" not in st.session_state: st.session_state.pt = (float(S.latitude.median()), float(S.longitude.median()))
for k in ("picked", "last_click_seen"): st.session_state.setdefault(k, None)

# ------------------------------------------------------------------ helpers
# YARDIMCI FONKSİYONLAR: harita kurma, katman ve lejant ekleme, ilan noktaları, nokta seçimi.
# Değer sınıflarının harita renkleri: ucuz = yeşil, adil = sarı, pahalı = kırmızı.
CLASS_COL = {"Ucuz (underpriced)": "#1F8A63", "Adil (fair)": "#E0A33B", "Pahalı (overpriced)": "#C8443A"}
CLASS_TR = {"Ucuz (underpriced)": "Ucuz", "Adil (fair)": "Adil", "Pahalı (overpriced)": "Pahalı"}

def tl_short(v):
    """Compact Turkish money text: 1,42 milyon TL / 822 bin TL."""
    if v >= 1e6: return f"{v / 1e6:,.2f} mn TL".replace(",", "X").replace(".", ",").replace("X", ".")
    if v >= 1e3: return f"{v / 1e3:,.0f} bin TL"
    return f"{v:,.0f} TL"

# Harita içindeki açılır pencere, lejant ve seçili nokta işaretinin stili (harita bir iframe içinde çalışır).
MAP_CSS = """<style>
.leaflet-container{font-family:'Outfit',system-ui,sans-serif;background:#EEEAE2}
.leaflet-popup-content-wrapper{border-radius:14px;box-shadow:0 14px 34px -12px rgba(20,34,30,.45)}
.leaflet-popup-content{margin:12px 14px;font-size:13px;line-height:1.45;color:#1B2421}
.pp-pop h4{margin:0 0 4px;font-size:15px;font-weight:700}
.pp-pop .tag{display:inline-block;padding:1px 8px;border-radius:6px;color:#fff;font-size:11px;font-weight:600;margin-left:6px;vertical-align:1px}
.pp-pop table{border-collapse:collapse;margin-top:6px} .pp-pop td{padding:1px 10px 1px 0} .pp-pop td:first-child{color:#5E6B66}
.leaflet-tooltip{border-radius:8px;border:0;box-shadow:0 6px 16px -8px rgba(20,34,30,.5);font-weight:500}
.leaflet-control-layers,.leaflet-bar{border:0!important;border-radius:12px!important;box-shadow:0 6px 18px -8px rgba(20,34,30,.45)!important;overflow:hidden}
.leaflet-control-layers-expanded{padding:8px 12px;font-size:12.5px}
.pp-legend{position:absolute;left:12px;bottom:52px;z-index:800;background:rgba(255,255,255,.9);backdrop-filter:blur(8px);
  border-radius:14px;padding:10px 12px;box-shadow:0 10px 26px -12px rgba(20,34,30,.5);font-size:12px;color:#1B2421;min-width:236px}
.pp-legend b{font-size:12.5px} .pp-legend .bar{height:10px;border-radius:6px;margin:6px 0 3px}
.pp-legend .ticks{display:flex;justify-content:space-between;color:#5E6B66;font-variant-numeric:tabular-nums}
.pp-legend .dots{display:flex;gap:10px;margin-top:8px;color:#5E6B66} .pp-legend .dots i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.15)}
.pp-pin{position:relative;width:22px;height:22px} .pp-pin span{position:absolute;inset:5px;border-radius:50%;background:#1B2421;border:3px solid #E0B872;box-shadow:0 2px 6px rgba(0,0,0,.4)}
.pp-pin:before{content:"";position:absolute;inset:-10px;border-radius:50%;background:rgba(224,184,114,.45);animation:ppPulse 1.8s ease-out infinite}
@keyframes ppPulse{0%{transform:scale(.3);opacity:1}100%{transform:scale(1.4);opacity:0}}
</style>"""

# Boş web haritası: 3 altlık (açık gri, uydu, OpenStreetMap) arasında seçim yapılabilir; çevrimdışıysa altlık yok.
def base_map(center=None, zoom=11):
    c = center or st.session_state.pt
    m = folium.Map(location=list(c), zoom_start=zoom, tiles=None, control_scale=True, prefer_canvas=True)
    if ONLINE:
        esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
        folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), attr="Esri, HERE, Garmin, © OpenStreetMap",
                         name="🗺️ Açık gri altlık", max_zoom=16).add_to(m)
        folium.TileLayer(esri.format("World_Imagery"), attr="Esri, Maxar, Earthstar Geographics", name="🛰️ Uydu görüntüsü", show=False).add_to(m)
        folium.TileLayer("OpenStreetMap", name="🛣️ OpenStreetMap", show=False).add_to(m)
        m._pp_labels = esri.format("Canvas/World_Light_Gray_Reference")
    m.get_root().header.add_child(folium.Element(MAP_CSS))
    return m

# Harita içi lejant: renk skalası çubuğu, değer etiketleri ve ilan sınıfı renkleri.
def _legend(m, title, colors, ticks, dots=True):
    grad = ", ".join(colors)
    tk = "".join(f"<span>{t}</span>" for t in ticks)
    dt = ("<div class='dots'>" + "".join(f"<span><i style='background:{c}'></i>{CLASS_TR[k]}</span>" for k, c in CLASS_COL.items())
          + "</div>") if dots else ""
    m.get_root().html.add_child(folium.Element(
        f"<div class='pp-legend'><b>{title}</b><div class='bar' style='background:linear-gradient(90deg,{grad})'></div>"
        f"<div class='ticks'>{tk}</div>{dt}</div>"))

# Tahmin rasterinden üretilen PNG'yi doğru koordinatlara (bounds) yerleştirir ve lejantını ekler.
def add_overlay(m, png, bounds, vmin, vmax, cmap="parsel", caption="Fiyat indeksi (medyan = 100)", name="Fiyat indeksi"):
    uri = "data:image/png;base64," + base64.b64encode(png).decode()
    folium.raster_layers.ImageOverlay(image=uri, bounds=bounds, opacity=1, name="🔥 " + name, zindex=2).add_to(m)
    if cmap == "parsel":
        _legend(m, caption, core.PARSEL_COLORS, [f"≤{vmin}", "70", "100", "160", f"≥{vmax}"])
    else:
        _legend(m, caption, core.CHANGE_COLORS, [f"−{vmax}%", f"−{vmax // 2}%", "0", f"+{vmax // 2}%", f"+{vmax}%"], dots=False)
    m._pp_legend = True

# İlanları değer sınıfı renginde nokta olarak çizer; tıklanınca istenen fiyat, model tahmini ve fark görünür.
def add_listings(m, df, rank=False):
    fg = folium.FeatureGroup(name="📍 İlanlar (değer sınıfı)")
    for k, r in enumerate(df.itertuples(), 1):
        col = CLASS_COL[r.deger_sinifi]
        html = (f"<div class='pp-pop'><h4>İlan #{r.id}<span class='tag' style='background:{col}'>{CLASS_TR[r.deger_sinifi]}</span></h4>"
                f"{r.imar_durumu} · {r.m2:,.0f} m²<table>"
                f"<tr><td>İstenen</td><td><b>{r.fiyat_tl:,.0f} TL</b></td></tr>"
                f"<tr><td>Birim</td><td>{r.unit_tl_m2:,.0f} TL/m²</td></tr>"
                f"<tr><td>Model</td><td>{r.pred_unit_tl_m2:,.0f} TL/m²</td></tr>"
                f"<tr><td>Fark</td><td>{100 * (r.unit_tl_m2 / r.pred_unit_tl_m2 - 1):+.0f}%</td></tr></table></div>")
        folium.CircleMarker([r.latitude, r.longitude], radius=8 if rank else 5.5, color="#ffffff", weight=1.6,
                            fill=True, fill_color=col, fill_opacity=0.95, popup=folium.Popup(html, max_width=280),
                            tooltip=(f"{k}. " if rank else "") + f"#{r.id} · {r.unit_tl_m2:,.0f} TL/m²").add_to(fg)
    fg.add_to(m)
    if not getattr(m, "_pp_legend", False):
        m.get_root().html.add_child(folium.Element(
            "<div class='pp-legend'><b>İlan değer sınıfı</b><div class='dots'>" +
            "".join(f"<span><i style='background:{c}'></i>{CLASS_TR[k]}</span>" for k, c in CLASS_COL.items()) + "</div></div>"))
        m._pp_legend = True

# Seçili noktayı yanıp sönen işaretle gösterir.
def add_pin(m, latlon, tip="Seçili nokta"):
    folium.Marker(list(latlon), tooltip=tip, icon=folium.DivIcon(html="<div class='pp-pin'><span></span></div>",
                                                                  icon_size=(22, 22), icon_anchor=(11, 11))).add_to(m)

# Haritaya katman seçici, tam ekran ve mini harita ekleyip sayfaya basar. returned=['last_clicked'] verilirse
# kullanıcının tıkladığı koordinat Python'a geri döner; 'haritaya tıkla, tahmini gör' özelliği bu sayede çalışır.
def show_map(m, height, key, returned=()):
    from folium import plugins
    if ONLINE:
        folium.TileLayer(m._pp_labels, attr="Esri", name="🏷️ Yer adları", overlay=True, control=True, max_zoom=16,
                         z_index=650).add_to(m)
        folium.LayerControl(collapsed=True, position="topright").add_to(m)
        plugins.Fullscreen(position="topleft", title="Tam ekran", title_cancel="Kapat").add_to(m)
        plugins.MiniMap(toggle_display=True, position="bottomright", width=130, height=110, zoom_level_offset=-5).add_to(m)
    return st_folium(m, height=height, use_container_width=True, returned_objects=list(returned), key=key)

# Haritada yeni bir tıklama varsa seçili noktayı günceller.
def clicked(out):
    lc = out.get("last_clicked") if out else None
    if lc and lc != st.session_state.last_click_seen:
        st.session_state.last_click_seen = lc
        st.session_state.pt = (lc["lat"], lc["lng"]); st.session_state.picked = None

# Nokta seçmenin 3 yolu: haritaya tıklamak, listeden ilan seçmek ya da koordinatı elle yazmak.
def point_picker():
    lat, lon = st.session_state.pt
    st.markdown(f"**Seçili nokta / Selected point:** {lat:.5f}, {lon:.5f}")
    def _pick():
        i = st.session_state.pick
        if i:
            r = S.loc[S.id == i].iloc[0]; st.session_state.pt = (float(r.latitude), float(r.longitude)); st.session_state.picked = int(i)
    st.selectbox("…ya da bir ilan seç / or select a listing", [0] + S.id.tolist(), key="pick", on_change=_pick,
                 format_func=lambda i: "—" if i == 0 else (lambda r: f"#{i} · {r.imar_durumu} · {r.m2:,.0f} m² · {r.fiyat_tl:,.0f} TL")(S.loc[S.id == i].iloc[0]))
    with st.expander("Koordinatı elle gir / enter coordinates"):
        a = st.number_input("Enlem / Latitude", value=float(lat), format="%.5f", key="in_lat")
        b = st.number_input("Boylam / Longitude", value=float(lon), format="%.5f", key="in_lon")
        if st.button("Uygula / Apply"):
            st.session_state.pt = (a, b); st.session_state.picked = None; st.rerun()

# Seçili noktanın 15 özelliğini rasterden okur; nokta raster dışındaysa None döner.
def point_features():
    lat, lon = st.session_state.pt; f = core.sample_features(lon, lat)
    return f if bool(f["inside"][0]) else None

# Seçili noktada verilen parsel bilgileri için TL/m² tahmini (core.predict_point).
def predict_at(f, m2, imar, tapu, kimden):
    return core.predict_point(model, meta, f, m2, imar, tapu, kimden)

# %80 olası aralık metni (model hatasının 10. ve 90. yüzdelikleri).
def range_text(p): return f"{p * Q10:,.0f} – {p * Q90:,.0f} TL/m²"

# ------------------------------------------------------------------ navigation
# SAYFA MENÜSÜ: yatay 'hap' butonlar (st.radio + CSS). Ana sayfadaki kartlar go() ile menüdeki sayfayı değiştirir.
# key='nav' sayesinde seçili sayfa session_state'te tutulur.
PAGES = ["🏠 Ana sayfa", "🗺️ Harita", "⚖️ Adil fiyat", "🔎 İlan arama", "🧭 Filtre", "🧪 Senaryo",
         "📊 Fiyat indeksi", "⬆️ Veri ve model", "⬇️ İndir", "ℹ️ Hakkında", "💻 Kodlar"]
st.session_state.setdefault("nav", PAGES[0])
def go(p): st.session_state.nav = p
with st.container(key="navbar"):
    page = st.radio("Sayfa / Page", PAGES, horizontal=True, label_visibility="collapsed", key="nav")

# ================================================================== 0. home
# ANA SAYFA: proje özeti (ilan sayısı, özellik sayısı, R², hücre sayısı), hızlı erişim kartları (butona basınca
# ilgili sayfaya gider), 'nasıl çalışır' adımları ve ilanların değer sınıfı haritası.
if page == PAGES[0]:
    pred_h, _ = get_grid(*GRID_KEY)
    ui.hero(len(S), len(core.FEATS), vinfo["cv"]["R2_log"], int(np.isfinite(pred_h).sum()))
    c1, c2 = st.columns([5, 4], gap="large")
    with c1:
        st.markdown('<div class="pp-section-title">Ne yapmak istersiniz?</div>', unsafe_allow_html=True)
        CARDS = [(1, "**🗺️ Haritada değer sorgula**  \nHaritaya tıklayın, o noktanın tahmini TL/m² değerini görün"),
                 (2, "**⚖️ Bu fiyat adil mi?**  \nİlanın fiyatını modelle karşılaştırın: ucuz, adil ya da pahalı"),
                 (3, "**🔎 Bütçeme uygun arsa**  \nBütçe, alan ve imara göre en iyi fırsatları sıralayın"),
                 (5, "**🧪 Senaryo dene**  \nMetro, park ya da imar değişikliğinin değere etkisi"),
                 (6, "**📊 Fiyat indeksi haritası**  \n30 m çözünürlükte, medyan = 100"),
                 (7, "**⬆️ Veri yükle, modeli güncelle**  \nYeni ilanlarla modeli yeniden eğitin")]
        with st.container(key="home_nav"):
            for row in range(0, len(CARDS), 2):
                cols = st.columns(2)
                for col, (i, label) in zip(cols, CARDS[row:row + 2]):
                    col.button(label, key=f"go_{i}", on_click=go, args=(PAGES[i],), width="stretch")
        st.markdown('<div class="pp-section-title">Nasıl çalışır?</div>', unsafe_allow_html=True)
        st.markdown(f"""<ol class="pp-steps">
<li><b>Veri:</b> {len(S)} “Satılık Arsa” ilanı 18–19 Aralık 2026'da üç grup üyesi tarafından (her biri yaklaşık üçte biri) elle toplandı; fiyat, m², imar, tapu ve konum kaydedildi.</li>
<li><b>Özellikler:</b> Sentinel-2 (NDVI, NDBI, MNDWI), VIIRS gece ışığı, SRTM yükseklik/eğim, yapılaşma ve 7 OSM mesafesi.</li>
<li><b>Model:</b> Random Forest, XGBoost ve LightGBM mekânsal blok çapraz doğrulamayla karşılaştırıldı; en iyisi XGBoost.</li>
<li><b>Karar desteği:</b> her konum için TL/m², fiyat indeksi, adil fiyat kontrolü ve senaryolar; tamamen kendi sunucumuzda çalışır.</li>
</ol>""", unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="pp-section-title">İlanlar ve değer sınıfları</div>', unsafe_allow_html=True)
        m = base_map((float(S.latitude.median()), float(S.longitude.median())), 10); add_listings(m, S)
        show_map(m, 430, "map_home")
        vc = S.deger_sinifi.value_counts()
        a, b, c = st.columns(3)
        a.metric("🟢 Ucuz", int(vc.get("Ucuz (underpriced)", 0))); b.metric("🟠 Adil", int(vc.get("Adil (fair)", 0)))
        c.metric("🔴 Pahalı", int(vc.get("Pahalı (overpriced)", 0)))
        st.caption("İstenen fiyat, modelin mekânsal çapraz doğrulama tahminiyle karşılaştırıldı (±%15 = adil).")

# ================================================================== 1. map + click prediction
# HARİTA VE TAHMİN: haritaya tıkla -> sağda o noktanın tahmini TL/m², fiyat indeksi, toplam değer, olası aralık,
# her imar türü için tahmin ve noktanın 15 özelliği. Bir ilan seçilirse ilanın kendi bilgileri ve model karşılaştırması.
elif page == PAGES[1]:
    ui.page_header("🗺️", "Harita ve tahmin", "Haritada bir noktaya tıklayın ya da bir ilan seçin: tahmini değer, fiyat indeksi ve ilan detayları sağda görünür.")
    left, right = st.columns([3, 2])
    with left:
        c1, c2 = st.columns(2)
        show_idx = c1.checkbox("Fiyat indeksi katmanı", True); show_l = c2.checkbox("İlan noktaları", True)
        m = base_map()
        if show_idx:
            png, b = get_overlay(*GRID_KEY, 40, 250); add_overlay(m, png, b, 40, 250)
        if show_l: add_listings(m, S)
        add_pin(m, st.session_state.pt)
        clicked(show_map(m, 640, "map_main", ["last_clicked"]))
        st.caption("Haritaya tıklayın: seçilen noktanın tahmini değeri sağda görünür. İndeks: çalışma alanı medyanı = 100 (referans parsel).")
    with right:
        point_picker(); f = point_features()
        if f is None:
            st.error("Seçili nokta çalışma alanı dışında / outside the study area.")
        else:
            pk = st.session_state.picked
            if pk:
                r = S.loc[S.id == pk].iloc[0]
                st.subheader(f"İlan #{pk}")
                st.write(f"**{r.imar_durumu}** · {r.m2:,.0f} m² · {r.tapu_durumu} · {r.kimden} · ilan tarihi {r.ilan_tarihi}")
                st.write(f"İstenen fiyat: **{r.fiyat_tl:,.0f} TL** ({r.unit_tl_m2:,.0f} TL/m²)")
                p = r.pred_unit_tl_m2; st.write(f"Model tahmini (mekânsal CV): **{p:,.0f} TL/m²** → {r.deger_sinifi}")
            else:
                p = predict_at(f, REF["m2"], REF_IMAR, REF_TAPU, REF_KIM)
                st.subheader("Tahmini değer / Predicted value")
            pred_g, idx_g = get_grid(*GRID_KEY); med = float(np.nanmedian(pred_g))
            c1, c2, c3 = st.columns(3)
            c1.metric("TL/m²", f"{p:,.0f}"); c2.metric("Fiyat indeksi", f"{100 * p / med:,.0f}")
            c3.metric(f"Toplam ({REF['m2']:,.0f} m²)", tl_short(p * REF['m2']))
            st.caption(f"Olası aralık (%80, model hatasından): {range_text(p)}")
            st.markdown("**İmar durumuna göre tahmin / by zoning** (aynı konum, referans m²)")
            z = pd.DataFrame({"İmar durumu": lv["imar_durumu"],
                              "TL/m²": [predict_at(f, REF["m2"], i, REF_TAPU, REF_KIM) for i in lv["imar_durumu"]]})
            z["TL/m²"] = z["TL/m²"].round(0); st.dataframe(z.sort_values("TL/m²", ascending=False), hide_index=True, width="stretch")
            with st.expander("Bu noktanın özellikleri / features at this location"):
                st.dataframe(pd.DataFrame({"özellik": core.FEATS, "değer": [round(float(f[n][0]), 3) for n in core.FEATS]}), hide_index=True)

# ================================================================== 2. fair price check
# ADİL FİYAT KONTROLÜ: konum + m² + imar + istenen fiyat girilir, 'Karşılaştır' butonuna basılır.
# İstenen birim fiyat / model tahmini oranı ±tolerans içindeyse Adil, altındaysa Ucuz, üstündeyse Pahalı.
elif page == PAGES[2]:
    ui.page_header("⚖️", "Adil fiyat kontrolü", "Konum, alan, imar ve istenen fiyatı girin; model tahminiyle karşılaştırıp ucuz / adil / pahalı olarak etiketleyelim.")
    c1, c2 = st.columns([2, 3])
    with c1: point_picker()
    with c2:
        pk = st.session_state.picked; r = S.loc[S.id == pk].iloc[0] if pk else None
        a, b = st.columns(2)
        m2 = a.number_input("Alan (m²)", 50, 500000, int(r.m2) if r is not None else REF["m2"].__int__(), step=50)
        price = b.number_input("İstenen fiyat (TL)", 10000, 2_000_000_000, int(r.fiyat_tl) if r is not None else 2_000_000, step=50_000)
        imar = a.selectbox("İmar durumu", lv["imar_durumu"], index=lv["imar_durumu"].index(r.imar_durumu if r is not None and r.imar_durumu in lv["imar_durumu"] else REF_IMAR))
        tapu = b.selectbox("Tapu durumu", lv["tapu_durumu"], index=lv["tapu_durumu"].index(r.tapu_durumu) if r is not None and r.tapu_durumu in lv["tapu_durumu"] else 0)
        kim = a.selectbox("Kimden", lv["kimden"], index=0)
        tol = b.slider("Adil aralık ± (%)", 5, 30, int(config.FAIR_TOLERANCE * 100)) / 100
        f = point_features()
        if f is None: st.error("Nokta çalışma alanı dışında.")
        elif st.button("Karşılaştır / Compare", type="primary"):
            # oran = istenen birim fiyat / tahmin; core.classify oranı sınıfa çevirir.
            p = predict_at(f, m2, imar, tapu, kim); ask = price / m2; ratio = ask / p
            cls = str(core.classify(np.array([ratio]), tol)[0])
            x, y, z = st.columns(3)
            x.metric("İstenen birim fiyat", f"{ask:,.0f} TL/m²"); y.metric("Tahmin", f"{p:,.0f} TL/m²", f"{(ratio - 1) * 100:+.0f}% fark")
            z.metric("Sonuç", cls)
            (st.success if "Adil" in cls else st.info if "Ucuz" in cls else st.error)(
                f"İstenen fiyat tahminin %{ratio * 100:.0f}'i. Tahmini toplam: {p * m2:,.0f} TL "
                f"(olası aralık {p * Q10 * m2:,.0f} – {p * Q90 * m2:,.0f} TL).")
            st.caption("Model belirsizliği yüksektir (aralığa bakın); karar vermeden önce yerinde inceleme ve uzman görüşü önerilir.")

# ================================================================== 3. search by budget
# İLAN ARAMA: bütçe, alan aralığı ve imara uyan ilanlar 'istenen / tahmin' oranına göre sıralanır;
# oranı en düşük 20 ilan (modele göre en avantajlı fiyatlılar) haritada numaralı ve tabloda gösterilir.
elif page == PAGES[3]:
    ui.page_header("🔎", "İlan arama", "Bütçenize, alan aralığınıza ve imar durumuna uyan ilanlar arasından en iyi değer sunanları bulun.")
    a, b, c = st.columns(3)
    budget = a.number_input("Maksimum bütçe (TL)", 100_000, 2_000_000_000, 3_000_000, step=100_000)
    lo, hi = b.slider("Alan (m²)", 0, int(S.m2.quantile(.98)), (0, 5000), step=50)
    imar = c.multiselect("İmar durumu", sorted(S.imar_durumu.unique()), default=[])
    R = S[(S.fiyat_tl <= budget) & S.m2.between(lo, hi)]
    if imar: R = R[R.imar_durumu.isin(imar)]
    R = R.sort_values("ratio").head(20)
    st.write(f"{len(R)} en iyi değer seçeneği (istenen/tahmin oranı en düşük olanlar).")
    if len(R):
        m = base_map((R.latitude.mean(), R.longitude.mean()), 11); add_listings(m, R, rank=True)
        show_map(m, 450, "map_search")
        t = R[["id", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "pred_unit_tl_m2", "ratio", "deger_sinifi"]].copy()
        t["ratio"] = (t.ratio * 100).round(0); t.columns = ["ID", "İmar", "m²", "İstenen TL", "TL/m²", "Tahmin TL/m²", "İstenen/Tahmin %", "Sınıf"]
        st.dataframe(t.round(0), hide_index=True, width="stretch")
    else: st.info("Kriterlere uyan ilan yok.")

# ================================================================== 4. filter & visualise
# FİLTRE: imar durumu ve değer sınıfına göre süzme; harita + sınıf dağılımı + imara göre medyan TL/m² grafikleri.
elif page == PAGES[4]:
    ui.page_header("🧭", "Filtre ve görselleştirme", "İlanları ve tahminleri imar durumuna ve değer sınıfına göre süzün, haritada ve grafiklerde inceleyin.")
    a, b = st.columns(2)
    imar = a.multiselect("İmar durumu", sorted(S.imar_durumu.unique()), default=sorted(S.imar_durumu.unique())[:3])
    cls = b.multiselect("Değer sınıfı", list(CLASS_COL), default=list(CLASS_COL))
    R = S[S.imar_durumu.isin(imar) & S.deger_sinifi.isin(cls)]
    x, y = st.columns([3, 2])
    with x:
        m = base_map(); png, bnd = get_overlay(*GRID_KEY, 40, 250)
        if st.checkbox("Fiyat indeksi katmanı", False): add_overlay(m, png, bnd, 40, 250)
        add_listings(m, R); show_map(m, 520, "map_filter")
    with y:
        st.metric("Filtrelenen ilan", len(R))
        st.bar_chart(R.deger_sinifi.value_counts()); st.bar_chart(R.groupby("imar_durumu").unit_tl_m2.median())
        st.caption("İkinci grafik: imar durumuna göre ortanca TL/m².")

# ================================================================== 5. scenarios
# SENARYO ANALİZİ (what-if), iki tür:
#  a) Yeni tesis: seçili noktaya metro/park/okul... eklenir; 3 km'lik pencerede her hücrenin o tesise mesafesi
#     min(eski mesafe, yeni tesise mesafe) olur; model önce/sonra tahmin eder, fark % olarak haritalanır.
#  b) İmar değişikliği: seçilen yarıçaptaki hücreler için imar 'mevcut' yerine 'yeni' alınarak tahmin tekrarlanır.
# Bu bir model simülasyonudur, nedensel etki iddiası değildir.
elif page == PAGES[5]:
    ui.page_header("🧪", "Senaryo analizi", "Yeni bir metro durağı, park, okul ya da imar değişikliği değeri nasıl etkiler? Noktayı seçin ve çalıştırın.")
    FAC = {"Toplu taşıma durağı / metro istasyonu": "dist_bus_stop", "Park": "dist_park", "Okul": "dist_school",
           "Hastane": "dist_hospital", "Ana yol": "dist_main_road"}
    c1, c2 = st.columns([2, 3])
    with c1:
        point_picker()
        stype = st.radio("Senaryo türü / Scenario type", ["🏗️ Yeni tesis ekle (metro, park …)", "📐 İmar / emsal değişikliği"])
        if stype.startswith("🏗️"):
            kind = st.selectbox("Yeni tesis / New facility", list(FAC))
            st.caption("Seçili noktaya yeni bir tesis eklenir; çevredeki her 30 m hücrenin bu tesise olan mesafesi güncellenir.")
        else:
            cur = st.selectbox("Mevcut imar (alandaki parseller)", lv["imar_durumu"],
                               index=lv["imar_durumu"].index("Tarla") if "Tarla" in lv["imar_durumu"] else 0)
            new = st.selectbox("Yeni imar (plan değişikliği)", lv["imar_durumu"],
                               index=lv["imar_durumu"].index("Konut") if "Konut" in lv["imar_durumu"] else 0)
            rad = st.slider("Plan değişikliği yarıçapı (m)", 250, 3000, 1000, step=250)
            st.caption("Seçili noktanın çevresindeki alan için imar değişikliği (ör. tarladan konut imarına geçiş, yani emsal "
                       "verilmesi) simüle edilir. Not: ilanların ~%94'ünde Emsal (KAKS) ve ~%98'inde Gabari boş olduğu için bunlar "
                       "modelde ayrı özellik değildir; yapılaşma hakkının etkisi imar durumu üzerinden temsil edilir.")
        run = st.button("Senaryoyu çalıştır / Run scenario", type="primary")
    with c2:
        lat, lon = st.session_state.pt
        if run:
            # Seçili noktanın çevresinde 100 hücre (≈ 3 km) yarıçaplı pencere alınır; hesap yalnızca burada yapılır (hızlı).
            a, Tm, _ = core.stack(); x0, y0 = core.TO_UTM.transform(lon, lat)
            col0 = int((x0 - Tm.c) / Tm.a); row0 = int((y0 - Tm.f) / Tm.e); R = 100
            r0, r1, c0, c1_ = max(row0 - R, 0), min(row0 + R, a.shape[1]), max(col0 - R, 0), min(col0 + R, a.shape[2])
            win = (slice(r0, r1), slice(c0, c1_)); mask = core.study_mask(S)[win]
            if r0 >= r1 or c0 >= c1_ or not mask.any(): st.error("Bu konum model kapsama alanı dışında / outside the model coverage.")
            else:
                from rasterio.transform import Affine
                Tw = Tm * Affine.translation(c0, r0); arr = a[(slice(None),) + win].copy()
                hh, ww = arr.shape[1:]; jj, ii = np.meshgrid(np.arange(ww), np.arange(hh))
                dist_pt = np.hypot(Tw.c + (jj + .5) * Tw.a - x0, Tw.f + (ii + .5) * Tw.e - y0)
                ci, cj = min(max(row0 - r0, 0), hh - 1), min(max(col0 - c0, 0), ww - 1)
                before = core.predict_grid(model, meta, REF, mask, arr=arr)
                if stype.startswith("🏗️"):
                    # Yeni tesis: ilgili mesafe bandında her hücre için eski mesafe ile yeni tesise mesafenin küçüğü alınır.
                    k = core.FEATS.index(FAC[kind]); arr2 = arr.copy(); arr2[k] = np.minimum(arr2[k], dist_pt)
                    after = core.predict_grid(model, meta, REF, mask, arr=arr2)
                    zone, label, rng = dist_pt <= 1000, f"Yeni tesis: {kind}", 20
                    d_old = float(arr[k, ci, cj])
                    st.markdown(f"**Seçili noktada:** en yakın {kind.lower()} mesafesi {d_old:,.0f} m → 0 m")
                else:
                    zone = dist_pt <= rad; ref_new = {**REF, "imar_durumu": new}
                    ref_cur = {**REF, "imar_durumu": cur}
                    before = core.predict_grid(model, meta, ref_cur, mask, arr=arr)
                    after_all = core.predict_grid(model, meta, ref_new, mask, arr=arr)
                    after = np.where(zone, after_all, before); label, rng = f"İmar değişikliği: {cur} → {new}", 100
                # Yüzde değişim haritası: (sonra / önce - 1) × 100.
                chg = 100 * (after / before - 1)
                # Haritada yalnızca değişen hücreler renklendirilir (|değişim| < %0,05 saydam); ölçütler yine tüm hücrelerden hesaplanır.
                disp = np.where(np.abs(chg) < 0.05, np.nan, chg)
                png, bnd = core.overlay_png(disp, Tw, -rng, rng, "parsel_change", 0.8, feather_px=6)
                m = base_map((lat, lon), 13); add_overlay(m, png, bnd, -rng, rng, "parsel_change", "Tahmini değer değişimi (%)", "Değişim")
                add_pin(m, (lat, lon), label)
                if not stype.startswith("🏗️"):
                    folium.Circle([lat, lon], radius=rad, color="#1B2421", fill=False, weight=2, dash_array="6 6", tooltip="Plan değişikliği alanı").add_to(m)
                show_map(m, 450, "map_scn")
                v = chg[zone & np.isfinite(chg)]; pb, pa = before[ci, cj], after[ci, cj]
                a1, a2, a3 = st.columns(3)
                if np.isfinite(pb):
                    a1.metric("Seçili nokta TL/m²", f"{pa:,.0f}", f"{100 * (pa / pb - 1):+.1f}% (önce {pb:,.0f})")
                a2.metric("Ort. değişim (etki alanı)", f"{v.mean():+.1f}%" if v.size else "–")
                a3.metric("Etkilenen hücre (>%1)", f"{int((np.abs(chg[np.isfinite(chg)]) > 1).sum()):,}")
                if v.size and np.nanmax(np.abs(chg)) < 0.5:
                    st.info("Bu konumda değer neredeyse değişmedi: büyük olasılıkla çok yakında zaten aynı türde bir tesis var "
                            "(mesafe kısalmıyor) ya da model bu mesafe aralığında duyarsız. Daha kırsal bir nokta deneyin.")
                st.caption(f"{label}. Referans parsel: {REF['imar_durumu'] if stype.startswith('🏗️') else '—'}, {REF['m2']:,.0f} m². "
                           "Senaryo, ilgili özelliğin değiştirilip modelin yeniden tahmin yapmasıyla hesaplanır; nedensel bir etki "
                           "iddiası değildir, sonuçları yön gösterici olarak yorumlayın.")
        else: st.info("Konumu seçin (Harita sayfasında tıklayın, bir ilan seçin ya da koordinat girin) ve senaryoyu çalıştırın.")

# ================================================================== 6. price index map
# FİYAT İNDEKSİ HARİTASI: 30 m ızgaradaki tüm tahminler indeks olarak (medyan = 100) + özet istatistikler.
elif page == PAGES[6]:
    ui.page_header("📊", "Fiyat indeksi haritası", "30 m ızgarada tahmini TL/m², indeks olarak (çalışma alanı medyanı = 100). Referans parseli soldaki panelden değiştirin.")
    pred_g, idx_g = get_grid(*GRID_KEY); png, bnd = get_overlay(*GRID_KEY, 40, 250)
    m = base_map(zoom=11); add_overlay(m, png, bnd, 40, 250, caption="Fiyat indeksi (medyan = 100)"); add_listings(m, S)
    show_map(m, 620, "map_index")
    v = pred_g[np.isfinite(pred_g)]
    a, b, c, d = st.columns(4)
    a.metric("Hücre sayısı (30 m)", f"{v.size:,}"); b.metric("Medyan TL/m²", f"{np.median(v):,.0f}")
    c.metric("%10 – %90 TL/m²", f"{np.percentile(v, 10):,.0f} – {np.percentile(v, 90):,.0f}")
    d.metric("İndeks > 150 alan payı", f"{100 * (idx_g[np.isfinite(idx_g)] > 150).mean():.0f}%")
    st.caption(f"Referans parsel: {REF_IMAR}, {REF['m2']:,.0f} m², {REF_TAPU}, {REF_KIM}. Tahminler yalnızca ilan noktalarının "
               f"{config.MASK_RADIUS_M / 1000:.1f} km çevresinde üretilir; 250'nin üzeri tek renkte gösterilir.")

# ================================================================== 7. upload + retrain
# VERİ YÜKLE VE MODELİ GÜNCELLE: şablon indir -> CSV/GeoJSON yükle -> core.validate_upload ile doğrula ->
# 'Modeli güncelle' butonu: core.retrain yeni model sürümü eğitir; önce/sonra doğruluk, medyan ve yeni harita gösterilir.
elif page == PAGES[7]:
    ui.page_header("⬆️", "Veri yükle ve modeli güncelle", "Şablona uygun CSV ya da GeoJSON yükleyin; veriler doğrulanır, model yeniden eğitilir ve önce/sonra doğruluk gösterilir.")
    t1, t2 = st.columns(2)
    t1.download_button("📄 İlan şablonu (CSV) / Listing template", core.TEMPLATE.to_csv(index=False).encode("utf-8-sig"),
                       "ilan_sablonu.csv", "text/csv")
    t2.download_button("📄 İlan + özellik şablonu (CSV) / Listing + feature template",
                       core.feature_template().to_csv(index=False).encode("utf-8-sig"), "ilan_ozellik_sablonu.csv", "text/csv")
    st.caption("Zorunlu sütunlar: " + ", ".join(core.REQUIRED) + ". İsteğe bağlı: ilan_tarihi ve 15 özellik sütunu ("
               + ", ".join(core.FEATS) + "); verilmeyen özellikler yerel katmanlardan hesaplanır. CSV (virgül veya noktalı virgül, "
               "Türkçe ondalık virgül desteklenir) ya da GeoJSON (nokta, herhangi bir CRS) yüklenebilir. Koordinatlar WGS84 enlem/boylam.")
    up = st.file_uploader("CSV / GeoJSON", type=["csv", "geojson", "json"])
    if up:
        try: raw = core.read_upload(up.name, up.getvalue()); ok, errs = core.validate_upload(raw)
        except Exception as ex: ok, errs = None, [f"Dosya okunamadı / could not read the file: {ex}"]
        if errs:
            st.error("Doğrulama hataları / Validation errors:"); [st.write("• " + e) for e in errs]
        else:
            st.success(f"{len(ok)} ilan doğrulandı / validated."); st.dataframe(ok.head(20), width="stretch")
            if st.button("🔁 Modeli güncelle / Retrain", type="primary"):
                with st.spinner("Özellikler hesaplanıyor, model yeniden eğitiliyor …"):
                    old_pred, old_idx = get_grid(*GRID_KEY)
                    # Yeni ilanlara özellikler eklenir, model yeniden eğitilir; ardından önbellek temizlenir ve sayfa yeni modelle yenilenir.
                    rows = core.build_rows(ok, int(core.load_listings().id.max()))
                    before, after, newv = core.retrain(rows)
                st.cache_data.clear(); st.cache_resource.clear()
                st.session_state.retrain = dict(before=before, after=after, newv=newv, old_med=float(np.nanmedian(old_pred)),
                                                old_n=int(vinfo["n_train"]), old_ver=int(vinfo["version"]), old_date=vinfo["date"])
                st.rerun()
    if st.session_state.get("retrain"):
        R = st.session_state.retrain; nv = R["newv"]
        st.success(f"Yeni model sürümü v{nv['version']} ({nv['date']}), eğitim verisi: {nv['n_train']} ilan "
                   f"(önceki: v{R['old_ver']}, {R['old_date']}, {R['old_n']} ilan).")
        st.markdown("**Model doğruluğu, önce ve sonra / Accuracy before and after** (mekânsal blok çapraz doğrulama)")
        t = pd.DataFrame({f"Önce / Before (v{R['old_ver']})": R["before"], f"Sonra / After (v{nv['version']})": R["after"]}).T
        st.dataframe(t.round(3), width="stretch")
        new_pred, new_idx = get_grid(*GRID_KEY); new_med = float(np.nanmedian(new_pred))
        a1, a2, a3 = st.columns(3)
        a1.metric("Medyan TL/m² (önce)", f"{R['old_med']:,.0f}")
        a2.metric("Medyan TL/m² (sonra)", f"{new_med:,.0f}", f"{100 * (new_med / R['old_med'] - 1):+.1f}%")
        a3.metric("Yeniden sınıflanan ilan", f"{len(S)}")
        st.markdown("**Güncellenmiş fiyat indeksi haritası / Updated price index map** (medyan = 100)")
        m = base_map(zoom=11); png, bnd = get_overlay(*GRID_KEY, 40, 250)
        add_overlay(m, png, bnd, 40, 250, caption="Fiyat indeksi (yeni model)")
        add_listings(m, S); show_map(m, 480, "map_retrain")
        st.caption("Harita, indeks, ilan sınıfları ve indirmeler yeni modelle güncellendi (diğer sekmeler de).")
        st.info("Not: Barındırma ortamının dosya sistemi geçici olabilir; kalıcı kayıt için 'İndir' sekmesinden güncel verileri indirin.")
    st.markdown("**Model sürümleri / Versions**")
    st.dataframe(pd.DataFrame([{**{k: v for k, v in x.items() if k != "cv"}, **{f"cv_{a}": round(b, 3) for a, b in x["cv"].items()}}
                               for x in core.versions()]), hide_index=True, width="stretch")

# ================================================================== 8. downloads
# İNDİR: değerleme tablosu (CSV), tahmin ve indeks rasterleri (GeoTIFF, 30 m), ilan katmanı (GeoJSON), model sürümleri (JSON).
elif page == PAGES[8]:
    ui.page_header("⬇️", "Sonuçları indir", "Değerleme tablosu, GIS katmanı ve 30 m değer haritaları; QGIS/ArcGIS ile açılabilir.")
    pred_g, idx_g = get_grid(*GRID_KEY)
    cols = ["id", "latitude", "longitude", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "pred_unit_tl_m2", "ratio", "deger_sinifi"]
    st.download_button("İlan değerleme tablosu (CSV)", S[cols].to_csv(index=False).encode("utf-8-sig"), "valuation_results.csv", "text/csv")
    st.download_button("Tahmini değer haritası, TL/m² (GeoTIFF, 30 m)", core.geotiff_bytes(pred_g, T, "predicted_tl_m2"),
                       "land_value_tl_m2.tif", "image/tiff")
    st.download_button("Fiyat indeksi haritası (GeoTIFF, 30 m)", core.geotiff_bytes(idx_g, T, "price_index"), "price_index.tif", "image/tiff")
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(r.longitude), float(r.latitude)]},
              "properties": {c: (v.item() if hasattr(v, "item") else v) for c, v in zip(cols, (getattr(r, c) for c in cols))}}
             for r in S.itertuples()]
    st.download_button("İlan değerleme katmanı (GeoJSON, QGIS/ArcGIS)",
                       json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False).encode("utf-8"),
                       "valuation_results.geojson", "application/geo+json")
    st.download_button("Model sürüm bilgisi (JSON)", json.dumps(core.versions(), indent=2, ensure_ascii=False).encode("utf-8"),
                       "model_versions.json", "application/json")
    st.caption(f"Referans parsel: {REF_IMAR}, {REF['m2']:,.0f} m², model v{vinfo['version']} ({vinfo['date']}). " + config.DISCLAIMER)

# ================================================================== 9. about
# HAKKINDA: veri, özellikler, doğruluk, model karşılaştırma ve ayar tabloları, Moran's I, SHAP, LISA ve Sentinel-2 görselleri.
elif page == PAGES[9]:
    ui.page_header("ℹ️", "Yöntem ve veri", "Veri, özellikler, model karşılaştırması, mekânsal otokorelasyon ve SHAP açıklamaları.")
    st.markdown(f"""
- **Veri:** {len(S)} “Satılık Arsa” ilanı, Yunusemre (Manisa); ilan tarihleri 26.11.2026 – 19.12.2026; ilanlar 18–19 Aralık 2026'da üç grup üyesi tarafından eşit bölünerek elle toplandı.
- **Özellikler (15 uzaktan algılama/GIS + ilan):** Sentinel-2 (NDVI, NDBI, MNDWI), VIIRS gece ışığı, SRTM (yükseklik, eğim), ESA WorldCover, JRC GHSL,
  OpenStreetMap mesafeleri (merkez, ana yol, durak, okul, hastane, park, su) ve ilan bilgileri (m², imar, tapu, kimden). Tüm katmanlar yerelde saklanır; çalışma anında dış API kullanılmaz.
- **Model:** XGBoost (log birim fiyat), Random Forest ve LightGBM ile karşılaştırıldı; iç içe mekânsal blok çapraz doğrulama.
- **Sınırlılıklar:** 305 ilan; ilan fiyatları pazarlık payı içerir; OSM kapsamı eksik olabilir; birim fiyat dağılımında uç değerler vardır; model belirsizliği yüksektir.
""")
    cv = vinfo["cv"]; st.table(pd.DataFrame({"Metrik": ["R² (TL/m²)", "RMSE (TL/m²)", "Medyan mutlak hata (TL/m²)", "R² (log)", "RMSE (log)"],
                                            "Değer": [f"{cv['R2_TLm2']:.3f}", f"{cv['RMSE_TLm2']:,.0f}", f"{cv['MedAE_TLm2']:,.0f}", f"{cv['R2_log']:.3f}", f"{cv['RMSE_log']:.3f}"]}))
    p = core.RESULTS / "model_comparison.csv"
    if p.exists():
        st.markdown("**Model karşılaştırması: iç içe mekânsal blok çapraz doğrulama (ilk sürüm, 305 ilan)**")
        st.dataframe(pd.read_csv(p), hide_index=True)
        st.caption("En iyi model log birim fiyattaki RMSE'ye göre seçildi. TL/m² cinsinden R² birkaç uç ilan nedeniyle düşüktür; "
                   "medyan mutlak hata (MedAE) tipik hatayı daha iyi gösterir.")
    p = core.RESULTS / "tuning_summary.csv"
    if p.exists():
        st.markdown("**Hiper-parametre ayarı (her model için 20 farklı ayar, 5 mekânsal blok)**")
        st.dataframe(pd.read_csv(p), hide_index=True)
    p = core.RESULTS / "moran_results.json"
    if p.exists():
        mo = json.loads(p.read_text(encoding="utf-8"))
        st.markdown(f"**Global Moran's I (log birim fiyat):** I = {mo['log_unit_tl_m2']['I']}, z = {mo['log_unit_tl_m2']['z_sim']}, "
                    f"p = {mo['log_unit_tl_m2']['p_sim']} ({mo['weights']}). LISA: "
                    + ", ".join(f"{k}: {v}" for k, v in mo["lisa_counts"].items()))
    c1, c2, c3 = st.columns(3)
    if (core.RESULTS / "shap_bar.png").exists(): c1.image(str(core.RESULTS / "shap_bar.png"), caption="SHAP önem sırası")
    if (core.RESULTS / "shap_beeswarm.png").exists(): c2.image(str(core.RESULTS / "shap_beeswarm.png"), caption="SHAP etki yönü (beeswarm)")
    if (core.RESULTS / "lisa_map.png").exists(): c3.image(str(core.RESULTS / "lisa_map.png"), caption="LISA kümeleri (p < 0.05)")
    if (core.RESULTS / "sentinel2_study_area.png").exists():
        st.image(str(core.RESULTS / "sentinel2_study_area.png"), caption="Çalışma alanı: Sentinel-2 RGB görüntüsü (GEE, görüntü tarihi şekil üzerinde)")
    st.caption(config.DISCLAIMER)

# ================================================================== 10. source code (read-only)
else:
    # KODLAR: tüm kaynak kod salt okunur gösterilir; soru listesi ve sayfa listesi ilgili dosyaya ve satıra götürür.
    code_viewer.render()

# Her sayfanın altındaki künye ve veri kaynakları.
ui.footer()
