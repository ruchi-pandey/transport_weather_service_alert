import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

df = pd.read_csv('./KTMD/gtfs/stops_cleaned.txt')

df["geometry"] = gpd.GeoSeries.from_wkt(df["geometry"])

# Assuming df already has stop_lon, stop_lat, and geometry = [Point(xy) ...]
stops = gpd.GeoDataFrame(df.copy(), geometry="geometry", crs="EPSG:4326")

# Project to UTM (Kathmandu is UTM Zone 45N -> EPSG:32645, or auto-estimate)
stops_m = stops.to_crs(stops.estimate_utm_crs())
centroid_m = gpd.GeoSeries([Point(stops_m.geometry.x.mean(), stops_m.geometry.y.mean())], crs=stops_m.crs).iloc[0]

stops_m["dist_to_center_m"] = stops_m.geometry.distance(centroid_m)

# Count nearby stops within 600m as a proxy for hub/interchange clustering
stops_m["nearby_stops_600m"] = stops_m.geometry.apply(
    lambda geom: stops_m.geometry.distance(geom).le(600).sum() - 1
)

# Optional: boost stops if stop_name / tag columns match hub/station/chowk keywords
hub_keywords = ["station", "park", "chowk", "gate", "bus_station", "hub", "terminal"]
text_cols = [c for c in ["stop_name", "stop_desc", "amenity", "public_transport", "highway"] if c in stops_m.columns]

def keyword_score(row):
    blob = " ".join(str(row[c]).lower() for c in text_cols if pd.notna(row[c]))
    return sum(1 for kw in hub_keywords if kw in blob)

stops_m["kw_score"] = stops_m.apply(keyword_score, axis=1)

# Rank candidates: prioritize keyword/hub signals, then local stop density, then proximity to center
candidates = stops_m.sort_values(
    by=["kw_score", "nearby_stops_600m", "dist_to_center_m"],
    ascending=[False, False, True],
)

print(candidates[["stop_id", "stop_name", "kw_score", "nearby_stops_600m", "dist_to_center_m"]].head(10))
anchor_stop_id = candidates.iloc[0]["stop_id"]
print("Selected anchor stop:", anchor_stop_id)

# Flag the anchor in the stops file
stops_m["is_anchor"] = stops_m["stop_id"] == anchor_stop_id

anchor_stop_name = candidates.iloc[0]["stop_name"]
print("Selected anchor stop:", anchor_stop_name)