"""Predicts land value (TL/m2) on the 30 m grid with the latest model and writes the price-index map."""
# make_value_map.py — 30 m tahmini değer ve fiyat indeksi haritalarını üretir (GeoTIFF + rapor için PNG).
# Referans parsel: medyan alan, Tarla, Müstakil Tapulu, Emlak Ofisinden.
import numpy as np, core, matplotlib.pyplot as plt
from matplotlib import cm
model, meta, ver = core.latest(); L = core.load_listings(); a, T, _ = core.stack()
mask = core.study_mask(L)
ref = {"m2": float(L.m2.median()), "imar_durumu": "Tarla", "tapu_durumu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden"}
# Her hücre için tahmin (TL/m²) ve indeks (medyan = 100).
pred = core.predict_grid(model, meta, ref, mask); idx = core.to_index(pred)
open("results/land_value_tl_m2.tif", "wb").write(core.geotiff_bytes(pred, T, "predicted_tl_m2"))
open("results/price_index.tif", "wb").write(core.geotiff_bytes(idx, T, "price_index_median100"))
# Rapor şekli: indeks haritası + ilan noktaları.
fig, ax = plt.subplots(figsize=(8, 9)); ext = [T.c, T.c + a.shape[2] * T.a, T.f + a.shape[1] * T.e, T.f]
im = ax.imshow(idx, extent=ext, cmap="RdYlGn_r", vmin=40, vmax=250)
ax.scatter(L.x, L.y, s=3, c="k", alpha=0.5, label="İlan noktaları / listings")
ax.set_title(f"Fiyat indeksi (çalışma alanı medyanı = 100) – referans parsel: {ref['imar_durumu']}, {ref['m2']:.0f} m²")
ax.set_xlabel("x (m, EPSG:32635)"); ax.set_ylabel("y (m)"); fig.colorbar(im, label="Fiyat indeksi / Price index"); ax.legend(loc="lower left")
fig.tight_layout(); fig.savefig("results/price_index_map.png", dpi=150)
v = pred[np.isfinite(pred)]
print("cells:", v.size, "| TL/m2 p5/50/95:", np.percentile(v, [5, 50, 95]).round(0), "| idx p5/50/95:", np.nanpercentile(idx, [5, 50, 95]).round(0))
