import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
import os
import glob
import rioxarray as rxr
import xarray as xr


def getSnow_local(fls, glnr, tr, tiffs, tifyr):
    arrays = []
    arrays_bright = []

    for f, y in zip(fls.fn.values, fls.yr.values):
        # open the correct tif for the glnr and year
        da = rxr.open_rasterio(f)
        da = da.assign_coords(year=y)

        # select albedo band
        albedo_idx = da.attrs["long_name"].index("liangAlbedo")
        albedo = da.isel(band=albedo_idx)

        # make a "bright" band
        br = xr.where(
            albedo.isnull(),
            float("nan"),
            (albedo >= tr).astype(float)
            )

        # Assign the next band number and append
        new_band = da.band.max().item() + 1
        br = br.expand_dims(band=[new_band])

        da_new = xr.concat([da, br], dim="band")
        # append
        arrays.append(da_new)

    # combine into a ds:
    ds = xr.concat(arrays, dim="year").to_dataset(name="value")

    # subset the rgb bands (not needed here, left over from plotting experiments)
    rgb = ds["value"].sel(band=[1, 2, 3])
    # subset the bright band
    bright = ds["value"].isel(band=-1)

    # create the cumulative band, reset to 0 if not bright by multiplying with the binary band
    arrays_cumulative = []
    for i, y in enumerate(bright.year):
        da2 = bright.isel(year=slice(0, i + 1)).sum(dim="year") * bright.isel(year=i)
        arrays_cumulative.append(da2)

    # combine to dataset
    ds_cm = xr.concat(arrays_cumulative, dim='year').to_dataset(name=str(glnr))
    ds_masked = ds_cm.where(ds_cm != 0)
    
    if tiffs == 'yes':
        # save year (hardcoded) year to file
        ds_cm.sel(year=tifyr).rio.to_raster('/Users/leahartl/Desktop/WSS/snowcover_glaciers/persistence_local/persistence'+str(tifyr)+'_'+str(tr)+'_local_'+str(glnr)+'.tif', driver="GTiff")
    
    # uncomment to export .nc files
    # ds_cm = ds_cm.rio.set_spatial_dims(x_dim="x", y_dim="y")
    # ds_cm = ds_cm.rio.write_crs("EPSG:4326")
    # ds_cm = ds_cm.rio.write_transform(
    # ds_cm.rio.transform(recalc=True)
    # )
    # ds_cm = ds_cm.rio.write_coordinate_system()
    #ds_cm.to_netcdf('output/pers/persistence_'+str(tr)+'_'+str(glnr)+'.nc')

    # Reproject to utm to get area values
    da_utm = ds_masked.rio.reproject(
            "EPSG:32632",
            #resampling=Resampling.nearest,
            resolution=10
        )
    # extract pixel size
    dx, dy = da_utm.rio.resolution()
    pixel_area_m2 = abs(dx * dy)

    da = da_utm[str(glnr)]
    #categories = np.unique(da.values)
    categories = np.arange(1, 10)
    categories = categories[~np.isnan(categories)]

    counts = xr.concat(
        [(da == c).sum(dim=("x", "y")) for c in categories],
        dim=xr.IndexVariable("value", categories)
    )

    ds_counts = xr.Dataset({
        "count": counts.transpose("year", "value"),
        "area_m2": counts.transpose("year", "value") * pixel_area_m2
        })
    ds_counts = ds_counts.expand_dims(gl_id=[str(glnr)])
    
    return (ds_counts)




# ----------------------- SET PARAMETERS -------------------------------------#

# inventory file:
gi_c3s = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS.shp')
gi_dat = gi_c3s[['GLACIER_NR', 'AREA_KM2', 'ELEV_MED', 'LAT', 'LON', 'Country', 'BASIN']]

# check downloaded mincomps (masked), get DF of the files
fls_mincomp = glob.glob('/Users/leahartl/Desktop/WSS/snowcover_glaciers/min_comps_annual/*.tif')
df_mincomp = pd.DataFrame(columns=['fn', 'gl_id'])
df_mincomp['fn'] = fls_mincomp
df_mincomp['gl_id'] = df_mincomp['fn'].str.split('_').str[-1].str.strip('.tif').astype(int)
df_mincomp['yr'] = df_mincomp['fn'].str.split('_').str[-2].astype(int)
df_mincomp = df_mincomp.sort_values(by=['gl_id', 'yr'])

# merge with inventory data:
mrg = df_mincomp.merge(gi_dat, left_on='gl_id', right_on='GLACIER_NR', how='inner')
mrg = mrg.loc[mrg['AREA_KM2'] >= 0.5]
print(mrg)

get = mrg['gl_id'].unique()

# Adjust threshold value here:
tr = 0.4
ds_list = []
for i, glnr in enumerate(get):
    fls = mrg.loc[mrg['gl_id']==glnr]
    # check if file present for all years
    if len(fls) < 9:
        print(glnr, 'year missing - no min comp file')
        continue

    else:
        ds = getSnow_local(fls, glnr, tr, 'no', 2026) # set "yes" to generate tiffs, set year of tiff
        ds_list.append(ds)

ds_all = xr.concat(
    ds_list,
    dim="gl_id",
    join="outer"
    )


print(ds_all)



# Convert glacier IDs to strings in both datasets
mrg["gl_id"] = mrg["gl_id"].astype(str)

# Match metadata to glacier IDs in ds_all
metadata = (
    mrg.drop_duplicates(subset="gl_id")
       .set_index("gl_id")
       .reindex(ds_all.gl_id.values.astype(str))
)

#elevations = metadata["ELEV_MED"].to_numpy()
basins = metadata["BASIN"].to_numpy()



# print(elevations)
print(basins)

#ds_all = ds_all.assign_coords(elevation=("gl_id", elevations))
ds_all = ds_all.assign_coords(basin=("gl_id", basins))
# ds = ds.assign_coords(longitude=("gl_id", mrg.LON))
#     ds = ds.assign_coords(latitude=("gl_id", mrg.LAT))
#     ds = ds.assign_coords(area_km=("gl_id", mrg.AREA_KM2))
#     ds = ds.assign_coords(basin=("gl_id", mrg.Basin))
ds_all = ds_all.drop_vars(["band", "spatial_ref"])

print(ds_all)

ds_all.to_netcdf('data/main_files/firnpersistence_gte_'+str(tr)+'.nc')



