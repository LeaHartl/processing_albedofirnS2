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

#####
# # load the files produced below and create an intersection file: 
# gdf_firn = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/oldfirn_class9_2026_4326.geojson')

# gdf_ice = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/oldICE_class9_2026_4326.geojson')

# gdf_all = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/All_2026_4326.geojson')


# # merge ice and firn: 
# gdf_mrg = pd.concat([gdf_firn, gdf_ice])
# gdf_mrg = gdf_mrg.dissolve()

# intersect = gdf_all.overlay(gdf_mrg, how='difference')
# intersect.to_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/intersect_2026_4326.geojson')
# stop
## load the files and print some info

# gdf_firn = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/oldfirn_class9_2026_4326.geojson')

# gdf_ice = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/oldICE_class9_2026_4326.geojson')

# gdf_int = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/intersect_2026_4326.geojson')
# gdf_all = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/All_2026_4326.geojson')

# print('firn area', gdf_firn.to_crs(epsg=32632).geometry.area.sum()*1e-6)
# print('ice area', gdf_ice.to_crs(epsg=32632).geometry.area.sum()*1e-6)
# print('transient area', gdf_int.to_crs(epsg=32632).geometry.area.sum()*1e-6)
# print('all area', gdf_all.to_crs(epsg=32632).geometry.area.sum()*1e-6)

# stop

# # merge ice and firn: 
# gdf_mrg = pd.concat([gdf_firn, gdf_ice])
# gdf_mrg = gdf_mrg.dissolve()

# intersect = gdf_all.overlay(gdf_mrg, how='difference')
# intersect.to_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/intersect_2026_4326.geojson')
# stop

#####
tr = '0.4'
# load the tifs with firn persistence for 2026
fls_oldfirn = glob.glob('/Users/leahartl/Desktop/WSS/snowcover_glaciers/persistence_local/persistence2026_'+tr+'*.tif')
# this for ice persistence - ADJUST OUTPUT FILE NAME
#fls_oldfirn = glob.glob('persistence_local_dark04/persistence2026_0.4*.tif')
df_oldfirn = pd.DataFrame(columns=['fn', 'gl_id'])
df_oldfirn['fn'] = fls_oldfirn
print(df_oldfirn)
df_oldfirn['gl_id'] = df_oldfirn['fn'].str.split('_').str[-1].str.strip('.tif').astype(int)

# dem = rxr.open_rasterio('/Users/leahartl/Desktop/WSS/snowcover_glaciers/Copernicus_DEM_GLO30_Alps_utm.tif')
get = df_oldfirn['gl_id'].sort_values().values


# polygonize old firn:
polygons_firn = []
polygons_all = []
for i, glnr in enumerate(get):#get):
    print(glnr)
    fls = df_oldfirn.loc[df_oldfirn['gl_id']==glnr]
    fl = fls.fn.values[0]
    da = rxr.open_rasterio(fl)#.squeeze()

    # Boolean mask for class 9
    mask = da.values >8 
    # # this for entire snow and ice area in 2026 - ADJUST OUTPUT FILE NAME
    # mask_all = da.values >=0 
    # this for entire SNOW area in 2026
    mask_all = da.values >=1 

    if not mask.any():
        continue

    # Polygonize only class-9 pixels
    geoms = shapes(
        mask.astype("uint8"),
        mask=mask,
        transform=da.rio.transform()
    )
    # print(da.rio.crs)

    if da.rio.crs == 'EPSG:4326':
    # if da.rio.crs == 'EPSG:32632':
        for geom, value in geoms:
            polygons_firn.append({
                "gl_id": glnr,
                "geometry": shape(geom)
            })

    # Polygonize all snow pixels
    geoms_all = shapes(
        mask_all.astype("uint8"),
        mask=mask_all,
        transform=da.rio.transform()
    )
    # print(da.rio.crs)

    if da.rio.crs == 'EPSG:4326':
    # if da.rio.crs == 'EPSG:32632':
        for geom, value in geoms_all:
            polygons_all.append({
                "gl_id": glnr,
                "geometry": shape(geom)
            })

    else: 
        print('NEW CRS!!')
        stop # quit the loop if crs is wrong

gdf_firn = gpd.GeoDataFrame(
    polygons_firn,
    geometry="geometry",
    )
gdf_all = gpd.GeoDataFrame(
    polygons_all,
    geometry="geometry",
    )

gdf_firn = gdf_firn.dissolve(by="gl_id")#.reset_index()
gdf_firn.set_crs(epsg=4326, inplace=True)
gdf_firn.to_file("output/oldfirn_class9_2026_4326_"+tr+"_.geojson")

gdf_all = gdf_all.dissolve(by="gl_id")#.reset_index()
gdf_all.set_crs(epsg=4326, inplace=True)
gdf_all.to_file("output/allsnow_2026_4326_"+tr+"_.geojson")

#gdf_1.to_file("out_ts/oldICE_class9_2026_4326.geojson")
#gdf_1.to_file("out_ts/All_2026_4326.geojson")

stop







# dfElevation = pd.DataFrame(index=df_oldfirn['gl_id'].values, columns=['min', 'mean', 'median', 'max'])

# # save per-glacier stats to csv: 
# for i, glnr in enumerate(get):#get):
#     fls = df_oldfirn.loc[df_oldfirn['gl_id']==glnr]
#     fl = fls.fn.values[0]
#     da = rxr.open_rasterio(fl)
#     print(glnr)
#     minx, miny, maxx, maxy = da.rio.bounds()

#     dem_subset = dem.rio.clip_box(
#         minx=minx,
#         miny=miny,
#         maxx=maxx,
#         maxy=maxy,
#         crs=da.rio.crs,
#     )

#     dem_aligned = dem_subset.rio.reproject_match(da)

#     # DEM values where class == 8
#     mask = da.values == 8
#     values = dem_aligned.values[mask]

#     # Remove NaN / inf DEM pixels
#     values = values[np.isfinite(values)]

#     if values.size > 0:
#         stats = (
#             values.size,
#             values.min(),
#             values.mean(),
#             np.median(values),
#             values.max(),
#         )
#     else:
#         stats = (
#             0,
#             np.nan,
#             np.nan,
#             np.nan,
#             np.nan,
#         )

#     rows.append((glnr, *stats))


# dfElevation = pd.DataFrame(
#     rows,
#     columns=["gl_id", "count", "min", "mean", "median", "max"]
#     ).set_index("gl_id")


# dfElevation.to_csv('out_ts/old_firn_elevation_2025.csv')
# print(dfElevation.sort_values(by='min'))



## this doesn't complete and ends with a "killed: 9" message.
## merge old firn rasters and sample DEM once:
# rasters = []

# for i, glnr in enumerate(get):
#     fls = df_oldfirn.loc[df_oldfirn['gl_id']==glnr]
#     fl = fls.fn.values[0]
#     da = rxr.open_rasterio(fl)
#     da8 = da.where(da == 8)
#     rasters.append(da8)

# merged_8 = merge_arrays(rasters)

# # Align DEM to merged class-8 raster
# dem_aligned = dem.rio.reproject_match(merged_8)

# # Extract DEM values where merged_8 is valid
# mask = np.isfinite(merged_8.values)
# values = dem_aligned.values[mask]

# # Keep only valid DEM values
# values = values[np.isfinite(values)]

# if values.size > 0:
#     stats = {
#         "count": values.size,
#         "min": values.min(),
#         "mean": values.mean(),
#         "median": np.median(values),
#         "max": values.max(),
#     }
# else:
#     stats = {
#         "count": 0,
#         "min": np.nan,
#         "mean": np.nan,
#         "median": np.nan,
#         "max": np.nan,
#     }

# dfMergedElevation = pd.DataFrame([stats])

# dfMergedElevation.to_csv(
#     "out_ts/ALLfirn_elevation_stats.csv",
#     index=False
# )


# stop

 



