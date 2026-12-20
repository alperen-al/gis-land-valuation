// Google Earth Engine Code Editor: Sentinel-2 RGB view of the study area (report figure) + listing points.
// TÜRKÇE: Çalışma alanının Sentinel-2 görüntüsünü ve ilan noktalarını gösterir (asset gerekir; 00 numaralı betik gerektirmez).
var pts = ee.FeatureCollection('projects/cme434-gis/assets/gee_points'); // upload gee_points.csv (Id, Enlem, Boylam) as this asset first; see also 00_study_area_sentinel2.js (no asset needed) // Id, Enlem, Boylam, unit_tl_m2
var aoi = pts.geometry().bounds().buffer(3000);
Map.centerObject(aoi, 11);
// Ödev döneminin (20.11–19.12.2026) %20'den az bulutlu Sentinel-2 görüntüleri; tarihleri konsola yazılır.
var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(aoi)
  .filterDate('2026-11-20', '2026-12-19').filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20));
print('Nokta sayısı:', pts.size()); print('Görüntü sayısı:', s2.size());
print('Görüntü tarihleri:', s2.aggregate_array('system:time_start').map(function(t){return ee.Date(t).format('YYYY-MM-dd');}));
Map.addLayer(s2.mosaic().clip(aoi), {bands: ['B4','B3','B2'], min: 0, max: 1800}, 'Sentinel-2 RGB');
Map.addLayer(pts.style({color: 'red', pointSize: 3}), {}, 'İlan noktaları');
