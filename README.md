Global 3D Terrain Line-of-Sight (LoS) and 360° Radar Viewshed Platform

A real-time geospatial engineering web application built in Python that supports Local High-Resolution DEMs, Custom GeoTIFF (.tif) Uploads, and Live Global Elevation API queries anywhere on Earth.
Live Interactive Web App: streamlit.app

Key Capabilities

1. Multi-Source Terrain Engine:
	• Default High-Res DEM: Uses 30m Copernicus DEM over Ankara (UTM Zone 36N) for high-density 1,440-ray polar viewshed analysis.
	• Custom GeoTIFF Uploader: Lets engineers upload any projected or WGS84 .tif DEM file for instant browser-based analysis.
	• Live Global Elevation API: Fetches real-time elevation profiles and 360° polar scans anywhere worldwide (e.g., Istanbul Bosphorus, Mount Ararat, Bavarian Alps) via Open-Meteo API.
2. 3D Elevation Cross-Section (LoS): Samples terrain along the 3D ray path with Earth curvature correction (Delta_h = d^2 / 2R) to detect terrain masking.
3. Interactive Satellite & Terrain Map: Visualizes observer/target locations and real-time clear/obstructed laser rays on OpenStreetMap and Esri Satellite layers.
4. 360° Radar Viewshed Coverage: Maps visible sectors (green), terrain-masked blind spots (red), and overall radar coverage efficiency (%).

Tech Stack

• Python 3 (Streamlit, Rasterio, GDAL, NumPy, Matplotlib, Folium, PyProj, Requests)
• QGIS 3.40 LTR
