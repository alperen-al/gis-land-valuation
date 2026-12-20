"""Builds the local feature stack (15 bands, 30 m, EPSG:32635) used by the web app.
Input : features_30m.tif (GEE export), osm_layers.gpkg (OSM export), regression_dataset_public.csv
Output: data/features_stack.tif, data/listings.csv
Run once; the web app never calls GEE or any external API.
"""
# build_backend.py — YEREL ÖZELLİK RASTERİNİ ÜRETİR (bir kez çalıştırılır)
# GEE'den indirilen 8 bantlı uydu rasteri + OSM katmanlarından hesaplanan 7 mesafe bandı tek bir 15 bantlı
# features_stack.tif dosyasında birleştirilir. Web uygulaması tüm tahminleri bu dosyadan yapar (dış API yok).
import numpy as np, pandas as pd, rasterio, geopandas as gpd, pyogrio, shapely
from rasterio import features as rfeat
from scipy.ndimage import uniform_filter
from scipy.spatial import cKDTree

# GEE'den gelen bantlar ve OSM katman adları (gpkg içindeki katman adı -> özellik adı).
GEE_BANDS = ["ndvi", "ndbi", "mndwi", "ntl", "elev", "slope", "builtup", "built_change"]
DIST = {"dist_main_road": "ana_yol", "dist_bus_stop": "durak", "dist_school": "okul",
        "dist_hospital": "hastane", "dist_park": "park", "dist_water": "su"}
# Manisa şehir merkezi koordinatı (merkeze uzaklık özelliği için).
CENTER_LL = (27.4290, 38.6140)  # Manisa city centre (lon, lat), approximate
# Eğitim özellikleri 100 m tampon ortalaması olduğu için raster de ~7×7 piksellik pencereyle yumuşatılır.
WIN = 7  # ~ 100 m radius buffer used when extracting the training features (7 px x 30 m ~ 210 m)

# GEE'den indirilen 30 m rasteri oku.
with rasterio.open("data/raw/features_30m.tif") as r:
    arr = r.read().astype("float64"); T = r.transform; crs = r.crs; H, W = r.height, r.width

# Boş pikselleri yok sayan hareketli ortalama (pencere içindeki geçerli piksellerin ortalaması).
def nan_mean(a, size):
    v = np.isfinite(a).astype("float64"); a0 = np.where(np.isfinite(a), a, 0.0)
    num = uniform_filter(a0, size, mode="nearest"); den = uniform_filter(v, size, mode="nearest")
    out = np.where(den > 0.05, num / np.maximum(den, 1e-9), np.nan)
    return np.where(np.isfinite(a) | (den > 0.5), out, np.nan)

sm = np.stack([nan_mean(arr[i], WIN) for i in range(len(GEE_BANDS))])
jj, ii = np.meshgrid(np.arange(W), np.arange(H))
cx = T.c + (jj + 0.5) * T.a; cy = T.f + (ii + 0.5) * T.e
cells = np.c_[cx.ravel(), cy.ravel()]

# OSM MESAFELERİ: her 30 m hücrenin en yakın ana yol / durak / okul / hastane / park / su öğesine mesafesi.
# Çizgi ve alanların sınırları 10 m aralıklarla noktalara bölünür, cKDTree ile en yakın nokta bulunur;
# bir alanın (ör. park) içindeki hücrelerin mesafesi 0 yapılır.
dist = []
for name, layer in DIST.items():
    g = gpd.read_file("data/raw/osm_layers.gpkg", layer=layer)
    geoms = g.geometry.values
    pts = []
    for geom in geoms:
        gg = geom.boundary if geom.geom_type in ("Polygon", "MultiPolygon") else geom
        if gg.geom_type != "Point": gg = shapely.segmentize(gg, 10)
        pts.append(shapely.get_coordinates(gg))
    d = cKDTree(np.vstack(pts)).query(cells)[0].reshape(H, W)
    polys = [x for x in geoms if x.geom_type in ("Polygon", "MultiPolygon")]
    if polys:
        inside = rfeat.rasterize(polys, out_shape=(H, W), transform=T, fill=0, default_value=1).astype(bool)
        d[inside] = 0
    dist.append(d); print(name, round(float(np.median(d))), "m median")
# Merkeze uzaklık bandı ve 15 bandın tek dosyada birleştirilmesi (sıkıştırılmış, karolu GeoTIFF).
from pyproj import Transformer
cxm, cym = Transformer.from_crs(4326, 32635, always_xy=True).transform(*CENTER_LL)
dcen = np.hypot(cx - cxm, cy - cym)
stack = np.concatenate([sm, dcen[None], np.stack(dist)]).astype("float32")
names = GEE_BANDS + ["dist_center"] + list(DIST)
prof = dict(driver="GTiff", height=H, width=W, count=len(names), dtype="float32", crs=crs, transform=T,
            nodata=np.nan, compress="deflate", predictor=3, tiled=True, blockxsize=256, blockysize=256)
with rasterio.open("data/features_stack.tif", "w", **prof) as dst:
    dst.write(stack)
    for k, n in enumerate(names): dst.set_band_description(k + 1, n)
pd.read_csv("data/regression_dataset_public.csv").to_csv("data/listings.csv", index=False)

# DOĞRULAMA: rasterden okunan değerler, eğitim tablosundaki GEE/OSM değerleriyle karşılaştırılır (korelasyon, MAE).
# ---- validation: stack sampled at the training points vs. features computed in GEE / OSM
chk = pd.read_csv("data/regression_dataset_public.csv")
col = ((chk.x - T.c) / T.a - 0.5).values; row = ((chk.y - T.f) / T.e - 0.5).values
from scipy.ndimage import map_coordinates
for k, n in enumerate(names):
    v = map_coordinates(np.nan_to_num(stack[k], nan=np.nanmedian(stack[k])), [row, col], order=1)
    print(f"{n:15s} corr={np.corrcoef(v, chk[n])[0,1]:.3f}  MAE={np.mean(np.abs(v-chk[n])):.3f}")
