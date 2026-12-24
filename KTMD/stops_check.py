import pandas as pd

filepath = 'C:/Users/Surface/Downloads/projects/transport_weather_service_alert/KTMD'
out_path = filepath + '/stops_cleaned.txt'
stops = pd.read_csv(filepath + '/stops_geo.txt')

from math import radians, sin, cos, sqrt, atan2

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000
    p1, p2 = radians(lat1), radians(lat2)
    dp = radians(lat2 - lat1)
    dl = radians(lon2 - lon1)
    a = sin(dp/2)**2 + cos(p1)*cos(p2)*sin(dl/2)**2
    return 2*R*atan2(sqrt(a), sqrt(1-a))

def dedupe_by_distance(df, threshold_m=50):
    df = df.reset_index(drop=True)
    keep = []
    kept_coords = []
    for i, row in df.iterrows():
        is_dup = any(
            haversine_m(row.stop_lat, row.stop_lon, la, lo) < threshold_m
            for la, lo in kept_coords
        )
        if not is_dup:
            keep.append(i)
            kept_coords.append((row.stop_lat, row.stop_lon))
    return df.loc[keep]

stops_clean = dedupe_by_distance(stops, threshold_m=30)
print(f"Before: {len(stops)}  After: {len(stops_clean)}")

stops_clean.to_csv(out_path, index=False)
print(f"Wrote {len(stops_clean)} rows to {out_path}")
