import streamlit as st
import rasterio
from rasterio.io import MemoryFile
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import folium
from streamlit_folium import st_folium
from pyproj import Transformer
import requests
import time

st.set_page_config(page_title="3D Terrain LoS & 360° Viewshed Analyzer", layout="wide")

st.title("🛰️ Global 3D Terrain Line-of-Sight (LoS) & 360° Viewshed Platform")
st.markdown(
    "Real-time geospatial engineering platform supporting **Local High-Res DEM**, **Custom GeoTIFF Uploads**, "
    "and **Live Global Elevation API** queries anywhere on Earth."
)

# --- DATA SOURCE SELECTION ---
st.sidebar.header("📂 1. Terrain Data Source")
data_mode = st.sidebar.radio(
    "Select Elevation Source:",
    [
        "Default: Ankara 30m DEM",
        "Upload Custom GeoTIFF (.tif)",
        "Live Global API (Any Coordinates)"
    ]
)

R_earth = 6371000.0
use_curvature = st.sidebar.checkbox("Apply Earth Curvature Correction (Δh ≈ d² / 2R)", value=True)

# ==============================================================================
# MODE A & B: RASTER DEM MODE (DEFAULT ANKARA OR UPLOADED GEOTIFF)
# ==============================================================================
if data_mode in ["Default: Ankara 30m DEM", "Upload Custom GeoTIFF (.tif)"]:
    uploaded_file = None
    if data_mode == "Upload Custom GeoTIFF (.tif)":
        uploaded_file = st.sidebar.file_uploader("Upload a Projected or WGS84 DEM (.tif)", type=["tif", "tiff"])
        if uploaded_file is None:
            st.info("👈 Please upload a `.tif` / `.tiff` Digital Elevation Model file from the left sidebar to begin analysis.")
            st.stop()

    @st.cache_data
    def load_raster_data(file_bytes=None):
        if file_bytes is not None:
            with MemoryFile(file_bytes) as memfile:
                with memfile.open() as src:
                    elev = src.read(1).astype(float)
                    transform = src.transform
                    bounds = src.bounds
                    crs_str = src.crs.to_string() if src.crs else "EPSG:32636"
        else:
            with rasterio.open("sample_ankara_dem.tif") as src:
                elev = src.read(1).astype(float)
                transform = src.transform
                bounds = src.bounds
                crs_str = src.crs.to_string() if src.crs else "EPSG:32636"
        return elev, transform, bounds, crs_str

    elev, transform, bounds, crs_str = load_raster_data(uploaded_file.getvalue() if uploaded_file else None)
    rows, cols = elev.shape

    try:
        transformer_to_wgs84 = Transformer.from_crs(crs_str, "EPSG:4326", always_xy=True)
        is_geographic = Transformer.from_crs(crs_str, "EPSG:4326").source_crs.is_geographic
    except Exception:
        transformer_to_wgs84 = Transformer.from_crs("EPSG:32636", "EPSG:4326", always_xy=True)
        is_geographic = False

    st.sidebar.header("⚙️ 2. Sensor & Target Parameters")
    obs_x_pct = st.sidebar.slider("Observer Easting / Lon Position (%)", 10, 90, 35)
    obs_y_pct = st.sidebar.slider("Observer Northing / Lat Position (%)", 10, 90, 55)
    h1 = st.sidebar.slider("Radar Tower Height h1 (m)", 5, 250, 45)

    tgt_x_pct = st.sidebar.slider("Target Easting / Lon Position (%)", 10, 90, 75)
    tgt_y_pct = st.sidebar.slider("Target Northing / Lat Position (%)", 10, 90, 40)
    h2 = st.sidebar.slider("Target / UAV Altitude h2 (m)", 0, 1200, 120)

    st.sidebar.header("📡 3. 360° Viewshed Settings")
    viewshed_radius_km = st.sidebar.slider("Radar Coverage Radius (km)", 2, 15, 8)
    target_layer_alt = st.sidebar.slider("360° Target Flight Altitude AGL (m)", 10, 500, 100)

    x1 = bounds.left + (bounds.right - bounds.left) * (obs_x_pct / 100.0)
    y1 = bounds.bottom + (bounds.top - bounds.bottom) * (obs_y_pct / 100.0)
    x2 = bounds.left + (bounds.right - bounds.left) * (tgt_x_pct / 100.0)
    y2 = bounds.bottom + (bounds.top - bounds.bottom) * (tgt_y_pct / 100.0)

    lon1, lat1 = transformer_to_wgs84.transform(x1, y1)
    lon2, lat2 = transformer_to_wgs84.transform(x2, y2)

    if is_geographic:
        m_per_deg_lat = 111320.0
        m_per_deg_lon = 111320.0 * np.cos(np.radians((lat1 + lat2) / 2.0))
        total_dist = np.hypot((x2 - x1) * m_per_deg_lon, (y2 - y1) * m_per_deg_lat)
        pixel_size_m = abs(transform.a) * m_per_deg_lon
    else:
        total_dist = np.hypot(x2 - x1, y2 - y1)
        pixel_size_m = abs(transform.a)

    num_steps = max(int(total_dist // max(pixel_size_m, 30)), 15)
    xs = np.linspace(x1, x2, num_steps)
    ys = np.linspace(y1, y2, num_steps)
    distances = np.linspace(0, total_dist, num_steps)

    terrain_z = []
    for x, y in zip(xs, ys):
        r, c = rasterio.transform.rowcol(transform, x, y)
        r = int(np.clip(r, 0, rows - 1))
        c = int(np.clip(c, 0, cols - 1))
        terrain_z.append(elev[r, c])
    terrain_z = np.array(terrain_z)

    effective_terrain_z = terrain_z - ((distances ** 2) / (2 * R_earth)) if use_curvature else terrain_z.copy()
    z_start = effective_terrain_z[0] + h1
    z_end = effective_terrain_z[-1] + h2
    los_z = np.linspace(z_start, z_end, num_steps)

    blocked_mask = effective_terrain_z > los_z
    is_blocked = bool(np.any(blocked_mask))

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("LoS Distance", f"{total_dist / 1000:.2f} km")
    col2.metric("Radar Ground Elev.", f"{terrain_z[0]:.1f} m")
    col3.metric("Max Ridge Elev.", f"{np.max(terrain_z):.1f} m")
    col4.metric("LoS Status", "🔴 OBSTRUCTED" if is_blocked else "🟢 CLEAR")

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
        m = folium.Map(location=[(lat1 + lat2) / 2, (lon1 + lon2) / 2], zoom_start=11, tiles="OpenStreetMap")
        folium.TileLayer(
            tiles="https://arcgisonline.com" + "/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri",
            name="Esri Satellite Imagery"
        ).add_to(m)

        folium.Marker([lat1, lon1], popup=f"Radar (+{h1}m)", icon=folium.Icon(color="blue", icon="tower-broadcast", prefix="fa")).add_to(m)
        folium.Marker([lat2, lon2], popup=f"Target (+{h2}m)", icon=folium.Icon(color="orange", icon="plane", prefix="fa")).add_to(m)
        folium.PolyLine(
            [[lat1, lon1], [lat2, lon2]],
            color="red" if is_blocked else "green",
            weight=4,
            opacity=0.85
        ).add_to(m)
        folium.LayerControl().add_to(m)
        st_folium(m, width=1100, height=500, returned_objects=[])

    with tab3:
        r_obs, c_obs = rasterio.transform.rowcol(transform, x1, y1)
        r_obs = int(np.clip(r_obs, 0, rows - 1))
        c_obs = int(np.clip(c_obs, 0, cols - 1))
        obs_z_total = elev[r_obs, c_obs] + h1

        step_m = max(pixel_size_m, 10.0)
        radius_px = max(int((viewshed_radius_km * 1000) / step_m), 10)
        r_min, r_max = max(0, r_obs - radius_px), min(rows, r_obs + radius_px)
        c_min, c_max = max(0, c_obs - radius_px), min(cols, c_obs + radius_px)

        sub_elev = elev[r_min:r_max, c_min:c_max]
        sub_rows, sub_cols = sub_elev.shape
        obs_r_sub, obs_c_sub = r_obs - r_min, c_obs - c_min

        visibility_grid = np.full(sub_elev.shape, np.nan)
        angles = np.linspace(0, 2 * np.pi, 1440, endpoint=False)

        for theta in angles:
            max_slope = -np.inf
            for step in range(1, radius_px):
                rr = int(round(obs_r_sub + step * np.sin(theta)))
                cc = int(round(obs_c_sub + step * np.cos(theta)))
                if rr < 0 or rr >= sub_rows or cc < 0 or cc >= sub_cols:
                    break
                dist_m = step * step_m
                if dist_m > viewshed_radius_km * 1000:
                    break
                curv = (dist_m ** 2) / (2 * R_earth) if use_curvature else 0.0
                ground_z = sub_elev[rr, cc] - curv
                terrain_slope = (ground_z - obs_z_total) / dist_m
                target_slope = ((ground_z + target_layer_alt) - obs_z_total) / dist_m

                visibility_grid[rr, cc] = 1.0 if target_slope >= max_slope else 0.0
                if terrain_slope > max_slope:
                    max_slope = terrain_slope

        valid_cells = visibility_grid[~np.isnan(visibility_grid)]
        visible_pct = (np.sum(valid_cells == 1.0) / len(valid_cells) * 100) if len(valid_cells) > 0 else 0.0
        st.info(f"📊 **Radar Coverage Efficiency:** **{visible_pct:.1f}%** Visible (Green) | **{100 - visible_pct:.1f}%** Blind Spot (Red)")

        fig_vs, ax_vs = plt.subplots(figsize=(9, 7), dpi=140)
        ax_vs.imshow(sub_elev, cmap="terrain", alpha=0.65)
        cmap_vs = plt.matplotlib.colors.ListedColormap(["#d32f2f", "#2e7d32"])
        ax_vs.imshow(visibility_grid, cmap=cmap_vs, alpha=0.55, vmin=0, vmax=1)
        radar_dot = ax_vs.scatter([obs_c_sub], [obs_r_sub], color="#1565c0", s=120, edgecolors="white", linewidth=1.5, label="Radar Station", zorder=5)
        visible_patch = mpatches.Patch(color="#2e7d32", alpha=0.65, label="Visible Sector (Clear LoS)")
        blind_patch = mpatches.Patch(color="#d32f2f", alpha=0.65, label="Blind Spot (Terrain Masked)")
        ax_vs.legend(handles=[radar_dot, visible_patch, blind_patch], loc="upper right", framealpha=0.9)
        ax_vs.set_title(f"360° Radar Viewshed Map ({viewshed_radius_km} km Radius)", fontsize=11, fontweight="bold")
        ax_vs.axis("off")
        plt.tight_layout()
        st.pyplot(fig_vs)

# ==============================================================================
# MODE C: LIVE GLOBAL ELEVATION API (ANY COORDINATES WORLDWIDE + 360° VIEWSHED)
# ==============================================================================
else:
    st.sidebar.header("🌍 2. Global Coordinates (WGS84)")
    preset = st.sidebar.selectbox(
        "Quick Presets (or enter custom below):",
        [
            "Custom Coordinates",
            "Istanbul Bosphorus (Turkey)",
            "Mount Ararat / Ağrı Dağı (Turkey)",
            "Munich / Bavarian Alps (Germany)"
        ]
    )

    if preset == "Istanbul Bosphorus (Turkey)":
        def_lat1, def_lon1, def_lat2, def_lon2 = 41.0800, 29.0200, 41.1200, 29.1100
    elif preset == "Mount Ararat / Ağrı Dağı (Turkey)":
        def_lat1, def_lon1, def_lat2, def_lon2 = 39.6200, 44.2000, 39.7500, 44.3800
    elif preset == "Munich / Bavarian Alps (Germany)":
        def_lat1, def_lon1, def_lat2, def_lon2 = 47.4200, 10.9800, 47.5200, 11.1500
    else:
        def_lat1, def_lon1, def_lat2, def_lon2 = 39.9255, 32.8369, 39.9600, 33.0500

    lat1 = st.sidebar.number_input("Observer Latitude (° N)", value=def_lat1, format="%.5f")
    lon1 = st.sidebar.number_input("Observer Longitude (° E)", value=def_lon1, format="%.5f")
    h1 = st.sidebar.slider("Radar Tower Height h1 (m)", 5, 250, 50)

    lat2 = st.sidebar.number_input("Target Latitude (° N)", value=def_lat2, format="%.5f")
    lon2 = st.sidebar.number_input("Target Longitude (° E)", value=def_lon2, format="%.5f")
    h2 = st.sidebar.slider("Target / UAV Altitude h2 (m)", 0, 1500, 150)

    st.sidebar.header("📡 3. Global 360° Viewshed Settings")
    global_radius_km = st.sidebar.slider("Global Radar Radius (km)", 2, 15, 6)
    global_target_alt = st.sidebar.slider("Global Target Altitude AGL (m)", 10, 500, 100)

    @st.cache_data(ttl=3600)
    def fetch_elevations_batched(lat_list, lon_list, batch_size=95):
        all_elevs = []
        base_url = "https://api." + "open-meteo.com" + "/v1/elevation"
        for i in range(0, len(lat_list), batch_size):
            if i > 0:
                time.sleep(0.35)
            chunk_lats = lat_list[i:i + batch_size]
            chunk_lons = lon_list[i:i + batch_size]
            lat_str = ",".join([f"{x:.5f}" for x in chunk_lats])
            lon_str = ",".join([f"{x:.5f}" for x in chunk_lons])
            resp = requests.get(f"{base_url}?latitude={lat_str}&longitude={lon_str}", timeout=15)
            resp.raise_for_status()
            all_elevs.extend(resp.json()["elevation"])
        return np.array(all_elevs, dtype=float)

    with st.spinner("🌐 Fetching real-time global elevation data via Open-Meteo API..."):
        try:
            lats = np.linspace(lat1, lat2, 80)
            lons = np.linspace(lon1, lon2, 80)
            terrain_z = fetch_elevations_batched(lats, lons)
        except Exception as e:
            st.error(f"Live API request failed: {e}")
            st.stop()

    m_per_deg_lat = 111320.0
    m_per_deg_lon = 111320.0 * np.cos(np.radians((lat1 + lat2) / 2.0))
    total_dist = np.hypot((lon2 - lon1) * m_per_deg_lon, (lat2 - lat1) * m_per_deg_lat)
    distances = np.linspace(0, total_dist, len(terrain_z))

    effective_terrain_z = terrain_z - ((distances ** 2) / (2 * R_earth)) if use_curvature else terrain_z.copy()
    z_start = effective_terrain_z[0] + h1
    z_end = effective_terrain_z[-1] + h2
    los_z = np.linspace(z_start, z_end, len(terrain_z))

    blocked_mask = effective_terrain_z > los_z
    is_blocked = bool(np.any(blocked_mask))

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Global LoS Distance", f"{total_dist / 1000:.2f} km")
    col2.metric("Observer Ground Elev.", f"{terrain_z[0]:.1f} m")
    col3.metric("Max Terrain Peak", f"{np.max(terrain_z):.1f} m")
    col4.metric("Live LoS Status", "🔴 OBSTRUCTED" if is_blocked else "🟢 CLEAR")

    tab1, tab2, tab3 = st.tabs([
        "📈 Live 3D Elevation Cross-Section (LoS)",
        "🗺️ Live Global Satellite & Terrain Map",
        "📡 360° Global Radar Viewshed"
    ])

    with tab1:
        fig, ax = plt.subplots(figsize=(12, 4.8), dpi=140)
        dist_km = distances / 1000.0
        status_text = "OBSTRUCTED (BLIND SPOT DETECTED)" if is_blocked else "CLEAR LINE-OF-SIGHT"

        ax.fill_between(dist_km, effective_terrain_z, np.min(effective_terrain_z) - 40, color="#8d6e63", alpha=0.55, label="Live Global DEM Profile")
        ax.plot(dist_km, effective_terrain_z, color="#4e342e", linewidth=1.8)
        ax.plot(dist_km, los_z, linestyle="--", color="#d32f2f" if is_blocked else "#2e7d32", linewidth=2.2, label=f"Line of Sight - {status_text}")

        if is_blocked:
            ax.fill_between(dist_km, los_z, effective_terrain_z, where=blocked_mask, color="red", alpha=0.45, label="Terrain Masking (Blind Spot)")

        ax.scatter([0], [z_start], color="#1565c0", s=90, zorder=5, label=f"Observer (+{h1}m)")
        ax.scatter([dist_km[-1]], [z_end], color="#ff8f00", s=90, zorder=5, label=f"Target / UAV (+{h2}m)")

        ax.set_title(f"Real-Time Global 3D Line-of-Sight Profile | {status_text}", fontsize=12, fontweight="bold")
        ax.set_xlabel("Distance (km)")
        ax.set_ylabel("Elevation Above Sea Level (m)")
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend(loc="best")
        plt.tight_layout()
        st.pyplot(fig)

    with tab2:
        m = folium.Map(location=[(lat1 + lat2) / 2, (lon1 + lon2) / 2], zoom_start=11, tiles="OpenStreetMap")
        folium.TileLayer(
            tiles="https://arcgisonline.com" + "/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri",
            name="Esri Satellite Imagery"
        ).add_to(m)

        folium.Marker([lat1, lon1], popup=f"Observer (+{h1}m)", icon=folium.Icon(color="blue", icon="tower-broadcast", prefix="fa")).add_to(m)
        folium.Marker([lat2, lon2], popup=f"Target (+{h2}m)", icon=folium.Icon(color="orange", icon="plane", prefix="fa")).add_to(m)
        folium.PolyLine(
            [[lat1, lon1], [lat2, lon2]],
            color="red" if is_blocked else "green",
            weight=4,
            opacity=0.85
        ).add_to(m)
        folium.LayerControl().add_to(m)
        st_folium(m, width=1100, height=500, returned_objects=[])

    with tab3:
        st.markdown(f"Running **360° Polar Radar Scan (288 global elevation samples)** within **{global_radius_km} km** around `({lat1:.4f}° N, {lon1:.4f}° E)`.")
        n_rays = 24
        n_steps = 12
        angles_deg = np.linspace(0, 360, n_rays, endpoint=False)
        radii_m = np.linspace(global_radius_km * 1000.0 / n_steps, global_radius_km * 1000.0, n_steps)

        m_lat = 111320.0
        m_lon = 111320.0 * np.cos(np.radians(lat1))

        query_lats = [lat1]
        query_lons = [lon1]
        for ang in angles_deg:
            rad = np.radians(ang)
            for r_m in radii_m:
                d_north = r_m * np.sin(rad)
                d_east = r_m * np.cos(rad)
                query_lats.append(lat1 + d_north / m_lat)
                query_lons.append(lon1 + d_east / m_lon)

        with st.spinner("📡 Scanning 360° global elevation sectors (24 rays × 12 range rings)..."):
            try:
                polar_elevs = fetch_elevations_batched(query_lats, query_lons)
            except Exception as e:
                st.error(f"Global 360° scan failed: {e}")
                st.stop()

        obs_ground_z = polar_elevs[0]
        obs_total_z = obs_ground_z + h1
        ray_elevs = polar_elevs[1:].reshape((n_rays, n_steps))

        vis_matrix = np.zeros((n_rays, n_steps))
        for i in range(n_rays):
            max_slope = -np.inf
            for j in range(n_steps):
                d_m = radii_m[j]
                curv = (d_m ** 2) / (2 * R_earth) if use_curvature else 0.0
                g_z = ray_elevs[i, j] - curv
                t_slope = (g_z - obs_total_z) / d_m
                tgt_slope = ((g_z + global_target_alt) - obs_total_z) / d_m
                vis_matrix[i, j] = 1.0 if tgt_slope >= max_slope else 0.0
                if t_slope > max_slope:
                    max_slope = t_slope

        visible_pct = float(np.mean(vis_matrix) * 100.0)
        st.info(f"📊 **Global Radar Coverage Efficiency:** **{visible_pct:.1f}%** Visible (Green) | **{100 - visible_pct:.1f}%** Terrain Blind Spot (Red)")

        theta_edges = np.deg2rad(np.linspace(0, 360, n_rays + 1))
        r_edges = np.concatenate([[0], radii_m / 1000.0])
        THETA, R_GRID = np.meshgrid(theta_edges, r_edges, indexing="ij")

        fig_gvs, ax_gvs = plt.subplots(figsize=(8, 7), subplot_kw=dict(projection="polar"), dpi=140)
        cmap_vs = plt.matplotlib.colors.ListedColormap(["#d32f2f", "#2e7d32"])
        ax_gvs.pcolormesh(THETA, R_GRID, vis_matrix, cmap=cmap_vs, alpha=0.72, vmin=0, vmax=1)
        ax_gvs.set_theta_zero_location("E")
        ax_gvs.set_theta_direction(1)
        ax_gvs.set_rlabel_position(45)
        ax_gvs.grid(True, linestyle=":", color="black", alpha=0.35)

        radar_dot = ax_gvs.scatter([0], [0], color="#1565c0", s=110, edgecolors="white", linewidth=1.5, label="Radar Station", zorder=5)
        visible_patch = mpatches.Patch(color="#2e7d32", alpha=0.72, label="Visible Sector (Clear LoS)")
        blind_patch = mpatches.Patch(color="#d32f2f", alpha=0.72, label="Blind Spot (Terrain Masked)")
        ax_gvs.legend(handles=[radar_dot, visible_patch, blind_patch], loc="upper right", bbox_to_anchor=(1.22, 1.12))
        ax_gvs.set_title(f"Global 360° Polar Radar Viewshed ({global_radius_km} km Radius)", fontsize=11, fontweight="bold", pad=18)
        plt.tight_layout()
        st.pyplot(fig_gvs)
