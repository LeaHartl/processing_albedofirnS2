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
tr = '0.35'
# load the tifs with firn persistence (1 nc file per glacier containing persistence counts for all years)
fls_oldfirn = glob.glob('output/pers/persistence_'+tr+'*.nc')
df_oldfirn = pd.DataFrame(columns=['fn', 'gl_id'])
df_oldfirn['fn'] = fls_oldfirn
print(df_oldfirn)
df_oldfirn['gl_id'] = df_oldfirn['fn'].str.split('_').str[-1].str.strip('.nc').astype(int)

get = df_oldfirn['gl_id'].sort_values().values


# polygonize firn:
yrs = np.arange(2018, 2027)
for j in yrs:
    polygons_firn = []
    for i, glnr in enumerate(get):#get):
        print(glnr)

        fl = 'output/pers/persistence_'+str(tr)+'_'+str(glnr)+'.nc'
        with xr.open_dataarray(fl, decode_coords="all") as ds:
            da = ds.sel(year=j).squeeze().transpose("y", "x")

            if da.rio.crs != "EPSG:4326":
                raise ValueError(f"Unexpected CRS: {da.rio.crs}")

            arr = da.values
            mask = np.isin(arr, np.arange(1, 10))

            for geom, value in shapes(
                np.where(mask, arr, 0).astype("uint8"),
                mask=mask,
                transform=da.rio.transform()
            ):
                polygons_firn.append({
                    "gl_id": glnr,
                    "persistence_count": int(value),
                    "geometry": shape(geom)
                })

    gdf_firn = gpd.GeoDataFrame(
                polygons_firn,
                geometry="geometry",
                )
    gdf_firn["year"] = int(j)

    gdf_firn = gdf_firn.dissolve(by=["gl_id", "persistence_count"],as_index=False)#.reset_index()
    gdf_firn.set_crs(epsg=4326, inplace=True)
    gdf_firn.to_file("output/snow_persistenceclasses_"+str(j)+"_4326_"+tr+".geojson")


