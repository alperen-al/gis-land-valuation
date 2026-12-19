"""Streamlit web GIS: land parcel valuation decision-support system (Yunusemre, Manisa)."""
import base64, json
import numpy as np, pandas as pd, streamlit as st, folium
import branca.colormap as bcm
from matplotlib import colormaps, colors as mcolors
from streamlit_folium import st_folium
import core, config

st.set_page_config(page_title=config.PROJECT_TITLE, page_icon="🗺️", layout="wide")

# ------------------------------------------------------------------ header (shown on every page)
def header():
    st.title("🗺️ " + config.PROJECT_TITLE)
    st.markdown(f"**Course:** {config.COURSE} &nbsp;|&nbsp; **Study area:** {config.STUDY_AREA}")
    st.markdown("**Group members:** " + " · ".join(config.MEMBERS))
    st.markdown(f"**Supervisor:** {config.SUPERVISOR}")
    st.warning(config.DISCLAIMER, icon="⚠️")

header()

# ------------------------------------------------------------------ cached backend objects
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
    _, idx = get_grid(ver, m2, imar, tapu, kimden); return core.overlay_png(idx, core.stack()[1], vmin, vmax)

model, meta, vinfo = get_model(VER); S = get_scored(VER); T = core.stack()[1]
lv = meta["levels"]
resid = np.log(S.unit_tl_m2 / S.pred_unit_tl_m2); Q10, Q90 = np.exp(np.quantile(resid, [0.1, 0.9]))

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Referans parsel / Reference parcel")
    st.caption("Harita ve tıklama tahminleri bu parsel tipi için hesaplanır.")
    REF_M2 = st.number_input("Alan / Area (m²)", 50, 500000, int(S.m2.median()), step=50)
    REF_IMAR = st.selectbox("İmar durumu", lv["imar_durumu"], index=lv["imar_durumu"].index("Tarla") if "Tarla" in lv["imar_durumu"] else 0)
    REF_TAPU = st.selectbox("Tapu durumu", lv["tapu_durumu"], index=0)
    REF_KIM = st.selectbox("Kimden", lv["kimden"], index=0)
    ONLINE = st.checkbox("Çevrimiçi altlık harita (isteğe bağlı)", True,
                         help="Kapalıysa sistem tamamen çevrimdışı çalışır / the app works without it.")
    st.divider()
    st.caption(f"Model v{vinfo['version']} · {vinfo['date']} · n={vinfo['n_train']}")
    st.caption(f"Mekânsal CV: R²(log)={vinfo['cv']['R2_log']:.2f}, RMSE={vinfo['cv']['RMSE_TLm2']:.0f} TL/m²")

REF = dict(m2=float(REF_M2), imar_durumu=REF_IMAR, tapu_durumu=REF_TAPU, kimden=REF_KIM)
GRID_KEY = (VER, float(REF_M2), REF_IMAR, REF_TAPU, REF_KIM)
w_, s_, e_, n_ = core.study_bounds_ll()
if "pt" not in st.session_state: st.session_state.pt = (float(S.latitude.median()), float(S.longitude.median()))
for k in ("picked", "last_click_seen"): st.session_state.setdefault(k, None)

# ------------------------------------------------------------------ helpers
CLASS_COL = {"Ucuz (underpriced)": "green", "Adil (fair)": "orange", "Pahalı (overpriced)": "red"}

def base_map(center=None, zoom=11):
    c = center or st.session_state.pt
    return folium.Map(location=list(c), zoom_start=zoom, tiles="OpenStreetMap" if ONLINE else None, control_scale=True)

def add_overlay(m, png, bounds, vmin, vmax, cmap="RdYlGn_r", caption="Fiyat indeksi", name="Fiyat indeksi"):
    uri = "data:image/png;base64," + base64.b64encode(png).decode()
    folium.raster_layers.ImageOverlay(image=uri, bounds=bounds, opacity=1, name=name, zindex=2).add_to(m)
    cs = [mcolors.to_hex(colormaps[cmap](i / 9)) for i in range(10)]
    bcm.LinearColormap(cs, vmin=vmin, vmax=vmax, caption=caption).add_to(m)

def add_listings(m, df, rank=False):
    for k, r in enumerate(df.itertuples(), 1):
        html = (f"<b>İlan #{r.id}</b><br>{r.imar_durumu} · {r.m2:,.0f} m²<br>İstenen: {r.fiyat_tl:,.0f} TL "
                f"({r.unit_tl_m2:,.0f} TL/m²)<br>Tahmin: {r.pred_unit_tl_m2:,.0f} TL/m²<br>{r.deger_sinifi}")
        folium.CircleMarker([r.latitude, r.longitude], radius=8 if rank else 5, color=CLASS_COL[r.deger_sinifi],
                            fill=True, fill_opacity=0.85, weight=1, popup=folium.Popup(html, max_width=260),
                            tooltip=(f"{k}. " if rank else "") + f"#{r.id} {r.unit_tl_m2:,.0f} TL/m²").add_to(m)

def clicked(out):
    lc = out.get("last_clicked") if out else None
    if lc and lc != st.session_state.last_click_seen:
        st.session_state.last_click_seen = lc
        st.session_state.pt = (lc["lat"], lc["lng"]); st.session_state.picked = None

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

def point_features():
    lat, lon = st.session_state.pt; f = core.sample_features(lon, lat)
    return f if bool(f["inside"][0]) else None

def predict_at(f, m2, imar, tapu, kimden):
    return core.predict_point(model, meta, f, m2, imar, tapu, kimden)

def range_text(p): return f"{p * Q10:,.0f} – {p * Q90:,.0f} TL/m²"

# ------------------------------------------------------------------ navigation
PAGES = ["🗺️ Harita ve tahmin", "⚖️ Adil fiyat kontrolü", "🔎 İlan arama", "🧭 Filtre ve görselleştirme",
         "🧪 Senaryo", "📊 Fiyat indeksi haritası", "⬆️ Veri yükle ve modeli güncelle", "⬇️ İndir", "ℹ️ Hakkında"]
page = st.radio("Sayfa / Page", PAGES, horizontal=True, label_visibility="collapsed")

# ================================================================== 1. map + click prediction
if page == PAGES[0]:
    left, right = st.columns([3, 2])
    with left:
        c1, c2 = st.columns(2)
        show_idx = c1.checkbox("Fiyat indeksi katmanı", True); show_l = c2.checkbox("İlan noktaları", True)
        m = base_map()
        if show_idx:
            png, b = get_overlay(*GRID_KEY, 40, 250); add_overlay(m, png, b, 40, 250)
        if show_l: add_listings(m, S)
        folium.Marker(list(st.session_state.pt), icon=folium.Icon(color="blue", icon="star"), tooltip="Seçili nokta").add_to(m)
        clicked(st_folium(m, height=620, use_container_width=True, returned_objects=["last_clicked"], key="map_main"))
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
            c3.metric(f"Toplam ({REF['m2']:,.0f} m²)", f"{p * REF['m2']:,.0f} TL")
            st.caption(f"Olası aralık (%80, model hatasından): {range_text(p)}")
            st.markdown("**İmar durumuna göre tahmin / by zoning** (aynı konum, referans m²)")
            z = pd.DataFrame({"İmar durumu": lv["imar_durumu"],
                              "TL/m²": [predict_at(f, REF["m2"], i, REF_TAPU, REF_KIM) for i in lv["imar_durumu"]]})
            z["TL/m²"] = z["TL/m²"].round(0); st.dataframe(z.sort_values("TL/m²", ascending=False), hide_index=True, width="stretch")
            with st.expander("Bu noktanın özellikleri / features at this location"):
                st.dataframe(pd.DataFrame({"özellik": core.FEATS, "değer": [round(float(f[n][0]), 3) for n in core.FEATS]}), hide_index=True)

# ================================================================== 2. fair price check
elif page == PAGES[1]:
    st.subheader("Adil fiyat kontrolü / Is the asking price fair?")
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
elif page == PAGES[2]:
    st.subheader("Bütçe, alan ve imara göre ilan arama / Search listings")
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
        st_folium(m, height=450, use_container_width=True, returned_objects=[], key="map_search")
        t = R[["id", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "pred_unit_tl_m2", "ratio", "deger_sinifi"]].copy()
        t["ratio"] = (t.ratio * 100).round(0); t.columns = ["ID", "İmar", "m²", "İstenen TL", "TL/m²", "Tahmin TL/m²", "İstenen/Tahmin %", "Sınıf"]
        st.dataframe(t.round(0), hide_index=True, width="stretch")
    else: st.info("Kriterlere uyan ilan yok.")

# ================================================================== 4. filter & visualise
elif page == PAGES[3]:
    st.subheader("İmar durumu ve değer sınıfına göre filtre / Filter")
    a, b = st.columns(2)
    imar = a.multiselect("İmar durumu", sorted(S.imar_durumu.unique()), default=sorted(S.imar_durumu.unique())[:3])
    cls = b.multiselect("Değer sınıfı", list(CLASS_COL), default=list(CLASS_COL))
    R = S[S.imar_durumu.isin(imar) & S.deger_sinifi.isin(cls)]
    x, y = st.columns([3, 2])
    with x:
        m = base_map(); png, bnd = get_overlay(*GRID_KEY, 40, 250)
        if st.checkbox("Fiyat indeksi katmanı", False): add_overlay(m, png, bnd, 40, 250)
        add_listings(m, R); st_folium(m, height=520, use_container_width=True, returned_objects=[], key="map_filter")
    with y:
        st.metric("Filtrelenen ilan", len(R))
        st.bar_chart(R.deger_sinifi.value_counts()); st.bar_chart(R.groupby("imar_durumu").unit_tl_m2.median())
        st.caption("İkinci grafik: imar durumuna göre ortanca TL/m².")

# ================================================================== 5. scenarios
elif page == PAGES[4]:
    st.subheader("Senaryo analizi / Scenarios")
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
                chg = 100 * (after / before - 1)
                png, bnd = core.overlay_png(chg, Tw, -rng, rng, "RdYlGn", 0.8)
                m = base_map((lat, lon), 13); add_overlay(m, png, bnd, -rng, rng, "RdYlGn", "Tahmini değer değişimi (%)", "Değişim")
                folium.Marker([lat, lon], icon=folium.Icon(color="blue", icon="plus"), tooltip=label).add_to(m)
                if not stype.startswith("🏗️"):
                    folium.Circle([lat, lon], radius=rad, color="blue", fill=False, weight=2, tooltip="Plan değişikliği alanı").add_to(m)
                st_folium(m, height=450, use_container_width=True, returned_objects=[], key="map_scn")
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
elif page == PAGES[5]:
    st.subheader("Fiyat indeksi haritası / Land price index (study-area median = 100)")
    pred_g, idx_g = get_grid(*GRID_KEY); png, bnd = get_overlay(*GRID_KEY, 40, 250)
    m = base_map(zoom=11); add_overlay(m, png, bnd, 40, 250, caption="Fiyat indeksi (medyan = 100)"); add_listings(m, S)
    st_folium(m, height=620, use_container_width=True, returned_objects=[], key="map_index")
    v = pred_g[np.isfinite(pred_g)]
    a, b, c, d = st.columns(4)
    a.metric("Hücre sayısı (30 m)", f"{v.size:,}"); b.metric("Medyan TL/m²", f"{np.median(v):,.0f}")
    c.metric("%10 – %90 TL/m²", f"{np.percentile(v, 10):,.0f} – {np.percentile(v, 90):,.0f}")
    d.metric("İndeks > 150 alan payı", f"{100 * (idx_g[np.isfinite(idx_g)] > 150).mean():.0f}%")
    st.caption(f"Referans parsel: {REF_IMAR}, {REF['m2']:,.0f} m², {REF_TAPU}, {REF_KIM}. Tahminler yalnızca ilan noktalarının "
               f"{config.MASK_RADIUS_M / 1000:.1f} km çevresinde üretilir; 250'nin üzeri tek renkte gösterilir.")

# ================================================================== 7. upload + retrain
elif page == PAGES[6]:
    st.subheader("Yeni veri yükle ve modeli güncelle / Upload data and retrain")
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
        add_listings(m, S); st_folium(m, height=480, use_container_width=True, returned_objects=[], key="map_retrain")
        st.caption("Harita, indeks, ilan sınıfları ve indirmeler yeni modelle güncellendi (diğer sekmeler de).")
        st.info("Not: Barındırma ortamının dosya sistemi geçici olabilir; kalıcı kayıt için 'İndir' sekmesinden güncel verileri indirin.")
    st.markdown("**Model sürümleri / Versions**")
    st.dataframe(pd.DataFrame([{**{k: v for k, v in x.items() if k != "cv"}, **{f"cv_{a}": round(b, 3) for a, b in x["cv"].items()}}
                               for x in core.versions()]), hide_index=True, width="stretch")

# ================================================================== 8. downloads
elif page == PAGES[7]:
    st.subheader("Sonuçları indir / Download results")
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
else:
    st.subheader("Yöntem ve veri / Method and data")
    st.markdown(f"""
- **Veri:** {len(S)} “Satılık Arsa” ilanı, Yunusemre (Manisa); ilan tarihleri 26.11.2026 – 19.12.2026, elle toplandı.
- **Özellikler (15 uzaktan algılama/GIS + ilan):** Sentinel-2 (NDVI, NDBI, MNDWI), VIIRS gece ışığı, SRTM (yükseklik, eğim), ESA WorldCover, JRC GHSL,
  OpenStreetMap mesafeleri (merkez, ana yol, durak, okul, hastane, park, su) ve ilan bilgileri (m², imar, tapu, kimden). Tüm katmanlar yerelde saklanır; çalışma anında dış API kullanılmaz.
- **Model:** LightGBM (log birim fiyat), RF ve XGBoost ile karşılaştırıldı; mekânsal blok çapraz doğrulama.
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
