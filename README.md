# 3D Terrain Line-of-Sight (LoS) and Blind Spot Analysis Tool

An automated geospatial engineering tool developed in **Python** to evaluate Line-of-Sight (LoS) visibility and detect terrain-induced blind spots between an observer (radar tower, communication antenna, or electro-optical sensor) and a target (UAV/aircraft) using **30m Copernicus Digital Elevation Model (DEM)** data.

## Engineering and Defense Applications
- **Radar and Sensor Placement:** Identifying terrain masking and blind spots for air defense radars, border surveillance cameras, and UAV ground control stations.
- **Tactical and Simulation Modeling:** Computing real-time terrain occlusion between units across metric coordinate systems.

## Geomatics and Geodetic Methodology
1. **Metric Coordinate Projection:** Transforms geographic coordinates (`WGS84 - EPSG:4326`) into a metric planar projection (`WGS 84 / UTM Zone 36N - EPSG:32636`) for accurate distance and slope calculations.
2. **Terrain Profile Sampling:** Interpolates sampling points every `30 meters` along the 3D ray path and extracts ground elevation (`Z_terrain`) directly from the GeoTIFF DEM raster.
3. **Earth Curvature Correction:** Accounts for planetary curvature over long distances using `Delta_h = d^2 / (2 * R)` where `R = 6,371,000 m`.
4. **Occlusion Detection:** Compares the effective terrain elevation against the linear ray elevation (`Z_ray`) incorporating observer tower height (`h1`) and target altitude (`h2`).

## Sample Results (Ankara, Turkiye - 35.39 km Profile)

### 1. Obstructed Line-of-Sight (Blind Spot Detected)
![Obstructed LoS](output_blocked.png)

### 2. Clear Line-of-Sight (Target Above Terrain Masking)
![Clear LoS](output_clear.png)

## Tech Stack
- **Python 3** (`GDAL / osgeo`, `NumPy`, `Matplotlib`, `PyQGIS`)
- **QGIS 3.40 LTR** (DEM acquisition, CRS reprojection, and cross-section validation)
