// Google Earth Engine: remote-sensing features (mean in 100 m buffer) + 30 m GeoTIFF export (used by the offline app).
var pts = ee.FeatureCollection('projects/cme434-gis/assets/gee_points'); // upload gee_points.csv (Id, Enlem, Boylam) as this asset first; see also 00_study_area_sentinel2.js (no asset needed)
var aoi = pts.geometry().bounds().buffer(3000);
function maskS2(img) {
  var scl = img.select('SCL');
  var ok = scl.neq(1).and(scl.neq(3)).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10));
  return img.select(['B2','B3','B4','B8','B11']).updateMask(ok).divide(10000);
}
var comp = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(aoi)
  .filterDate('2025-12-19', '2026-12-19').filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30)).map(maskS2).median();
var ndvi = comp.normalizedDifference(['B8','B4']).rename('ndvi');
var ndbi = comp.normalizedDifference(['B11','B8']).rename('ndbi');
var mndwi = comp.normalizedDifference(['B3','B11']).rename('mndwi');
var ntl = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG').filterDate('2023-01-01','2024-12-31').select('avg_rad').median().rename('ntl');
var dem = ee.Image('USGS/SRTMGL1_003').rename('elev'); var slope = ee.Terrain.slope(dem).rename('slope');
var builtup = ee.ImageCollection('ESA/WorldCover/v200').first().eq(50).rename('builtup');
var bchg = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2020').select('built_surface')
  .subtract(ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2000').select('built_surface')).rename('built_change');
var stack = ndvi.addBands([ndbi, mndwi, ntl, dem, slope, builtup, bchg]).toFloat();
var out = stack.reduceRegions({collection: pts.map(function(f){return f.buffer(100);}), reducer: ee.Reducer.mean(), scale: 30, crs: 'EPSG:32635'});
Export.table.toDrive({collection: out, description: 'gee_features', fileFormat: 'CSV',
  selectors: ['Id','ndvi','ndbi','mndwi','ntl','elev','slope','builtup','built_change']});
Export.image.toDrive({image: stack.clip(aoi), description: 'features_30m', region: aoi, scale: 30,
  crs: 'EPSG:32635', maxPixels: 1e9, fileFormat: 'GeoTIFF'});
