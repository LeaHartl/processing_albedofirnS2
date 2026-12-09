import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import matplotlib.colors as colors
import matplotlib.dates as mdates
from matplotlib.pyplot import cm
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib_scalebar.scalebar import ScaleBar
import calendar
# import os
import glob
import xarray as xr
from h3 import h3
from shapely.geometry import Polygon
import seaborn as sns
from matplotlib.gridspec import GridSpec
import rioxarray as rxr
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

# read era5 .nc files
def readERA(fn):
    file = fn
    ds = xr.open_dataset(file, engine="netcdf4")
    ds = ds.rename({'longitude': 'lon', 'latitude': 'lat'})
    return(ds)


def interpDS(df):
    # make interpolated version of the main data:
    full_index = pd.date_range(start=df.index.min(), end=df.index.max(), freq="D")
    df_int_x = df.reindex(full_index)
    df_int_x = df_int_x.loc[(df_int_x.index.month >= 5) & (df_int_x.index.month <= 11)]
    yrly = []
    for y in np.arange(2015, 2027):
        tmp = df_int_x.loc[df_int_x.index.year == y]
        tmp = tmp.interpolate(method="time", limit_area="inside")
        yrly.append(tmp)

    df_int = pd.concat(yrly)
    return(df_int)


# helper functions for the hex plots:
def lat_lng_to_h3(row):
    return h3.geo_to_h3(
        row.geometry.y, row.geometry.x, h3_level)

def add_geometry(row):
    points = h3.h3_to_geo_boundary(
    row['h3'], True)
    return Polygon(points)




# load shapefile of country borders for plotting:
countries = gpd.read_file('data/ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp')

# start prepping the hex plot
h3_level = 4  # "zoom level"


# load per-glacier timeseries .nc file
ds_TS = xr.open_dataset('data/main_files/perglacier_timeseries.nc')
# print as reality check
print(ds_TS)
# ---- #

# extract specified variables from DS
df_scf = ds_TS.snowcover_fraction.to_pandas()
df_alb = ds_TS.median_albedo.to_pandas()
df_dark1 = ds_TS.median_albedo_dark.to_pandas()
df_bright1 = ds_TS.median_albedo_bright.to_pandas()

# make daily timeseries by linearly interpolating between acquisitions
df_scf_int = interpDS(df_scf)
df_alb_int = interpDS(df_alb)
df_dark_int = interpDS(df_dark1)
df_bright_int = interpDS(df_bright1)

# prepare DF with relevant data:
for d in [df_scf_int, df_alb_int, df_dark_int, df_bright_int]:
    d.index.name = "date"
    d.columns.name = "gl_id"

# put all into one DF
df_all_int = pd.concat(
    {
        "snowcover_fraction": df_scf_int.stack(),
        "median_all": df_alb_int.stack(),
        "median_dark": df_dark_int.stack(),
        "median_bright": df_bright_int.stack()},
    axis=1
    ).reset_index()


# extra columns for sorting and grouping
df_all_int["year"] = df_all_int["date"].dt.year
df_all_int["month"] = df_all_int["date"].dt.month

# Exclude missing SCF values
valid = df_all_int.dropna(subset=["snowcover_fraction"])

# DF with lat, lon, basin info: 
df_info = pd.DataFrame({
    "lat": ds_TS.latitude.values,
    "lon": ds_TS.longitude.values,
    "basin": ds_TS.basin.values
    }, index=pd.Index(ds_TS.gl_id.values, name="gl_id"))



# merge with glacier meta data from the inventory
dfall_mrg = valid.merge(df_info, left_on='gl_id', right_on='gl_id')
# reality check print:
# print(dfall_mrg)




# main figure functions
# figure version that plots data from the DS without further calculations
def fig_map_regional(dfall, countries, what, cmap, norm, label, how):
    mns = np.arange(5, 11)

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)
    fig.subplots_adjust(hspace=0.02)
    # loop through years
    for j, y in enumerate(np.arange(2018, 2027)):
        df = dfall.loc[dfall['year'] == y]
        # loop through months
        for i, mn in enumerate(mns):
            df1 = df.loc[df['month'] == mn]
            gdf = gpd.GeoDataFrame(
                df1[[what]], geometry=gpd.points_from_xy(df1.lon, df1.lat))
            gdf['h3'] = gdf.apply(lat_lng_to_h3, axis=1)

            if how == 'mean':
                grouped_bf = gdf[['h3', what]].groupby('h3').mean().reset_index()
            if how == 'median':
                grouped_bf = gdf[['h3', what]].groupby('h3').median().reset_index()
            if how == 'sum':
                grouped_bf = gdf[['h3', what]].groupby('h3').sum().reset_index()
  
            grouped_bf['geometry'] = grouped_bf.apply(add_geometry, axis=1)
            grouped_bf['count'] = gdf[['h3', what]].groupby('h3').count().values
            grouped_bf = gpd.GeoDataFrame(grouped_bf, crs='EPSG:4326')

            im = grouped_bf.plot(column=what, ax=ax[j, i], cmap=cmap, norm=norm)

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")

            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")

    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        countries.boundary.plot(ax=a, color='k', linewidth=0.5)
        a.set_yticklabels([])
        a.set_xticklabels([])
        a.set_xticks([])
        a.set_yticks([])
        a.set_xlabel('')

    # deal with colorbar
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.8, 0.02])
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation='horizontal')
    cbar.set_label(label)

    # save to file
    fig.savefig('figs/mly_hexmap_'+what+'.png', dpi=200, bbox_inches='tight')



# version that plots solar radiative forcing derived from the albedo DS and era5:
def fig_map_forcing_regional(dfall, countries, what, cmap, norm, label, how):
    
    mns = np.arange(5, 11)
    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)#, subplot_kw={'projection': proj})
    fig.subplots_adjust(hspace=0.02)
   
    for j, y in enumerate(np.arange(2018, 2027)):
        df = dfall.loc[dfall['year']==y]
        # load annual era5 file: 
        fn = '/Users/leahartl/Desktop/WSS/era5/months/ssr_pp_'+str(y)+'.nc'
        dat = readERA(fn)

        for i, mn in enumerate(mns):
            # get monthly era data:
            dat1 = dat.where(
                dat.valid_time.dt.month == int(mn),
                drop=True
                )
            dat1['ssrd'] = dat1['ssrd'] / 86400

            df1 = df.loc[df['month'] == mn]
            gdf = gpd.GeoDataFrame(
                df1[[what]], geometry=gpd.points_from_xy(df1.lon, df1.lat))

            # Extract nearest grid-cell values for all points and add to gdf
            gdf["ssrd"] = dat1["ssrd"].sel(
                lat=xr.DataArray(gdf.geometry.y.to_numpy(), dims="points"),
                lon=xr.DataArray(gdf.geometry.x.to_numpy(), dims="points"),
                method="nearest"
                ).squeeze().values

            gdf["RF"] = gdf["ssrd"]*(1-gdf[what])

            gdf['h3'] = gdf.apply(lat_lng_to_h3, axis=1)

            if how == 'mean':
                grouped_bf = gdf[['h3', what, 'RF']].groupby('h3').mean().reset_index()
            if how == 'median':
                grouped_bf = gdf[['h3', what, 'RF']].groupby('h3').median().reset_index()
            if how == 'sum':
                grouped_bf = gdf[['h3', what, 'RF']].groupby('h3').sum().reset_index()
    
            grouped_bf['geometry'] = grouped_bf.apply(add_geometry, axis=1)
            grouped_bf = gpd.GeoDataFrame(grouped_bf, crs='EPSG:4326')

            im = grouped_bf.plot(column='RF', ax=ax[j, i], cmap=cmap, norm=norm)

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")

    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        countries.boundary.plot(ax=a, color='k', linewidth=0.5)
        a.set_yticklabels([])
        a.set_xticklabels([])
        a.set_xticks([])
        a.set_yticks([])
        a.set_xlabel('')

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.8, 0.02])
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation='horizontal')
    cbar.set_label(label)

    fig.savefig('figs/mly_hexmap_RF.png', dpi=200, bbox_inches='tight')


# version that plots solar radiative forcing derived from the albedo DS and era5 CONVERTED TO MELT
# and exports some statistics for the MELT values:
def fig_map_melt_regional(dfall, countries, what, cmap, norm, label, how):
    mns = np.arange(5, 11)

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)#, subplot_kw={'projection': proj})
    fig.subplots_adjust(hspace=0.02)
   
    dfdata = []
    for j, y in enumerate(np.arange(2018, 2027)):
        df = dfall.loc[dfall['year'] == y]
        # load annual era5 file: 
        fn = '/Users/leahartl/Desktop/WSS/era5/months/ssr_pp_'+str(y)+'.nc'
        dat = readERA(fn)

        for i, mn in enumerate(mns):
            # get monthly era data:
            dat1 = dat.where(
                dat.valid_time.dt.month == int(mn),
                drop=True
                )

            dat1['ssrd'] = dat1['ssrd'] / 86400

            df1 = df.loc[df['month'] == mn]
            # monthly mean albedo per glacier
            # df1 = df1[[what, 'gl_id', 'lon', 'lat', 'year', 'month', 'basin']].groupby('gl_id').mean()
            df1 = df1.groupby('gl_id').agg({what: 'mean', 'lon': 'first', 'lat': 'first', 'year': 'first', 'month': 'first', 'basin': 'first'})

            gdf = gpd.GeoDataFrame(
                df1, geometry=gpd.points_from_xy(df1.lon, df1.lat))

            # Extract nearest grid-cell values for all points and add to gdf
            gdf["ssrd"] = dat1["ssrd"].sel(
                lat=xr.DataArray(gdf.geometry.y.to_numpy(), dims="points"),
                lon=xr.DataArray(gdf.geometry.x.to_numpy(), dims="points"),
                method="nearest"
                ).squeeze().values

            gdf["RF"] = gdf["ssrd"]*(1-gdf[what])
            # https://tc.copernicus.org/articles/17/211/2023/:
            gdf["melt_m"] = (gdf["RF"]*24*60*60) / (333.55*1e3*999.84) 
            # in mm: 
            gdf["melt"] = gdf["melt_m"]*1000

            dfdata.append(gdf.drop(columns='geometry'))

            gdf['h3'] = gdf.apply(lat_lng_to_h3, axis=1)

            grouped_bf = gdf.groupby('h3').agg({what: how, 'melt': how, 'basin': 'first'}).reset_index()
    
            grouped_bf['geometry'] = grouped_bf.apply(add_geometry, axis=1)
            #grouped_bf['count'] = gdf[['h3', what, 'RF']].groupby('h3').count().values
            grouped_bf = gpd.GeoDataFrame(grouped_bf, crs='EPSG:4326')

            im = grouped_bf.plot(column='melt', ax=ax[j, i], cmap=cmap, norm=norm)

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")


    dfs = pd.concat(dfdata)
    dfs.to_csv('output/tables/melt_df.csv')

    corr = dfs[['melt', 'median_all', 'ssrd']].corr(method='pearson')
    X = dfs[['ssrd']]
    X2 = dfs[['median_all']]
    y = dfs['melt']
    model = LinearRegression().fit(X, y)
    model2 = LinearRegression().fit(X2, y)
    r2_ssr = model.score(X, y)
    r2_alb = model2.score(X2, y)

    print(corr)
    print(r2_ssr)
    print(r2_alb)


    grouped = dfs.groupby(['year', 'month', 'basin']).median(numeric_only=True).reset_index()
    all = dfs.groupby(['year', 'month']).median(numeric_only=True).reset_index()
    all['basin'] = 'all'
    both = pd.concat([grouped, all])
    print(both.tail(20))
    both.to_csv('output/tables/solardriven_melt_monthly_ALLbasins.csv')
    # condense for summary tables:
    pivot_melt = both[both['basin'] == 'all'].pivot(index='year', columns='month', values='melt')
    pivot_melt = pivot_melt.round(decimals=0).astype(int)
    pivot_melt.to_csv('output/tables/TableS11_solardriven_melt_monthly.csv')
    
    pivot_albedo = both[both['basin'] == 'all'].pivot(index='year', columns='month', values='median_all')
    pivot_albedo = pivot_albedo.round(decimals=2)
    pivot_albedo.to_csv('output/tables/TableS12_albedo_monthly.csv')
    print(pivot_melt)
    print(pivot_albedo)


    
    for a in ax.flatten():
        # a.set_ylim(bounds[1]-0.6, bounds[3]+0.9)
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        countries.boundary.plot(ax=a, color='k', linewidth=0.5)
        a.set_yticklabels([])
        a.set_xticklabels([])
        a.set_xticks([])
        a.set_yticks([])

        a.set_xlabel('')


    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.8, 0.02])
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation='horizontal')
    cbar.set_label(label)

    fig.savefig('figs/mly_hexmap_melt.png', dpi=200, bbox_inches='tight')


##### color settings to pass to the plotting functions, pick the right ones... 


boundsDark = np.arange(0.05, 0.45, 0.05)
boundsBright = np.arange(0.4, 1.0, 0.05)
boundsAll = np.arange(0.05, 0.95, 0.05)

boundsRF = np.arange(0.0, 220, 20)
boundsMelt = np.arange(0.0, 52, 2)

normalbedoDark = colors.BoundaryNorm(boundaries=boundsDark, ncolors=plt.cm.viridis.N)
normalbedoBright = colors.BoundaryNorm(boundaries=boundsBright, ncolors=plt.cm.viridis.N)
normalbedoAll = colors.BoundaryNorm(boundaries=boundsAll, ncolors=plt.cm.viridis.N)
normRF = colors.BoundaryNorm(boundaries=boundsRF, ncolors=plt.cm.plasma.N)
normMelt = colors.BoundaryNorm(boundaries=boundsMelt, ncolors=plt.cm.plasma.N)
normscf = colors.Normalize(vmin=0, vmax=1)

# fig_map_regional(dfall_mrg, countries, 'snowcover_fraction', 'cividis', normscf, 'Median snow cover fraction', 'median')
# fig_map_regional(dfall_mrg, countries, 'median_all', 'cividis', normalbedoAll, 'Median glacier albedo', 'median')
# fig_map_regional(dfall_mrg, countries, 'median_dark', 'bone', normalbedoDark, 'Median albedo bare ice areas', 'median')
# fig_map_regional(dfall_mrg, countries, 'median_bright', 'pink', normalbedoBright, 'Median albedo snow-covered areas', 'median')
# fig_map_forcing_regional(dfall_mrg, countries, 'median_all', 'plasma', normRF, 'Average solar radiative forcing (W/m$^2$)', 'median')
fig_map_melt_regional(dfall_mrg, countries, 'median_all', 'plasma', normMelt, 'Monthly average solar forcing expressed as melt rate [mm w.e. per day]', 'median')
#plt.show()


