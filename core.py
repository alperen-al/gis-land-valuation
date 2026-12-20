"""Standalone backend: features, model, grid prediction, upload validation, retraining.
No external API or data service is used at run time (no GEE, no Google Maps)."""
import io, json, re, shutil, datetime, hashlib
from functools import lru_cache
from pathlib import Path
import numpy as np, pandas as pd, rasterio, joblib
from rasterio.io import MemoryFile
from rasterio.warp import calculate_default_transform, reproject, Resampling
from scipy.ndimage import map_coordinates, distance_transform_edt
from scipy.spatial import cKDTree
from sklearn.cluster import KMeans
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score, mean_squared_error, median_absolute_error, mean_absolute_error
from lightgbm import LGBMRegressor
from pyproj import Transformer
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from matplotlib import colormaps, colors as mcolors
import config

# Brand colour ramps (low value = deep teal, median = warm cream, high value = terracotta / brick)
PARSEL_COLORS = ["#0F4F43", "#2C8A73", "#8CC4AE", "#F3EAD3", "#E2B56F", "#C8643B", "#7A2A1D"]
CHANGE_COLORS = ["#8E3220", "#D9875B", "#F4ECDA", "#6DB39A", "#145C4D"]
for _n, _c in (("parsel", PARSEL_COLORS), ("parsel_change", CHANGE_COLORS)):
    if _n not in colormaps: colormaps.register(mcolors.LinearSegmentedColormap.from_list(_n, _c))

ROOT = Path(__file__).parent
DATA, MODELS, RESULTS = ROOT / "data", ROOT / "models", ROOT / "results"
FEATS = ["ndvi", "ndbi", "mndwi", "ntl", "elev", "slope", "builtup", "built_change", "dist_center",
         "dist_main_road", "dist_bus_stop", "dist_school", "dist_hospital", "dist_park", "dist_water"]
NUM = ["m2"] + FEATS
CATS = ["imar_durumu", "tapu_durumu", "kimden"]
TO_LL = Transformer.from_crs(32635, 4326, always_xy=True)
TO_UTM = Transformer.from_crs(4326, 32635, always_xy=True)
_TR = str.maketrans("ğüşıöçĞÜŞİÖÇ", "gusiocGUSIOC")

def clean(s):
    return re.sub(r"[^0-9a-zA-Z_]+", "_", str(s).translate(_TR)).strip("_")

# ------------------------------------------------------------------ feature stack
@lru_cache(maxsize=1)
def stack():
    with rasterio.open(DATA / "features_stack.tif") as r:
        a = r.read(); names = [r.descriptions[i] for i in range(r.count)]
        assert names == FEATS, names
        return a, r.transform, r.crs

def study_bounds_ll():
    a, T, _ = stack(); H, W = a.shape[1:]
    x0, y0, x1, y1 = T.c, T.f + H * T.e, T.c + W * T.a, T.f
    (w, s), (e, n) = TO_LL.transform(x0, y0), TO_LL.transform(x1, y1)
    return w, s, e, n

def sample_features(lon, lat):
    """Features at any location, computed from the local rasters (bilinear). Returns dict or None."""
    a, T, _ = stack(); lon = np.atleast_1d(lon); lat = np.atleast_1d(lat)
    x, y = TO_UTM.transform(lon, lat)
    col = (np.asarray(x) - T.c) / T.a - 0.5; row = (np.asarray(y) - T.f) / T.e - 0.5
    inside = (col >= 0) & (col <= a.shape[2] - 1) & (row >= 0) & (row <= a.shape[1] - 1)
    out = {"x": np.asarray(x), "y": np.asarray(y), "inside": inside}
    for k, n in enumerate(FEATS):
        band = a[k]; med = np.nanmedian(band)
        v = map_coordinates(np.where(np.isfinite(band), band, med), [row, col], order=1, mode="nearest")
        out[n] = v
    return out

# ------------------------------------------------------------------ data / categories
def load_listings():
    return pd.read_csv(DATA / "listings.csv")

def group_levels(df, minn=10):
    lv = {}
    for c in CATS:
        vc = df[c].value_counts(); keep = list(vc[vc >= minn].index)
        lv[c] = sorted(set(keep) | {"Diger"})
    return lv

def apply_levels(df, levels):
    d = df.copy()
    for c in CATS:
        d[c] = d[c].where(d[c].isin(levels[c]), "Diger")
    return d

def design(df, cols):
    """Model design matrix with the exact column order of the trained model."""
    out = pd.DataFrame(index=df.index)
    for c in cols:
        if c in NUM:
            out[c] = df[c].astype(float)
        else:
            cat = next(k for k in CATS if c.startswith(k + "_"))
            out[c] = (df[cat].map(lambda v: clean(f"{cat}_{v}")) == c).astype(int)
    return out

def dummy_columns(df, levels):
    d = apply_levels(df, levels)
    cols = list(NUM)
    for c in CATS:
        cols += [clean(f"{c}_{v}") for v in sorted(d[c].unique())]
    return cols

# ------------------------------------------------------------------ model
def new_model(params):
    p = dict(params); p.setdefault("subsample_freq", 1)
    return LGBMRegressor(**p, random_state=42, n_jobs=1, verbose=-1)

def metrics(y_log, p_log):
    yt, yp = np.exp(y_log), np.exp(p_log)
    return {"R2_TLm2": float(r2_score(yt, yp)), "RMSE_TLm2": float(mean_squared_error(yt, yp) ** 0.5),
            "MedAE_TLm2": float(median_absolute_error(yt, yp)),
            "R2_log": float(r2_score(y_log, p_log)), "RMSE_log": float(mean_squared_error(y_log, p_log) ** 0.5)}

def block_cv(df, params, levels, cols, n_blocks=10, n_folds=5):
    """Spatial block cross-validation (KMeans blocks of coordinates + GroupKFold)."""
    d = apply_levels(df, levels).reset_index(drop=True); X = design(d, cols); y = np.log(d["unit_tl_m2"].values)
    g = KMeans(min(n_blocks, max(2, len(d) // 5)), random_state=42, n_init=10).fit_predict(d[["x", "y"]])
    oof = np.zeros(len(d))
    for tr, te in GroupKFold(min(n_folds, len(set(g)))).split(X, y, g):
        oof[te] = new_model(params).fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
    return np.exp(oof), metrics(y, oof)

def versions():
    f = MODELS / "versions.json"
    return json.loads(f.read_text()) if f.exists() else []

def latest():
    v = versions()[-1]
    obj = joblib.load(MODELS / v["file"])
    return obj["model"], obj["meta"], v

def predict_point(model, meta, feats, m2, imar, tapu, kimden):
    row = {n: float(feats[n][0]) for n in FEATS}; row.update(m2=float(m2), imar_durumu=imar, tapu_durumu=tapu, kimden=kimden)
    d = apply_levels(pd.DataFrame([row]), meta["levels"])
    return float(np.exp(model.predict(design(d, meta["features"]))[0]))

# ------------------------------------------------------------------ grid prediction
def study_mask(listings):
    a, T, _ = stack(); H, W = a.shape[1:]
    jj, ii = np.meshgrid(np.arange(W), np.arange(H))
    cells = np.c_[T.c + (jj.ravel() + 0.5) * T.a, T.f + (ii.ravel() + 0.5) * T.e]
    dmin = cKDTree(listings[["x", "y"]].values).query(cells)[0].reshape(H, W)
    return (dmin <= config.MASK_RADIUS_M) & np.isfinite(a).all(axis=0)

def predict_grid(model, meta, ref, mask, arr=None, window=None):
    """Predict TL/m2 for a reference parcel on every masked cell. `arr` can override the feature stack."""
    a = stack()[0] if arr is None else arr
    sl = (slice(None), slice(None)) if window is None else window
    m = mask[sl]; out = np.full(m.shape, np.nan, dtype="float32")
    if not m.any(): return out
    X = {}
    for c in meta["features"]:
        if c == "m2": X[c] = np.full(m.sum(), float(ref["m2"]))
        elif c in FEATS: X[c] = a[(FEATS.index(c),) + sl][m]
        else:
            cat = next(k for k in CATS if c.startswith(k + "_"))
            v = ref[cat] if ref[cat] in meta["levels"][cat] else "Diger"
            X[c] = np.full(m.sum(), int(c == clean(f"{cat}_{v}")))
    out[m] = np.exp(model.predict(pd.DataFrame(X)[meta["features"]])).astype("float32")
    return out

def to_index(pred):
    return 100.0 * pred / np.nanmedian(pred)

# ------------------------------------------------------------------ rendering / export
def overlay_png(arr, transform, vmin, vmax, cmap="parsel", alpha=0.78, center=None, feather_px=10):
    """Colourised array (EPSG:32635) -> (PNG bytes, [[south, west], [north, east]]) in lat/lon for Leaflet.
    `center` maps that value to the middle of the ramp (e.g. index 100); edges of the valid area fade out softly."""
    H, W = arr.shape
    T, w, h = calculate_default_transform(rasterio.crs.CRS.from_epsg(32635), "EPSG:4326", W, H,
                                          *rasterio.transform.array_bounds(H, W, transform))
    dst = np.full((h, w), np.nan, dtype="float32")
    reproject(arr.astype("float32"), dst, src_transform=transform, src_crs="EPSG:32635",
              dst_transform=T, dst_crs="EPSG:4326", resampling=Resampling.nearest, dst_nodata=np.nan)
    if center is None:
        norm = (dst - vmin) / (vmax - vmin)
    else:
        norm = np.where(dst < center, 0.5 * (dst - vmin) / (center - vmin), 0.5 + 0.5 * (dst - center) / (vmax - center))
    norm = np.clip(np.nan_to_num(norm, nan=0.0), 0, 1)
    rgba = (colormaps[cmap](norm) * 255).astype("uint8")
    valid = np.isfinite(dst)
    fade = np.clip(distance_transform_edt(valid) / max(feather_px, 1), 0, 1) if feather_px else valid.astype(float)
    rgba[..., 3] = (alpha * 255 * fade * valid).astype("uint8")
    buf = io.BytesIO(); Image.fromarray(rgba).save(buf, format="PNG", optimize=True)
    west, south, east, north = rasterio.transform.array_bounds(h, w, T)
    return buf.getvalue(), [[south, west], [north, east]]

def geotiff_bytes(arr, transform, name):
    prof = dict(driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1, dtype="float32",
                crs="EPSG:32635", transform=transform, nodata=np.nan, compress="deflate")
    with MemoryFile() as mf:
        with mf.open(**prof) as dst:
            dst.write(arr.astype("float32"), 1); dst.set_band_description(1, name)
        return mf.read()

# ------------------------------------------------------------------ scoring
def classify(ratio, tol=config.FAIR_TOLERANCE):
    """ratio = asking price / predicted price."""
    return np.where(ratio < 1 - tol, "Ucuz (underpriced)", np.where(ratio > 1 + tol, "Pahalı (overpriced)", "Adil (fair)"))

def score_listings(df, params, levels, cols):
    pred, m = block_cv(df, params, levels, cols)
    out = df.copy().reset_index(drop=True)
    out["pred_unit_tl_m2"] = pred; out["ratio"] = out["unit_tl_m2"] / pred
    out["deger_sinifi"] = classify(out["ratio"].values)
    return out, m

# ------------------------------------------------------------------ upload / retrain
REQUIRED = ["latitude", "longitude", "m2", "fiyat_tl", "imar_durumu", "tapu_durumu", "kimden"]
TEMPLATE = pd.DataFrame([{"latitude": 38.6500, "longitude": 27.3200, "m2": 1000, "fiyat_tl": 2500000,
                          "imar_durumu": "Tarla", "tapu_durumu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden",
                          "ilan_tarihi": "2026-12-19"}])
# Plausible ranges for uploaded feature columns (checked only when the column is provided)
FEAT_RANGE = {"ndvi": (-1, 1), "ndbi": (-1, 1), "mndwi": (-1, 1), "ntl": (0, 500), "elev": (-50, 3000), "slope": (0, 90),
              "builtup": (0, 1), "built_change": (-10000, 10000), **{f: (0, 100000) for f in FEATS if f.startswith("dist_")}}

def feature_template():
    """Template with the listing columns AND the 15 feature columns (feature data upload)."""
    t = TEMPLATE.copy(); f = sample_features(t.longitude.values, t.latitude.values)
    for n in FEATS: t[n] = round(float(f[n][0]), 4)
    return t

def to_number(s):
    """Parse numbers written as 2500000, 2.500.000, 2,500,000, 38.65 or Turkish 38,65 / 4.900,00."""
    def one(v):
        if pd.isna(v): return np.nan
        if isinstance(v, (int, float, np.number)): return float(v)
        t = str(v).strip().replace(" ", "").replace("TL", "").replace("₺", "")
        if "," in t and "." in t:   # thousands + decimal separators: the last one is the decimal separator
            t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
        elif "," in t:
            t = t.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", t) else t.replace(",", ".")
        elif re.fullmatch(r"-?\d{1,3}(\.\d{3}){2,}", t):   # 2.500.000
            t = t.replace(".", "")
        try: return float(t)
        except ValueError: return np.nan
    return s.map(one)

def read_upload(name, raw):
    if name.lower().endswith((".geojson", ".json")):
        import geopandas as gpd
        g = gpd.read_file(io.BytesIO(raw)).to_crs(4326)
        df = pd.DataFrame(g.drop(columns="geometry"))
        df["longitude"], df["latitude"] = g.geometry.x, g.geometry.y
        return df
    for enc in ("utf-8-sig", "cp1254"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=enc, sep=None, engine="python", dtype=str)
        except Exception:
            continue
    raise ValueError("Dosya CSV ya da GeoJSON olarak okunamadı / The file could not be read as CSV or GeoJSON.")

def validate_upload(df):
    """Returns (clean_df | None, list of error messages)."""
    err = []; df = df.copy(); df.columns = [str(c).strip().lower() for c in df.columns]
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss:
        return None, [f"Eksik sütun(lar) / Missing column(s): {', '.join(miss)}. Şablonu indirip kullanın."]
    if df.empty: return None, ["Dosyada satır yok / The file has no rows."]
    df = df.reset_index(drop=True)
    for c in ["latitude", "longitude", "m2", "fiyat_tl"]:
        num = to_number(df[c]); bad = num.isna()
        err += [f"Satır {i + 2}: '{c}' sayısal değil / not numeric ('{df.at[i, c]}')" for i in df.index[bad][:10]]
        df[c] = num
    for c in [f for f in FEATS if f in df.columns]:          # optional feature data columns
        num = to_number(df[c]); lo, hi = FEAT_RANGE[c]
        given = df[c].notna() & (df[c].astype(str).str.strip() != "")
        err += [f"Satır {i + 2}: özellik '{c}' sayısal değil / not numeric ('{df.at[i, c]}')" for i in df.index[given & num.isna()][:10]]
        err += [f"Satır {i + 2}: özellik '{c}' = {num[i]} geçerli aralık dışında / outside {lo}…{hi}"
                for i in df.index[num.notna() & ~num.between(lo, hi)][:10]]
        df[c] = num
    if err: return None, err
    w, s, e, n = study_bounds_ll()
    for i in df.index[~df.longitude.between(w, e) | ~df.latitude.between(s, n)][:10]:
        err.append(f"Satır {i + 2}: koordinat çalışma alanı dışında / outside the study area "
                   f"(boylam {w:.2f}–{e:.2f}, enlem {s:.2f}–{n:.2f}).")
    for c in ["m2", "fiyat_tl"]:
        err += [f"Satır {i + 2}: '{c}' sıfırdan büyük olmalı / must be > 0" for i in df.index[df[c] <= 0][:10]]
    for c in ["imar_durumu", "tapu_durumu", "kimden"]:
        err += [f"Satır {i + 2}: '{c}' boş / empty" for i in df.index[df[c].isna() | (df[c].astype(str).str.strip() == "")][:10]]
    if err: return None, err
    df["unit_tl_m2"] = df.fiyat_tl / df.m2
    odd = df.index[(df.unit_tl_m2 < 50) | (df.unit_tl_m2 > 500000)]
    err += [f"Satır {i + 2}: birim fiyat {df.at[i, 'unit_tl_m2']:.0f} TL/m² olağandışı / implausible" for i in odd[:10]]
    return (None, err) if err else (df, [])

def build_rows(new, old_cols):
    """Attach features (computed locally, or taken from the upload if the columns are provided)."""
    f = sample_features(new.longitude.values, new.latitude.values)
    rows = new.copy(); rows["x"], rows["y"] = f["x"], f["y"]
    for n in FEATS:
        calc = pd.Series(f[n], index=rows.index)
        rows[n] = pd.to_numeric(rows[n], errors="coerce").fillna(calc) if n in rows.columns else calc
    if "ilan_tarihi" not in rows.columns: rows["ilan_tarihi"] = datetime.date.today().isoformat()
    rows["id"] = np.arange(old_cols + 1, old_cols + 1 + len(rows))
    return rows

def retrain(new_rows):
    """Append validated listings, retrain, compare spatial-CV accuracy before/after, save a new model version."""
    model, meta, ver = latest(); old = load_listings()
    keep = [c for c in old.columns if c in new_rows.columns]
    allr = pd.concat([old, new_rows[keep]], ignore_index=True)
    levels = group_levels(allr); cols = dummy_columns(allr, levels)
    scored, after = score_listings(allr, meta["params"], levels, cols)
    before = ver["cv"]
    d = apply_levels(allr, levels); X = design(d, cols)
    mdl = new_model(meta["params"]).fit(X, np.log(d["unit_tl_m2"]))
    n = ver["version"] + 1; fn = f"model_v{n}.joblib"
    newmeta = {**meta, "features": cols, "levels": levels, "n_train": int(len(allr)), "version": n,
               "trained": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
    joblib.dump({"model": mdl, "meta": newmeta}, MODELS / fn)
    shutil.copy(DATA / "listings.csv", DATA / f"listings_backup_v{ver['version']}.csv")
    allr.to_csv(DATA / "listings.csv", index=False); scored.to_csv(RESULTS / "listings_scored.csv", index=False)
    vs = versions(); vs.append({"version": n, "file": fn, "date": newmeta["trained"], "n_train": int(len(allr)),
                                "cv": after, "n_added": int(len(new_rows))})
    (MODELS / "versions.json").write_text(json.dumps(vs, indent=2, ensure_ascii=False))
    return before, after, vs[-1]
