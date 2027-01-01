import streamlit as st
import rasterio
import numpy as np
import matplotlib.pyplot as plt

st.set_page_config(page_title="3D Terrain Line-of-Sight (LoS) Analyzer", layout="wide")

st.title("🛰️ 3D Terrain Line-of-Sight (LoS) & Blind Spot Analysis Tool")
st.markdown(
    "Interactive geospatial engineering tool using **30m Copernicus DEM (Ankara, UTM Zone 36N)** "
    "to evaluate radar/sensor visibility, terrain masking, and Earth curvature effects."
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

st.sidebar.header("⚙️ Sensor & Target Parameters")

st.sidebar.subheader("1. Observer / Radar Station")
obs_x_pct = st.sidebar.slider("Observer Easting Position (%)", 5, 95, 20)
obs_y_pct = st.sidebar.slider("Observer Northing Position (%)", 5, 95, 55)
h1 = st.sidebar.slider("Radar Tower Height h1 (m)", 5, 200, 35)

st.sidebar.subheader("2. Target / UAV")
tgt_x_pct = st.sidebar.slider("Target Easting Position (%)", 5, 95, 80)
tgt_y_pct = st.sidebar.slider("Target Northing Position (%)", 5, 95, 45)
h2 = st.sidebar.slider("Target / UAV Altitude h2 (m)", 0, 1000, 80)

use_curvature = st.sidebar.checkbox("Apply Earth Curvature Correction (Δh ≈ d² / 2R)", value=True)

x1 = bounds.left + (bounds.right - bounds.left) * (obs_x_pct / 100.0)
y1 = bounds.bottom + (bounds.top - bounds.bottom) * (obs_y_pct / 100.0)
x2 = bounds.left + (bounds.right - bounds.left) * (tgt_x_pct / 100.0)
y2 = bounds.bottom + (bounds.top - bounds.bottom) * (tgt_y_pct / 100.0)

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

if use_curvature:
    R_earth = 6371000.0
    curvature_drop = (distances ** 2) / (2 * R_earth)
    effective_terrain_z = terrain_z - curvature_drop
else:
    effective_terrain_z = terrain_z.copy()

z_start = effective_terrain_z[0] + h1
z_end = effective_terrain_z[-1] + h2
los_z = np.linspace(z_start, z_end, num_steps)

blocked_mask = effective_terrain_z > los_z
is_blocked = bool(np.any(blocked_mask))

col1, col2, col3 = st.columns(3)
col1.metric("Line-of-Sight Distance", f"{total_dist / 1000:.2f} km")
col2.metric("Max Terrain Elevation", f"{np.max(terrain_z):.1f} m")
col3.metric("Visibility Status", "🔴 OBSTRUCTED (Blind Spot)" if is_blocked else "🟢 CLEAR LINE-OF-SIGHT")

fig, ax = plt.subplots(figsize=(12, 5), dpi=140)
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
