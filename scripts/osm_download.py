"""Run once (e.g. in Google Colab) with internet access: pip install osmnx geopandas.
Input : gee_points.csv (Id, Enlem, Boylam). Output: osm_layers.gpkg (-> data/raw/) and osm_features.csv (distances)."""
import osmnx as ox, geopandas as gpd, pandas as pd, numpy as np
from shapely.geometry import Point
pts = pd.read_csv("gee_points.csv")
g = gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(pts.Boylam, pts.Enlem), crs=4326).to_crs(32635)
area = g.unary_union.convex_hull.buffer(5000)
area_ll = gpd.GeoSeries([area], crs=32635).to_crs(4326).iloc[0]
layers = {"ana_yol": {"highway": ["motorway","trunk","primary","secondary"]},
          "durak": {"highway": "bus_stop", "railway": ["station","tram_stop"]},
          "okul": {"amenity": ["school","university","college"]}, "hastane": {"amenity": ["hospital","clinic"]},
          "park": {"leisure": "park"}, "su": {"waterway": ["river","stream"], "natural": "water"}}
for name, tags in layers.items():
    f = ox.features_from_polygon(area_ll, tags).to_crs(32635)[["geometry"]].reset_index(drop=True)
    f.to_file("osm_layers.gpkg", layer=name, driver="GPKG"); print(name, len(f))
    g["dist_" + name] = g.geometry.distance(f.geometry.unary_union)
center = gpd.GeoSeries([Point(27.4290, 38.6140)], crs=4326).to_crs(32635).iloc[0]
g["dist_center"] = g.geometry.distance(center); g["x"], g["y"] = g.geometry.x, g.geometry.y
g.drop(columns="geometry").to_csv("osm_features.csv", index=False)
