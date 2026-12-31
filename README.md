# 3D-Terrain-Line-of-Sight-Analysis
Automated 3D Terrain Line-of-Sight (LoS) and Blind Spot Analysis tool built in Python using Digital Elevation Models (DEM) and Earth curvature correction.
🛰️ 3D Terrain Line-of-Sight (LoS) & Blind Spot Analysis Tool

An automated geospatial engineering tool developed in Python to evaluate Line-of-Sight (LoS) visibility and detect terrain-induced blind spots between an observer (radar tower, communication antenna, or electro-optical sensor) and a target (UAV/aircraft) using 30m Copernicus Digital Elevation Model (DEM) data.

🎯 Engineering & Defense Applications

• Radar & Sensor Placement: Identifying terrain masking and blind spots for air defense radars, border surveillance cameras, and UAV ground control stations.
• Tactical & Simulation Modeling: Computing real-time terrain occlusion between units across metric coordinate systems.

📐 Geomatics & Geodetic Methodology

1. Metric Coordinate Projection: Transforms geographic coordinates (WGS84 - EPSG:4326) into a metric planar projection (WGS 84 / UTM Zone 36N - EPSG:32636) for accurate distance and slope calculations.
2. Terrain Profile Sampling: Interpolates sampling points every 30 meters along the 3D ray path and extracts ground elevation (\(Z_{\text{terrain}}\)) directly from the GeoTIFF DEM raster.
3. Earth Curvature Correction: Accounts for planetary curvature over long distances using:
\(\Delta h\approx \frac{d^{2}}{2R}\quad (R=6,371,000\text{\ m})\)
4. Occlusion Detection: Compares the effective terrain elevation against the linear ray elevation (\(Z_{\text{ray}}\)) incorporating observer tower height (h₁) and target altitude (h₂).

📊 Sample Results (Ankara, Türkiye — 35.39 km Profile)


1. Obstructed Line-of-Sight (Blind Spot Detected)


2. Clear Line-of-Sight (Target Above Terrain Masking)


🛠️ Tech Stack

• Python 3 (GDAL / osgeo, NumPy, Matplotlib, PyQGIS)
• QGIS 3.40 LTR (DEM acquisition, CRS reprojection, and cross-section validation)
