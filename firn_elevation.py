import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
import os
import glob
import xarray as xr
import rioxarray as rxr
from rioxarray.merge import merge_arrays

from rasterio.features import shapes
from shapely.geometry import shape



def getHistogram(gdf, suffix):
    gdf = gdf.dissolve()
    # load the DEM
    dem = rxr.open_rasterio('data/Copernicus_DEM_GLO30_Alps_utm.tif')

    # Reproject dissolved geometry to DEM CRS
    gdf_dem = gdf.to_crs(dem.rio.crs)

    # Clip DEM with all geometry
    dem_clip = dem.rio.clip(
        gdf_dem.geometry,
        gdf_dem.crs,
        drop=True
    )

    # Extract valid DEM pixels
    values = dem_clip.values
    values = values[np.isfinite(values)]

    # Calculate statistics
    if values.size > 0:
        stats = {
            "count": values.size,
            "min": values.min(),
            "mean": values.mean(),
            "median": np.median(values),
            "max": values.max(),
            "std": values.std(),
        }
    else:
        stats = {
            "count": 0,
            "min": np.nan,
            "mean": np.nan,
            "median": np.nan,
            "max": np.nan,
            "std": np.nan,
        }


    # Valid elevation values from clipped DEM
    values = dem_clip.values
    values = values[np.isfinite(values)]

    # 20 m elevation bands
    bins = np.arange(np.floor(values.min() / 20) * 20,np.ceil(values.max() / 20) * 20 + 20, 20)

    # reality check plot
    # plt.figure(figsize=(10, 5))
    # plt.hist(values, bins=bins)

    # plt.xlabel("Elevation (m)")
    # plt.ylabel("Pixel count")
    # plt.title("Elevation distribution")
    # plt.show()

    counts, edges = np.histogram(values, bins=bins)

    df_hist = pd.DataFrame({
        "elev_min": edges[:-1],
        "elev_max": edges[1:],
        "count": counts
    })
    df_hist.to_csv("output/"+suffix+"_histogram_20m.csv", index=False)


gdf_firn_main = gpd.read_file('output/oldfirn_class9_2026_4326_0.4_.geojson')
gdf_firn_lowestimate = gpd.read_file('output/oldfirn_class9_2026_4326_0.45_.geojson')
gdf_firn_highestimate = gpd.read_file('output/oldfirn_class9_2026_4326_0.35_.geojson')

gdf_all_main = gpd.read_file('output/allsnow_2026_4326_0.4_.geojson')
gdf_all_lowestimate = gpd.read_file('output/allsnow_2026_4326_0.45_.geojson')
gdf_all_highestimate = gpd.read_file('output/allsnow_2026_4326_0.35_.geojson')


for label, gdf in zip(['2026main_all', '2026low_all', '2026high_all'], [gdf_all_main, gdf_all_lowestimate, gdf_all_highestimate]):
    gdf = gdf.to_crs(epsg=32632)
    gdf['area_km'] = gdf.geometry.area*1e-6
    firnsum = gdf['area_km'].sum()
    print('sum:', firnsum)
    getHistogram(gdf, label)


