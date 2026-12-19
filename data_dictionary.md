# Data Dictionary — data/listings.csv (public version of regression_dataset.csv)

CME434 Geographic Information Systems, Karabük University. Study area: Yunusemre, Manisa (Türkiye).
Listings: manually collected "Satılık Arsa" ads, ad dates 2026-11-26 to 2026-12-19. 305 rows (1 row = 1 listing/parcel).
Projected CRS for x, y: EPSG:32635 (WGS 84 / UTM zone 35N). Geographic CRS: EPSG:4326.

| Column | Unit | Source / description |
|---|---|---|
| id | – | Row identifier (1–305) |
| ilan_tarihi | date | Ad date from the listing |
| fiyat_tl | TL | Asking price from the listing |
| latitude, longitude | degrees (EPSG:4326) | Parcel location, read manually from the listing map |
| x, y | m (EPSG:32635) | Projected coordinates computed from latitude/longitude |
| **unit_tl_m2** | TL/m² | **Target.** Fiyat_TL / m² |
| imar_durumu | category | Zoning status from the listing |
| m2 | m² | Parcel area from the listing |
| tapu_durumu | category | Title deed status from the listing |
| kimden | category | Seller type (e.g. emlak ofisinden, sahibinden) |
| ndvi | index (−1..1) | Sentinel-2 SR Harmonized (B8, B4), cloud-masked median 2025-12-19 to 2026-12-19, 10 m, mean in 100 m buffer (GEE) |
| ndbi | index (−1..1) | Sentinel-2 SR Harmonized (B11, B8), same composite, 20 m, 100 m buffer mean |
| mndwi | index (−1..1) | Sentinel-2 SR Harmonized (B3, B11), same composite, 20 m, 100 m buffer mean |
| ntl | nW/cm²/sr | VIIRS DNB monthly (NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG), avg_rad median 2023–2024, ~500 m, 100 m buffer mean |
| elev | m | SRTM GL1 (USGS/SRTMGL1_003), 30 m, 100 m buffer mean |
| slope | degrees | Derived from SRTM with ee.Terrain.slope, 30 m, 100 m buffer mean |
| builtup | share 0–1 | ESA WorldCover v200 (2021), class 50 built-up, 10 m, share within 100 m buffer |
| built_change | m² per 100 m cell | JRC GHSL GHS_BUILT_S built-up surface 2020 minus 2000, 100 m, 100 m buffer mean |
| dist_center | m | Euclidean distance to Manisa city centre (38.6140 N, 27.4290 E, approximate) |
| dist_main_road | m | Distance to nearest OSM motorway/trunk/primary/secondary road |
| dist_bus_stop | m | Distance to nearest OSM bus stop / railway station / tram stop |
| dist_school | m | Distance to nearest OSM school/college/university |
| dist_hospital | m | Distance to nearest OSM hospital/clinic |
| dist_park | m | Distance to nearest OSM leisure=park |
| dist_water | m | Distance to nearest OSM river/stream/water body |

OSM data: OpenStreetMap contributors (ODbL), downloaded with osmnx on 2026-12-19. Distances are Euclidean in EPSG:32635.
Not used as features: Kaks_Emsal and Gabari (almost entirely missing in the listings).

## Additional columns in value_points.gpkg / value_points.shp / regression_dataset.csv

| Column | Unit | Source / description |
|---|---|---|
| kaks_emsal | ratio | Kaks (Emsal) from the listing; empty in 286 of 305 listings (not stated by the seller) |
| gabari | m | Gabari (max. building height) from the listing; empty in 299 of 305 listings |
| ilan_no | – | Listing number. **Private files only** (report appendix), not in this repository |
| url | – | Listing URL (reference). **Private files only** (report appendix), not in this repository |
| geometry | point, EPSG:4326 | Parcel location (= longitude, latitude) |

`value_points.gpkg` (layer `value_points`) keeps the full column names. Shapefile field names are limited to 10 characters, so
`value_points.shp` uses: `ilan_trh` = ilan_tarihi, `imar` = imar_durumu, `tapu` = tapu_durumu, `lat`/`lon` = latitude/longitude,
`built_chg` = built_change, `d_center`, `d_mainroad`, `d_busstop`, `d_school`, `d_hospital`, `d_park`, `d_water` = dist_* columns.
Encoding UTF-8 (`.cpg`).

## Output columns (results/listings_scored.csv, app download "valuation_results")

| Column | Unit | Description |
|---|---|---|
| pred_unit_tl_m2 | TL/m² | Model prediction for the listing, **out-of-fold** from spatial block CV (the listing itself was not used to train the model that predicts it) |
| ratio | – | unit_tl_m2 / pred_unit_tl_m2 (asking price relative to predicted value) |
| deger_sinifi | class | Ucuz (underpriced) ratio < 0.85 · Adil (fair) 0.85–1.15 · Pahalı (overpriced) ratio > 1.15 |

## Raster outputs

| File | Unit | Description |
|---|---|---|
| data/features_stack.tif | see feature table | 15 bands (feature names as band descriptions), 30 m, EPSG:32635, ~100 m neighbourhood mean of the GEE layers + OSM distances |
| results/land_value_tl_m2.tif | TL/m² | Predicted unit value on the 30 m grid for a reference parcel (median area, Tarla, Müstakil Tapulu); cells farther than 2.5 km from any listing are masked |
| results/price_index.tif | index | 100 × predicted value / study-area median (median = 100) |

The public files do not contain listing numbers (İlan No) or URLs; they are kept in the private report appendix (course data policy).
