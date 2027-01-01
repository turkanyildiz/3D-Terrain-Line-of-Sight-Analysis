import streamlit as st
import rasterio
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import folium
from streamlit_folium import st_folium
from pyproj import Transformer

st.set_page_config(page_title="3D Terrain LoS & 360° Viewshed Analyzer", layout="wide")

st.title("🛰️ 3D Terrain Line-of-Sight (LoS) & 360° Viewshed Analysis Tool")
st.markdown(
    "Interactive geospatial engineering platform using **30m Copernicus DEM (Ankara, UTM Zone 36N)** "
    "for point-to-point Line-of-Sight profiling, interactive satellite map visualization, and 360° radar viewshed modeling."
)

@st.cache_data
def load_dem(path):
    with rasterio.open(path) as src:
        elev = src.read(1).astype(float)
        transform = src.transform
        bounds = src.bounds
    return elev, transform, bounds

elev, transform, bounds = load_dem("sample_ankara_dem.tif")
rows, cols = elev.shape
transformer_to_wgs84 = Transformer.from_crs("EPSG:32636", "EPSG:4326", always_xy=True)

st.sidebar.header("⚙️ Sensor & Target Parameters")

st.sidebar.subheader("1. Observer / Radar Station")
obs_x_pct = st.sidebar.slider("Observer Easting Position (%)", 10, 90, 35)
obs_y_pct = st.sidebar.slider("Observer Northing Position (%)", 10, 90, 55)
h1 = st.sidebar.slider("Radar Tower Height h1 (m)", 5, 250, 45)

st.sidebar.subheader("2. Target / UAV (For LoS Profile)")
tgt_x_pct = st.sidebar.slider("Target Easting Position (%)", 10, 90, 75)
tgt_y_pct = st.sidebar.slider("Target Northing Position (%)", 10, 90, 40)
h2 = st.sidebar.slider("Target / UAV Altitude h2 (m)", 0, 1200, 120)

st.sidebar.subheader("3. 360° Viewshed Settings")
viewshed_radius_km = st.sidebar.slider("Radar Coverage Radius (km)", 3, 15, 8)
target_layer_alt = st.sidebar.slider("360° Target Flight Altitude AGL (m)", 10, 500, 100)
use_curvature = st.sidebar.checkbox("Apply Earth Curvature Correction (Δh ≈ d² / 2R)", value=True)

# UTM Coordinates
x1 = bounds.left + (bounds.right - bounds.left) * (obs_x_pct / 100.0)
y1 = bounds.bottom + (bounds.top - bounds.bottom) * (obs_y_pct / 100.0)
x2 = bounds.left + (bounds.right - bounds.left) * (tgt_x_pct / 100.0)
y2 = bounds.bottom + (bounds.top - bounds.bottom) * (tgt_y_pct / 100.0)

# Convert to WGS84 (Lat/Lon) for Interactive Map
lon1, lat1 = transformer_to_wgs84.transform(x1, y1)
lon2, lat2 = transformer_to_wgs84.transform(x2, y2)

# --- 1. Point-to-Point LoS Calculation ---
total_dist = np.hypot(x2 - x1, y2 - y1)
num_steps = max(int(total_dist // 30), 10)
xs = np.linspace(x1, x2, num_steps)
ys = np.linspace(y1, y2, num_steps)
distances = np.linspace(0, total_dist, num_steps)

terrain_z = []
for x, y in zip(xs, ys):
    r, c = rasterio.transform.rowcol(transform, x, y)
    r = np.clip(r, 0, rows - 1)
    c = np.clip(c, 0, cols - 1)
    terrain_z.append(elev[r, c])
terrain_z = np.array(terrain_z)

R_earth = 6371000.0
if use_curvature:
    effective_terrain_z = terrain_z - (distances ** 2) / (2 * R_earth)
else:
    effective_terrain_z = terrain_z.copy()

z_start = effective_terrain_z[0] + h1
z_end = effective_terrain_z[-1] + h2
los_z = np.linspace(z_start, z_end, num_steps)

blocked_mask = effective_terrain_z > los_z
is_blocked = bool(np.any(blocked_mask))

# Top Metrics
col1, col2, col3, col4 = st.columns(4)
col1.metric("LoS Distance", f"{total_dist / 1000:.2f} km")
col2.metric("Radar Ground Elev.", f"{terrain_z[0]:.1f} m")
col3.metric("Max Ridge Elev.", f"{np.max(terrain_z):.1f} m")
col4.metric("LoS Status", "🔴 OBSTRUCTED" if is_blocked else "🟢 CLEAR")

# Tabs for Different Engineering Views
tab1, tab2, tab3 = st.tabs([
    "📈 3D Elevation Cross-Section (LoS)",
    "🗺️ Interactive Satellite & Terrain Map",
    "📡 360° Radar Viewshed Coverage Map"
])

with tab1:
    fig, ax = plt.subplots(figsize=(12, 4.8), dpi=140)
    dist_km = distances / 1000.0
    status_text = "OBSTRUCTED (BLIND SPOT DETECTED)" if is_blocked else "CLEAR LINE-OF-SIGHT"

    ax.fill_between(dist_km, effective_terrain_z, np.min(effective_terrain_z) - 40, color="#8d6e63", alpha=0.55, label="3D Terrain Profile (DEM)")
    ax.plot(dist_km, effective_terrain_z, color="#4e342e", linewidth=1.8)

    line_color = "#d32f2f" if is_blocked else "#2e7d32"
    ax.plot(dist_km, los_z, linestyle="--", color=line_color, linewidth=2.2, label=f"Line of Sight - {status_text}")

    if is_blocked:
        ax.fill_between(dist_km, los_z, effective_terrain_z, where=blocked_mask, color="red", alpha=0.45, label="Terrain Masking (Blind Spot)")

    ax.scatter([0], [z_start], color="#1565c0", s=90, zorder=5, label=f"Radar Tower (+{h1}m)")
    ax.scatter([dist_km[-1]], [z_end], color="#ff8f00", s=90, zorder=5, label=f"Target / UAV (+{h2}m)")

    ax.set_title(f"Automated 3D Terrain Line-of-Sight Profile | {status_text}", fontsize=12, fontweight="bold")
    ax.set_xlabel("Distance (km)")
    ax.set_ylabel("Elevation Above Sea Level (m)")
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(loc="best")
    plt.tight_layout()
    st.pyplot(fig)

with tab2:
    st.markdown(f"**Radar Coordinates:** `{lat1:.5f}° N, {lon1:.5f}° E` | **Target Coordinates:** `{lat2:.5f}° N, {lon2:.5f}° E`")
    center_lat, center_lon = (lat1 + lat2) / 2, (lon1 + lon2) / 2
    m = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles="OpenStreetMap")
    folium.TileLayer(
        tiles="https://arcgisonline.com" + "/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri",
        name="Esri Satellite Imagery"
    ).add_to(m)

    folium.Marker(
        [lat1, lon1],
        popup=f"Radar Tower (+{h1}m)",
        tooltip="Observer / Radar Station",
        icon=folium.Icon(color="blue", icon="tower-broadcast", prefix="fa")
    ).add_to(m)

    folium.Marker(
        [lat2, lon2],
        popup=f"Target / UAV (+{h2}m)",
        tooltip="Target / UAV",
        icon=folium.Icon(color="orange", icon="plane", prefix="fa")
    ).add_to(m)

    ray_color = "red" if is_blocked else "green"
    folium.PolyLine(
        locations=[[lat1, lon1], [lat2, lon2]],
        color=ray_color,
        weight=4,
        opacity=0.85,
        tooltip=f"Line of Sight: {'Obstructed' if is_blocked else 'Clear'} ({total_dist/1000:.2f} km)"
    ).add_to(m)

    folium.LayerControl().add_to(m)
    st_folium(m, width=1100, height=500, returned_objects=[])

with tab3:
    st.markdown(
        f"Computing **360° Radar Visibility (Viewshed)** within a **{viewshed_radius_km} km** radius "
        f"for targets flying at **{target_layer_alt} m** above ground level."
    )
    r_obs, c_obs = rasterio.transform.rowcol(transform, x1, y1)
    r_obs = int(np.clip(r_obs, 0, rows - 1))
    c_obs = int(np.clip(c_obs, 0, cols - 1))
    obs_z_total = elev[r_obs, c_obs] + h1

    radius_px = int((viewshed_radius_km * 1000) / 30)
    r_min = max(0, r_obs - radius_px)
    r_max = min(rows, r_obs + radius_px)
    c_min = max(0, c_obs - radius_px)
    c_max = min(cols, c_obs + radius_px)

    sub_elev = elev[r_min:r_max, c_min:c_max]
    sub_rows, sub_cols = sub_elev.shape
    obs_r_sub = r_obs - r_min
    obs_c_sub = c_obs - c_min

    # High-Density Polar Ray-Casting (1440 rays = 0.25 deg resolution)
    visibility_grid = np.full(sub_elev.shape, np.nan)
    angles = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    max_steps_ray = radius_px

    for theta in angles:
        max_slope = -np.inf
        for step in range(1, max_steps_ray):
            rr = int(round(obs_r_sub + step * np.sin(theta)))
            cc = int(round(obs_c_sub + step * np.cos(theta)))
            if rr < 0 or rr >= sub_rows or cc < 0 or cc >= sub_cols:
                break
            dist_m = step * 30.0
            if dist_m > viewshed_radius_km * 1000:
                break
            curv = (dist_m ** 2) / (2 * R_earth) if use_curvature else 0.0
            ground_z = sub_elev[rr, cc] - curv
            terrain_slope = (ground_z - obs_z_total) / dist_m
            target_z = ground_z + target_layer_alt
            target_slope = (target_z - obs_z_total) / dist_m

            if target_slope >= max_slope:
                visibility_grid[rr, cc] = 1.0  # Visible
            else:
                visibility_grid[rr, cc] = 0.0  # Blind Spot

            if terrain_slope > max_slope:
                max_slope = terrain_slope

    valid_cells = visibility_grid[~np.isnan(visibility_grid)]
    visible_pct = (np.sum(valid_cells == 1.0) / len(valid_cells) * 100) if len(valid_cells) > 0 else 0.0

    st.info(f"📊 **Radar Coverage Efficiency:** **{visible_pct:.1f}%** of the {viewshed_radius_km} km sector is visible (Green) | **{100 - visible_pct:.1f}%** is terrain-masked blind spot (Red).")

    fig_vs, ax_vs = plt.subplots(figsize=(9, 7), dpi=140)
    ax_vs.imshow(sub_elev, cmap="terrain", alpha=0.65)
    cmap_vs = plt.matplotlib.colors.ListedColormap(["#d32f2f", "#2e7d32"])
    ax_vs.imshow(visibility_grid, cmap=cmap_vs, alpha=0.55, vmin=0, vmax=1)
    radar_dot = ax_vs.scatter([obs_c_sub], [obs_r_sub], color="#1565c0", s=120, edgecolors="white", linewidth=1.5, label="Radar Station", zorder=5)

    visible_patch = mpatches.Patch(color="#2e7d32", alpha=0.65, label="Visible Sector (Clear LoS)")
    blind_patch = mpatches.Patch(color="#d32f2f", alpha=0.65, label="Blind Spot (Terrain Masked)")
    ax_vs.legend(handles=[radar_dot, visible_patch, blind_patch], loc="upper right", framealpha=0.9)

    ax_vs.set_title(f"360° Radar Viewshed Map ({viewshed_radius_km} km Radius) — High-Resolution Polar Scan", fontsize=11, fontweight="bold")
    ax_vs.axis("off")
    plt.tight_layout()
    st.pyplot(fig_vs)
