import os
import networkx as nx
import numpy as np
import pandas as pd
import geopandas as gpd
import osmnx as ox
from shapely.geometry import Point
from pathlib import Path

# 1. Load OSM Network for Kathmandu
print("Loading OSM network for Kathmandu...")
G=ox.graph_from_place("Kathmandu, Nepal", network_type="drive")
# Project graph to UTM for accurate metric distance calculations (Zone 45N for Kathmandu)
G_proj = ox.project_graph(G)
ox.settings.use_cache = True
# Cache is typically located in ~/.cache/osmnx or the cache folder you specified

# 2. Load GTFS stops.txt
print("Loading GTFS stops.txt...") 
stops_df = pd.read_csv("KTMD/stops.txt")
# Expected columns in stops.txt: stop_id, stop_name, stop_lat, stop_lon

# 3. Convert stops DataFrame to GeoDataFrame
geometry = [Point(xy) for xy in zip(stops_df["stop_lon"], stops_df["stop_lat"])]
stops_gdf = gpd.GeoDataFrame(stops_df, geometry=geometry, crs="EPSG:4326")
stops_projected = stops_gdf.to_crs(G_proj.graph["crs"])

# Snap stops to the nearest network nodes
node_ids=[]
for idx, row in stops_projected.iterrows():
    nearest_node = ox.distance.nearest_nodes(G_proj, X=row.geometry.x, Y=row.geometry.y)
    node_ids.append(nearest_node)

stops_df["node_id"]=node_ids

# 3. Create Agency and Calendar Files
agency_df = pd.DataFrame(
    [{
        "agency_id": "KTM_1",
        "agency_name": "Kathmandu Transit Authority",
        "agency_url": "http://",
        "agency_timezone":"Asia/Kathmandu",
    }]
)
filepath = Path("./gtfs/agency.txt")
agency_df.to_csv(filepath, index=False)

calendar_df = pd.DataFrame([{
    "service_id":"WEEKDAY",
    "service_id": "WEEKDAY",
    "monday": 1,
    "tuesday": 1,
    "wednesday": 1,
    "thursday": 1,
    "friday": 1,
    "saturday": 0,
    "sunday": 0,
    "start_date": "20260101",
    "end_date": "20261231",
}])

filepath = Path("./gtfs/calendar.txt")
calendar_df.to_csv(filepath)

# 4. Define Routes and Generate Trips / Stop Times
# Example route mapping: define sequences of stop_ids for your routes
routes_data = [{"route_id":"R1", "route_short_name":"Bus1", "route_type":3}]
routes_df = pd.DataFrame(routes_data)
filepath = Path("./gtfs/routes.txt")
routes_df.to_csv(filepath,index=False)

# Sample stop sequence for Route 1 (using your stop_ids)
# Assuming stops_df has at least 3 stops
sample_route_stops = stops_df["stop_id"].head(5).tolist()

trips_data=[{
    "route_id":"R1",
    "service_id":"WEEKDAY",
    "trip_id":"TRIP_R1_01",
    "trip_headsign":"City Centre",
}]

# Calculate stop_times via network routing
stop_times = []
departure_time = 8 * 3600  # Start at 08:00:00 in seconds from midnight
average_speed_mps = 6.0 # ~21.6 km/h urban transit speed

current_time = departure_time
for i in range(len(sample_route_stops)):
    stop_id = sample_route_stops[i]

    if i>0:
        prev_row = stops_df.loc[stops_df["stop_id"]==sample_route_stops[i-1],"node_id"]
        curr_row = stops_df.loc[stops_df["stop_id"]==stop_id,"node_id"]

        if prev_row.empty or curr_row.empty:
            current_time += 300  # Fallback if nodes not found
        else:
            prev_node = int(prev_row.values[0])   # no ["node_id"] here
            curr_node = int(curr_row.values[0])

        try:
            #Calculte shortest path length in metres
            path_length = nx.shortest_path_length(G_proj, source=prev_node,target=curr_node, weight="length")
            travel_time_sec = path_length/average_speed_mps
            current_time += travel_time_sec
        except nx.NetworkXNoPath:
            # Fallback if graph is disconnected
            current_time += 300

    arrival_time_str = f"{int(current_time // 3600):02d}:{int((current_time % 3600) // 60):02d}:{int(current_time % 60):02d}"
    departure_time_str = arrival_time_str

    stop_times.append({
        "trip_id": "TRIP_R1_01",
        "arrival_time": arrival_time_str,
        "departure_time": departure_time_str,
        "stop_id": stop_id,
        "stop_sequence": i + 1,
    })

stop_times_df = pd.DataFrame(stop_times)
filepath = Path("./gtfs/stop_times.txt")
stop_times_df.to_csv(filepath, index=False)

print("Static GTFS files generated successfully: agency.txt, routes.txt, trips.txt, stop_times.txt, calendar.txt")