import math
import geopandas as gpd
import pandas as pd
import networkx as nx
import osmnx as ox

AGENCY_ID = "8000020132071"
SERVICE_ID = "WKDAY"

# 1. Project stops to UTM (Kathmandu -> EPSG:32645 or auto)
stops_gdf = gpd.GeoDataFrame(df.copy(), geometry="geometry", crs="EPSG:4326")
stops_m = stops_gdf.to_crs(stops_gdf.estimate_utm_crs())

anchor_row = stops_m.loc[stops_m["stop_id"] == anchor_stop_id].iloc[0]
anchor_pt = anchor_row.geometry

def bearing_from_anchor(pt):
    dx = pt.x - anchor_pt.x
    dy = pt.y - anchor_pt.y
    return (math.degrees(math.atan2(dx, dy)) + 360) % 360

stops_m["dist_anchor_m"] = stops_m.geometry.distance(anchor_pt)
stops_m["bearing_anchor"] = stops_m.geometry.apply(bearing_from_anchor)

# 2. Assign Tokyo-style routes around the anchor
central_cutoff = stops_m["dist_anchor_m"].quantile(0.20)

def assign_tokyo_route(row):
    if row["stop_id"] == anchor_stop_id or row["dist_anchor_m"] <= central_cutoff:
        return "40"  # Central
    b = row["bearing_anchor"]
    if b >= 315 or b < 45:
        return "30"  # North
    elif 45 <= b < 180:
        return "10"  # East
    else:
        return "20"  # West (adjust if you add a South route 50)

stops_m["route_id"] = stops_m.apply(assign_tokyo_route, axis=1)

# 3. Write routes.txt
routes_df = pd.DataFrame([
    ("10", AGENCY_ID, "", "Aバス 東ルート", "", 3, "66FFFF", "000000"),
    ("20", AGENCY_ID, "", "Aバス 西ルート", "", 3, "FFC000", "000000"),
    ("30", AGENCY_ID, "", "Aバス 北ルート", "", 3, "FF5B5B", "000000"),
    ("40", AGENCY_ID, "", "Aバス 中央ルート", "", 3, "92D050", "000000"),
], columns=[
    "route_id", "agency_id", "route_short_name", "route_long_name",
    "route_desc", "route_type", "route_color", "route_text_color"
])
routes_df.to_csv("routes.txt", index=False)

# 4. Snap to OSM & order outward from anchor_stop_id
minx, miny, maxx, maxy = stops_gdf.total_bounds
G = ox.graph_from_bbox(bbox=(minx - 0.005, miny - 0.005, maxx + 0.005, maxy + 0.005), network_type="drive")
stops_gdf["osmid"] = ox.nearest_nodes(G, X=stops_gdf.geometry.x.values, Y=stops_gdf.geometry.y.values)
stop_to_node = dict(zip(stops_gdf["stop_id"], stops_gdf["osmid"]))

def order_from_anchor(stop_ids):
    remaining = [s for s in stop_ids if s != anchor_stop_id]
    ordered = [anchor_stop_id]
    curr = stop_to_node[anchor_stop_id]
    while remaining:
        nxt = min(
            remaining,
            key=lambda s: nx.shortest_path_length(G, curr, stop_to_node[s], weight="length")
            if nx.has_path(G, curr, stop_to_node[s]) else float("inf"),
        )
        ordered.append(nxt)
        remaining.remove(nxt)
        curr = stop_to_node[nxt]
    return ordered

seq_rows, trip_rows = [], []
for rid in ["10", "20", "30", "40"]:
    r_stops = stops_m.loc[stops_m["route_id"] == rid, "stop_id"].unique().tolist()
    if anchor_stop_id not in r_stops:
        r_stops.append(anchor_stop_id)
    outbound = order_from_anchor(r_stops)
    for direction_id, pattern in [(0, outbound), (1, list(reversed(outbound)))]:
        for seq, sid in enumerate(pattern, start=1):
            seq_rows.append({"route_id": rid, "direction_id": direction_id, "stop_sequence": seq, "stop_id": sid})
        for hour in range(6, 22):
            trip_rows.append({
                "route_id": rid,
                "service_id": SERVICE_ID,
                "trip_id": f"R{rid}_D{direction_id}_{SERVICE_ID}_{hour:02d}00",
                "trip_headsign": f"Route_{rid}_D{direction_id}",
                "direction_id": direction_id,
            })

pd.DataFrame(seq_rows).to_csv("route_stop_sequences.csv", index=False)
pd.DataFrame(trip_rows).to_csv("trips.txt", index=False)