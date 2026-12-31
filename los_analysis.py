import os
import numpy as np
import matplotlib.pyplot as plt
from osgeo import gdal
from qgis.core import QgsProject

# 1. QGIS'te acik olan ankara_dem_utm36n katmaninin gercek dosya yolunu otomatik al
layer = QgsProject.instance().mapLayersByName("ankara_dem_utm36n")[0]
dem_path = layer.source()
project_dir = os.path.dirname(dem_path)

# 2. 3B Arazi Verisini (DEM) Oku
ds = gdal.Open(dem_path)
band = ds.GetRasterBand(1)
elevation_array = band.ReadAsArray()
gt = ds.GetGeoTransform()

cols, rows = ds.RasterXSize, ds.RasterYSize
x_min = gt[0]
y_max = gt[3]
pixel_w = gt[1]
pixel_h = gt[5]

# Ornek Senaryo: Bati tepesinden Dogu tepesine gorus hatti
x1 = x_min + (cols * 0.25) * pixel_w
y1 = y_max + (rows * 0.55) * pixel_h
h1 = 35.0  # Radar kulesi yerden yuksekligi (35 metre)

x2 = x_min + (cols * 0.75) * pixel_w
y2 = y_max + (rows * 0.45) * pixel_h
h2 = 550.0  # Hedef IHA yerden yuksekligi (80 metre)

# 3. Iki nokta arasini 30 metrede bir ara noktalara bol
total_dist = np.hypot(x2 - x1, y2 - y1)
num_steps = int(total_dist // 30)
xs = np.linspace(x1, x2, num_steps)
ys = np.linspace(y1, y2, num_steps)
distances = np.linspace(0, total_dist, num_steps)

# 4. Her ara noktanin altindaki gercek arazi yuksekligini DEM'den oku
terrain_z = []
for x, y in zip(xs, ys):
    px = int((x - gt[0]) / gt[1])
    py = int((y - gt[3]) / gt[5])
    px = np.clip(px, 0, cols - 1)
    py = np.clip(py, 0, rows - 1)
    terrain_z.append(float(elevation_array[py, px]))
terrain_z = np.array(terrain_z)

# 5. Dunya Egriligi Duzeltmesi (Delta h = d^2 / 2R, R = 6371000 m)
R_earth = 6371000.0
curvature_drop = (distances ** 2) / (2 * R_earth)
effective_terrain_z = terrain_z - curvature_drop

# 6. Radar tepesinden Hedef tepesine giden duz gorus isini yuksekligi
z_start = effective_terrain_z[0] + h1
z_end = effective_terrain_z[-1] + h2
los_z = np.linspace(z_start, z_end, num_steps)

# 7. Engel (Kor Nokta) Kontrolu
blocked_mask = effective_terrain_z > los_z
is_blocked = np.any(blocked_mask)
status_text = "GORUS ENGELLENDI (KOR NOKTA VAR)" if is_blocked else "GORUS ACIK (ENGEL YOK)"

print(f"Kullanilan DEM Dosyasi: {dem_path}")
print(f"Toplam Mesafe: {total_dist/1000:.2f} km")
print(f"Analiz Sonucu: {status_text}")

# 8. Profesyonel Muhendislik Kesit Grafigi Ciz ve Kaydet
plt.figure(figsize=(12, 5.5), dpi=150)
dist_km = distances / 1000.0

plt.fill_between(dist_km, effective_terrain_z, np.min(effective_terrain_z) - 50, color="#8d6e63", alpha=0.55, label="3B Arazi Kesiti (DEM + Dunya Egriligi)")
plt.plot(dist_km, effective_terrain_z, color="#4e342e", linewidth=1.8)

line_color = "#d32f2f" if is_blocked else "#2e7d32"
plt.plot(dist_km, los_z, linestyle="--", color=line_color, linewidth=2.2, label=f"Gorus Hatti (LoS) - {status_text}")

if is_blocked:
    plt.fill_between(dist_km, los_z, effective_terrain_z, where=blocked_mask, color="red", alpha=0.45, label="Engellenen Bolge (Kor Nokta)")

plt.scatter([0], [z_start], color="#1565c0", s=90, zorder=5, label=f"Radar Kulesi (+{h1:.0f}m)")
plt.scatter([dist_km[-1]], [z_end], color="#ff8f00", s=90, zorder=5, label=f"Hedef / IHA (+{h2:.0f}m)")

plt.title(f"3B Arazi Uzerinden Otomatik Gorus Hatti Analizi (Ankara UTM 36N)\nSonuc: {status_text} | Mesafe: {total_dist/1000:.2f} km", fontsize=12, fontweight="bold")
plt.xlabel("Mesafe (km)", fontsize=10)
plt.ylabel("Deniz Seviyesinden Yukseklik (m)", fontsize=10)
plt.grid(True, linestyle=":", alpha=0.6)
plt.legend(loc="best", fontsize=9)
plt.tight_layout()

output_png = os.path.join(project_dir, "ankara_los_result.png")
plt.savefig(output_png)
plt.close()
print(f"Grafik kaydedildi: {output_png}")
