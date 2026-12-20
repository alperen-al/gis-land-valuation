// Google Earth Engine: remote-sensing features (mean in 100 m buffer) + 30 m GeoTIFF export (used by the offline app).
// TÜRKÇE: UZAKTAN ALGILAMA ÖZELLİKLERİNİN ÇIKARILMASI
// Her ilan için 100 m tampon içindeki ortalama değerler (tablo) ve tüm alan için 30 m'lik raster (uygulama için) üretilir.
var pts = ee.FeatureCollection('projects/cme434-gis/assets/gee_points'); // upload gee_points.csv (Id, Enlem, Boylam) as this asset first; see also 00_study_area_sentinel2.js (no asset needed)
var aoi = pts.geometry().bounds().buffer(3000);
// Bulut, bulut gölgesi ve doymuş pikselleri SCL bandıyla maskeler; yansıma değerlerini 0–1'e ölçekler.
function maskS2(img) {
  var scl = img.select('SCL');
  var ok = scl.neq(1).and(scl.neq(3)).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10));
  return img.select(['B2','B3','B4','B8','B11']).updateMask(ok).divide(10000);
}
// Son 1 yılın bulutsuz Sentinel-2 görüntülerinin medyan kompoziti (mevsim etkisini azaltır).
var comp = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(aoi)
  .filterDate('2025-12-19', '2026-12-19').filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30)).map(maskS2).median();
// NDVI = bitki örtüsü, NDBI = yapılaşma, MNDWI = su indeksi (normalize fark oranları).
var ndvi = comp.normalizedDifference(['B8','B4']).rename('ndvi');
var ndbi = comp.normalizedDifference(['B11','B8']).rename('ndbi');
var mndwi = comp.normalizedDifference(['B3','B11']).rename('mndwi');
// Gece ışıkları (NOAA VIIRS, 2023–2024 medyanı): yerleşim ve ekonomik aktivite göstergesi.
var ntl = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG').filterDate('2023-01-01','2024-12-31').select('avg_rad').median().rename('ntl');
// SRTM sayısal yükseklik modeli (30 m): yükseklik ve eğim.
var dem = ee.Image('USGS/SRTMGL1_003').rename('elev'); var slope = ee.Terrain.slope(dem).rename('slope');
// ESA WorldCover 2021: yapılaşmış alan (sınıf 50) = 1, diğer = 0.
var builtup = ee.ImageCollection('ESA/WorldCover/v200').first().eq(50).rename('builtup');
// JRC GHSL: 2000–2020 arası yapılaşmış yüzey artışı (kentsel büyüme).
var bchg = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2020').select('built_surface')
  .subtract(ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2000').select('built_surface')).rename('built_change');
var stack = ndvi.addBands([ndbi, mndwi, ntl, dem, slope, builtup, bchg]).toFloat();
// Her ilan noktasının 100 m tamponunda 30 m ölçekte ortalama -> CSV olarak Drive'a.
var out = stack.reduceRegions({collection: pts.map(function(f){return f.buffer(100);}), reducer: ee.Reducer.mean(), scale: 30, crs: 'EPSG:32635'});
Export.table.toDrive({collection: out, description: 'gee_features', fileFormat: 'CSV',
  selectors: ['Id','ndvi','ndbi','mndwi','ntl','elev','slope','builtup','built_change']});
// Tüm çalışma alanının 8 bantlı 30 m GeoTIFF'i -> build_backend.py bunu kullanır.
Export.image.toDrive({image: stack.clip(aoi), description: 'features_30m', region: aoi, scale: 30,
  crs: 'EPSG:32635', maxPixels: 1e9, fileFormat: 'GeoTIFF'});
