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
# import os
# import glob
import xarray as xr
from h3 import h3
from shapely.geometry import Polygon
import seaborn as sns
from matplotlib.gridspec import GridSpec
import rioxarray as rxr



gi_c3s = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS.shp')

gi_dat = gi_c3s[['GLACIER_NR', 'AREA_KM2', 'ELEV_MED', 'LAT', 'LON', 'Country', 'BASIN']]

tr_main = '0.4'
tr_high = '0.35'
tr_low = '0.45'
ds_firn_main =xr.open_dataset('output/OUT_persistence_gte_'+tr_main+'_.nc')
ds_firn_low =xr.open_dataset('output/OUT_persistence_gte_'+tr_low+'_.nc')
ds_firn_high =xr.open_dataset('output/OUT_persistence_gte_'+tr_high+'_.nc')

print(ds_firn_main)

# ds_firn_main =xr.open_dataset('output/persistence_'+'0.4'+'.nc')
# print(ds_firn_main)




def statsFirn(ds_firn1, gi_c3s, tr):

    ds_firn = ds_firn1.fillna(0)

    # get total and basin wide snow area: 
    d_total = ds_firn.where(ds_firn.value >= 1, drop=True).sum(dim="gl_id")
    # dataframe with area per persistence count and year
    df_firn = d_total['area_m2'].to_pandas()
    # to km2
    df_firn = df_firn*1e-6

    # prepare dataframe with total and basin wide snow areas (persistence >=1)
    df_firn_basins = pd.DataFrame(columns=['total'])
    df_firn_basins['total'] = df_firn.sum(axis=1)

    for b in np.unique(ds_firn.basin.values):
        d_tot = ds_firn.where((ds_firn.basin == b) & (ds_firn.value >= 1), drop=True).sum(dim="gl_id")
        df_firn_basins[b] = d_tot['area_m2'].sum(dim="value").values*1e-6

    ratios_percent = 100*df_firn.div(df_firn_basins['total'], axis=0)

    ratios_percent_gt1 = ratios_percent.drop(columns=[1]).sum(axis=1)
    ratios_percent_gte5 = ratios_percent.drop(columns=[1, 2, 3, 4]).sum(axis=1)
    ratios_percent_gte9 = df_firn.loc[2026, 9]/df_firn.loc[2026, :].sum()

    print('percentage per category', ratios_percent.round(decimals=1))
    print('percentage c>1', ratios_percent_gt1.round(decimals=1))
    print('percentage c>=5', ratios_percent_gte5.round(decimals=1))
    print('percentage c=9', ratios_percent_gte9.round(decimals=1))
    
    if tr == '0.4':
        prefx = 'TableS4_'
        df_firn_basins = df_firn_basins.rename(columns=({'total': 'Minimum snow-covered area (km2), all basins, tr:0.4'}))
    if tr == '0.35':
        prefx = 'TableS5_'
        df_firn_basins = df_firn_basins.rename(columns=({'total': 'Minimum snow-covered area (km2), all basins, tr:0.35'}))
    if tr == '0.45':
        prefx = 'TableS6_'
        df_firn_basins = df_firn_basins.rename(columns=({'total': 'Minimum snow-covered area (km2), all basins, tr:0.45'}))
    
    df_firn_basins.round(decimals=2).to_csv('output/tables/'+prefx+'snowcover_basins_'+tr+'.csv')
    
    
    


    return(df_firn, df_firn_basins)


def makefigure_old(df_firn, gi_c3s, tr):
    # prepare figure: 
    cmap = plt.get_cmap("cool_r", 9) #cool
    clrs = [cmap(i) for i in range(cmap.N)]

    # load oldest firn shapefiles for 2026
    gdf_main = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing/output/oldfirn_class9_2026_4326_0.4_.geojson')
    gdf_lowestimate = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing/output/oldfirn_class9_2026_4326_0.45_.geojson')
    gdf_highestimate = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing/output/oldfirn_class9_2026_4326_0.35_.geojson')
    
    gdf_main = gdf_main.to_crs(epsg=32632)
    gdf_main['area_km'] = gdf_main.geometry.area*1e-6
    gdf_main = gdf_main.merge(gi_c3s[['GLACIER_NR', 'Country', 'LAT', 'LON', 'ELEV_MED', 'BASIN']], left_on='gl_id', right_on='GLACIER_NR')

    gdf_main = gdf_main.sort_values(by='area_km', ascending=True)
    # reality check:
    print(gdf_main['area_km'].sum())
    print(df_firn.loc[2026, 9])
    
    print('largest 20 by old firn area', gdf_main.head(20))
    print('gl w old firn area gt 0.1', gdf_main.loc[gdf_main['area_km']>0.1])
    print('gl w old firn area gt 1, sum of firn ar', gdf_main.loc[gdf_main['area_km']>1, 'area_km'].sum())
    print(gdf_main.shape)
    print('group by basin', gdf_main[['area_km', 'BASIN']].groupby('BASIN').sum())


    # fig, ax = plt.subplots(1, 1, figsize=(10, 6))
    fig = plt.figure(figsize=(12, 8), constrained_layout=True)

    # gs = GridSpec(4, 5, figure=fig)
    gs = GridSpec(
    4, 5,
    figure=fig,
    # width_ratios=[1, 1, 2, 1, 1]
    width_ratios=[1.2, 1, 2, 1, 1],
    height_ratios=[1.2, 1, 1.4, 1]
    )

    axsc = fig.add_subplot(gs[:2, 0:2])
    axMap = fig.add_subplot(gs[:2, 2:])

    axElev = fig.add_subplot(gs[2:, :2])
    ax0 = fig.add_subplot(gs[2:, 2:])

    # One color per class
    levels = np.arange(0.5, 9, 1)      # 0.5, 1.5, ..., 8.5

    print(df_firn)
    for i, c in enumerate(df_firn.columns):
        if c == 1:
            width=0.8
        if c>2:
            width = 0.6
        else: 
            width = 0.7
        ax0.bar(df_firn.index, df_firn.loc[:, c:].sum(axis=1), color=clrs[i], label=c, width=width)


    ax0.legend(loc='lower left', ncols=4, bbox_to_anchor=(0, -.3), title="Persistence counts")
    ax0.set_ylabel('Snow-covered area [km$^2$]', fontsize=12)
    ax0.tick_params(axis='both', labelsize=12)


    boundsAll = gi_c3s.to_crs(4326).total_bounds
    countries = gpd.read_file('/Users/leahartl/Desktop/WSS/ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp')
    axMap.set_ylim(boundsAll[1]-0.6, boundsAll[3]+0.9)
    axMap.set_xlim(boundsAll[0]-0.9, boundsAll[2]+0.9)
    countries.boundary.plot(ax=axMap, color='k')

    bins = [0, 1, 2, 5, 10, np.inf]
    sizes = [20, 40, 80, 200, 600]

    s = np.array(sizes)[np.digitize(gdf_main['area_km'].values, bins) - 1]

    axMap.scatter(gdf_main.LON, gdf_main.LAT, s=s, color=clrs[8], edgecolors='k')
    axMap.set_xlabel('Longitude [°]', fontsize=12)
    axMap.set_ylabel('Latitude [°]', fontsize=12)
    axMap.tick_params(axis='both', labelsize=12)
    axMap.set_ylim(44.1, 47.9)
    axMap.set_xlim(5.9, 13.9)

    axsc.scatter(gdf_main['area_km'].values, gdf_main['ELEV_MED'].values, s=s, color=clrs[7], edgecolors='k')#sum7_25.area_km*5

    # make elevation plot
    # load firn elevation hyspometry: 
    df_hist_firn = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/2026oldfirnelevation_histogram_20m.csv")
    df_hist_firn['ar_m2'] = df_hist_firn['count']*30*30

    # load small glacier hyspometry: 
    df_small = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/glaciers<05elevation_histogram_20m.csv")
    df_small['ar_m2'] = df_small['count']*30*30

    # load large glacier hyspometry: 
    df_large = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/glaciers>=05elevation_histogram_20m.csv")
    df_large['ar_m2'] = df_large['count']*30*30


    df_All = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/2026allelevation_histogram_20m.csv")
    df_All['ar_m2'] = df_All['count']*30*30

    df_Ice = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/2026peristenticeelevation_histogram_20m.csv")
    df_Ice['ar_m2'] = df_Ice['count']*30*30

    df_Int = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/2026intersectelevation_histogram_20m.csv")
    df_Int['ar_m2'] = df_Int['count']*30*30

    # f, ax = plt.subplots()
    # ax1 = ax.twiny()
    axElev.plot(df_hist_firn['ar_m2']*1e-6, df_hist_firn['elev_min'], color='skyblue', label='persisent firn (2018-2026)')
    #axElev.plot(df_Int['ar_m2']*1e-6, df_Int['elev_min'], color='grey', label='persisent ice (2018-2026)')
    #axElev.plot(df_Ice['ar_m2']*1e-6, df_Ice['elev_min'], color='grey', linestyle='--', label='transient snowcover (2018-2026)')
    
    axElev.plot(df_All['ar_m2']*1e-6, df_All['elev_min'], color='k', label='All detected, 2026')
    axElev.plot(df_large['ar_m2']*1e-6, df_large['elev_min'], color='k', linewidth='0.5',label='Paul et al, 2020')
    # axElev.
    # axElev.plot(df_small['ar_m2']*1e-6, df_small['elev_min'], color='grey', label='glaciers < 0.5 km$^2$', linewidth=0.5)
    # ax1.plot(100*hyps.sum(axis=1)*1e-6/ total, hyps.index, color='r')

    df_hist_firn['prc'] = 100*df_hist_firn['ar_m2']/df_hist_firn['ar_m2'].sum()
    print(df_hist_firn)
    print(df_hist_firn.max())
    print(df_hist_firn.sum())



    axElev.legend()
    axElev.tick_params(axis='both', labelsize=12)
    axElev.grid('both')

    axElev.set_xlabel('Area [km$^2$]', fontsize=12)
    axElev.set_ylabel('Elevation [m a.s.l.]', fontsize=12)
    axsc.set_xlim(-0.01, 67)
    

    axsc.set_xlabel('Persistent firn area 2018-2026 [km$^2$]', fontsize=12)
    axsc.set_ylabel('Median glacier elevation [m a.s.l.]', fontsize=12)
    axsc.set_xlim(-0.01, 14.8)
    axsc.grid('both')
    axsc.tick_params(axis='both', labelsize=12)

    legend_labels = [
    "0–1",
    "1–2",
    "2–5",
    "5–10",
    ">10"
    ]

    handles = [
        axsc.scatter([], [], s=size, color=clrs[7], edgecolors='k')
        for size in sizes
    ]

    axsc.legend(handles,legend_labels,scatterpoints=1,loc="lower right",
                frameon=True, ncols=2, bbox_to_anchor=(0.8, 0),
                facecolor="lightgrey",)#title="Persistent firn area 2018-2025",

    ax0.annotate('d', (2017.5, 700), fontsize=12,
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    axsc.annotate('a', (0.5, 3760), fontsize=12,
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    axMap.annotate('b', xy=(0.04, 0.92), fontsize=12, xycoords='axes fraction',
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    axElev.annotate('c', xy=(0.06, 0.92), fontsize=12, xycoords='axes fraction',
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    
    # axGl.annotate('d', xy=(0.94, 0.92), fontsize=12, xycoords='axes fraction',
    #     bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    # axAl.annotate('e', xy=(0.04, 0.92), fontsize=12, xycoords='axes fraction',
    #     bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    plt.show()
    fig.savefig('figs/oldest_firn_2026'+tr+'.png', bbox_inches='tight', dpi=200)

    plt.show()

def makefigure(df_firn_main, df_firn_low, df_firn_high, gi_c3s):
    # prepare figure: 
    # cmap = plt.get_cmap("cool_r", 9) #cool
    # clrs = [cmap(i) for i in range(cmap.N)]

    # load oldest firn shapefiles for 2026
    gdf_main = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing_albedofirnS2/output/oldfirn_class9_2026_4326_0.4_.geojson')
    # gdf_lowestimate = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing/output/oldfirn_class9_2026_4326_0.45_.geojson')
    # gdf_highestimate = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/processing/output/oldfirn_class9_2026_4326_0.35_.geojson')
    
    gdf_main = gdf_main.to_crs(epsg=32632)
    gdf_main['area_km'] = gdf_main.geometry.area*1e-6
    gdf_main = gdf_main.merge(gi_c3s[['GLACIER_NR', 'Country', 'LAT', 'LON', 'ELEV_MED', 'BASIN']], left_on='gl_id', right_on='GLACIER_NR')

    gdf_main = gdf_main.sort_values(by='area_km', ascending=True)
    # reality check:
    print(gdf_main['area_km'].sum())
    print(df_firn_main.loc[2026, 9])
    
    print('largest 20 by old firn area', gdf_main.head(20))
    print('gl w old firn area gt 0.1', gdf_main.loc[gdf_main['area_km']>0.1])
    print('gl w old firn area gt 1, sum of firn ar', gdf_main.loc[gdf_main['area_km']>1, 'area_km'].sum())
    print(gdf_main.shape)
    print('group by basin', gdf_main[['area_km', 'BASIN']].groupby('BASIN').sum())


    # fig, ax = plt.subplots(1, 1, figsize=(10, 6))
    fig = plt.figure(figsize=(12, 8), constrained_layout=True)

    # gs = GridSpec(4, 5, figure=fig)
    gs = GridSpec(
    4, 5,
    figure=fig,
    # width_ratios=[1, 1, 2, 1, 1]
    width_ratios=[1.2, 1, 2, 1, 1],
    height_ratios=[1.2, 1, 1.4, 1]
    )

    # axsc = fig.add_subplot(gs[:2, 0:2])
    axMap = fig.add_subplot(gs[2:, 2:])
    axElev = fig.add_subplot(gs[2:, 0:2])
    axbar = fig.add_subplot(gs[:2, 0:])

    # One color per class
    levels = np.arange(0.5, 9, 1)      # 0.5, 1.5, ..., 8.5

    print(df_firn_main)
    print(df_firn_low)
    print(df_firn_high)
    # stop
    # for i, c in enumerate(df_firn.columns):
    #     if c == 1:
    #         width=0.8
    #     if c>2:
    #         width = 0.6
    #     else: 
    #         width = 0.7
    #     axbar.bar(df_firn.index, df_firn.loc[:, c:].sum(axis=1), color=clrs[i], label=c, width=width)

    y_totalsnow = df_firn_main.loc[:, 1:].sum(axis=1)
    err_totalsnow = [y_totalsnow - df_firn_low.loc[:, 1:].sum(axis=1), df_firn_high.loc[:, 1:].sum(axis=1) - y_totalsnow]

    y_firn = df_firn_main.loc[:, 2:].sum(axis=1)
    err_firn = [y_firn - df_firn_low.loc[:, 2:].sum(axis=1), df_firn_high.loc[:, 2:].sum(axis=1) - y_firn]


    axbar.bar(df_firn_main.index, y_totalsnow, yerr=err_totalsnow, capsize=5, ecolor='black', color='skyblue', label='snow-covered area, total', width=0.8)
    axbar.bar(df_firn_main.index, y_firn, yerr=err_firn, capsize=3, ecolor='black', color='steelblue', label='multi-year firn (c>1)', width=0.6)

    axbar.legend(loc='upper left', ncols=2, bbox_to_anchor=(0.5, 0.94))# title="Persistence counts")
    axbar.set_ylabel('Snow-covered area [km$^2$]', fontsize=12)
    axbar.tick_params(axis='both', labelsize=12)


    boundsAll = gi_c3s.to_crs(4326).total_bounds
    countries = gpd.read_file('data/ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp')
    axMap.set_ylim(boundsAll[1]-0.6, boundsAll[3]+0.9)
    axMap.set_xlim(boundsAll[0]-0.9, boundsAll[2]+0.9)
    countries.boundary.plot(ax=axMap, color='k')

    bins = [0, 1, 2, 5, 10, np.inf]
    sizes = [20, 40, 80, 200, 600]

    s = np.array(sizes)[np.digitize(gdf_main['area_km'].values, bins) - 1]

    axMap.scatter(gdf_main.LON, gdf_main.LAT, s=s, color='steelblue', edgecolors='k', alpha=0.6)
    axMap.set_xlabel('Longitude [°]', fontsize=12)
    axMap.set_ylabel('Latitude [°]', fontsize=12)
    axMap.tick_params(axis='both', labelsize=12)
    axMap.set_ylim(44.1, 47.9)
    axMap.set_xlim(5.9, 13.9)

    #axsc.scatter(gdf_main['area_km'].values, gdf_main['ELEV_MED'].values, s=s, color=clrs[7], edgecolors='k')#sum7_25.area_km*5
    def loadhist(fileprefix):
        hist_main = pd.read_csv("output/2026main_"+fileprefix+"_histogram_20m.csv")
        hist_low = pd.read_csv("output/2026low_"+fileprefix+"_histogram_20m.csv")
        hist_high = pd.read_csv("output/2026high_"+fileprefix+"_histogram_20m.csv")

        # get an area value using the grid size of the DEM (30m)
        for hist in [hist_main, hist_low, hist_high]:
            hist['ar_m2'] = hist['count']*30*30

        hist_for_plot1 = hist_high.merge(hist_low, left_on='elev_min', right_on='elev_min', how='outer', suffixes=['_high', '_low'])
        hist_for_plot = hist_for_plot1.merge(hist_main, left_on='elev_min', right_on='elev_min', how='outer')
        return(hist_for_plot)

    # load firn elevation hyspometry for the main file and the high and low estimates
    firn_forplot = loadhist('firnelev')

    # load all snow elevation hyspometry for the main file and the high and low estimates
    allsnow_forplot = loadhist('all')

    # load small glacier hyspometry - Pauletal Inventory:
    df_small = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/glaciers<05elevation_histogram_20m.csv")
    df_small['ar_m2'] = df_small['count']*30*30

    # load large glacier hyspometry - Pauletal Inventory: 
    df_large = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/glaciers>=05elevation_histogram_20m.csv")
    df_large['ar_m2'] = df_large['count']*30*30

    # load hyps. of all detected snow and ice in 2026:
    df_All = pd.read_csv("/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/2026allelevation_histogram_20m.csv")
    df_All['ar_m2'] = df_All['count']*30*30

    # make elevation plot:
    axElev.plot(firn_forplot['ar_m2']*1e-6, firn_forplot['elev_min'], color='steelblue', label='persisent multi-year firn')
    axElev.fill_betweenx(firn_forplot['elev_min'], firn_forplot['ar_m2_low']*1e-6, firn_forplot['ar_m2_high']*1e-6, alpha=0.6,color='steelblue', label='high and low range')

    # axElev.plot(allsnow_forplot['ar_m2']*1e-6, allsnow_forplot['elev_min'], color='skyblue', label='total snow cover (2026)')
    # axElev.fill_betweenx(allsnow_forplot['elev_min'], allsnow_forplot['ar_m2_low']*1e-6, allsnow_forplot['ar_m2_high']*1e-6, alpha=0.4, color='skyblue', label='high and low range')

    axElev.plot(df_All['ar_m2']*1e-6, df_All['elev_min'], color='k', label='detected glacier area 2026')
    # axElev.plot(df_large['ar_m2']*1e-6, df_large['elev_min'], color='k', linewidth='0.5',label='Paul et al, 2020')
    # axElev.plot(df_small['ar_m2']*1e-6, df_small['elev_min'], color='grey', label='glaciers < 0.5 km$^2$', linewidth=0.5)
    # ax1.plot(100*hyps.sum(axis=1)*1e-6/ total, hyps.index, color='r')

    firn_forplot['prc'] = 100*firn_forplot['ar_m2']/firn_forplot['ar_m2'].sum()
    print(firn_forplot)
    print(firn_forplot.max())
    print(firn_forplot.sum())



    axElev.legend()
    axElev.tick_params(axis='both', labelsize=12)
    axElev.grid('both')

    axElev.set_xlabel('Area [km$^2$]', fontsize=12)
    axElev.set_ylabel('Elevation [m a.s.l.]', fontsize=12)
    #axsc.set_xlim(-0.01, 67)
    

    legend_labels = [
    "<1 km$^2$",
    "1–2 km$^2$",
    "2–5 km$^2$",
    "5–10 km$^2$",
    ">=10 km$^2$"
    ]

    handles = [
        axMap.scatter([], [], s=size, color='steelblue', edgecolors='k')
        for size in sizes
    ]

    axMap.legend(handles,legend_labels,scatterpoints=1,loc="lower right",
                labelspacing=1.2,    # More vertical space between entries
                frameon=True, ncols=2, bbox_to_anchor=(0.8, 0),
                facecolor="lightgrey",title="Persistent multi-year firn per glacier")

    axbar.annotate('a', (2017.5, 600), fontsize=12,
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    # axsc.annotate('a', (0.5, 3760), fontsize=12,
    #     bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    axMap.annotate('c', xy=(0.04, 0.92), fontsize=12, xycoords='axes fraction',
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    axElev.annotate('b', xy=(0.06, 0.92), fontsize=12, xycoords='axes fraction',
        bbox=dict(boxstyle="square,pad=0.1",fc="lightgrey", ec="grey", lw=1))
    
    plt.show()
    fig.savefig('figs/oldest_firn_2026_v2.png', bbox_inches='tight', dpi=200)



df_firn_main, df_b_main = statsFirn(ds_firn_main, gi_c3s, '0.4')

df_firn_low, df_b_low = statsFirn(ds_firn_low, gi_c3s, '0.45')
df_firn_high, df_b_high = statsFirn(ds_firn_high, gi_c3s, '0.35')
print(df_firn_high)
print(df_firn_low)
print(df_firn_main)


def getOldest(df, col):
    nonzero = df.where(df.ne(0))
    new_df = pd.DataFrame({
        'year': nonzero.apply(pd.Series.first_valid_index),
        col: nonzero.bfill().iloc[0]
    })
    new_df.index = new_df['year']
    new_df = new_df.drop(columns=['year'])
    return new_df

df_firn_main_oldest = getOldest(df_firn_main, 'main (0.4)')
df_firn_high_oldest = getOldest(df_firn_high, 'high (0.35)')
df_firn_low_oldest = getOldest(df_firn_low, 'low (0.45)')

df_oldest = pd.concat([df_firn_main_oldest, df_firn_high_oldest, df_firn_low_oldest], axis=1)
df_oldest['dif_h'] = df_oldest['main (0.4)'] - df_oldest['high (0.35)']
df_oldest['dif_l'] = df_oldest['main (0.4)'] - df_oldest['low (0.45)']

df_oldest['dif_h_perc'] = 100*df_oldest['dif_h'] /df_oldest['main (0.4)']
df_oldest['dif_l_perc'] = 100*df_oldest['dif_l'] /df_oldest['main (0.4)']

df_oldest.loc[df_oldest.index>=2022, ['main (0.4)', 'low (0.45)', 'high (0.35)']].round(decimals=2).to_csv('output/tables/TableS7_oldest_firn_22_26_thresholds.csv')


# tr_difference = df_b_main[['total']].copy() 
# tr_difference.columns= ['main']
# tr_difference['high'] = df_b_high[['total']].copy() 
# tr_difference['low'] = df_b_low[['total']].copy() 
# print(tr_difference)
# tr_difference['dif_h'] = tr_difference['main'] - tr_difference['high']
# tr_difference['dif_l'] = tr_difference['main'] - tr_difference['low']

# tr_difference['dif_h_perc'] = 100*tr_difference['dif_h'] /tr_difference['main']
# tr_difference['dif_l_perc'] = 100*tr_difference['dif_l'] /tr_difference['main']
# print(tr_difference)
# print(tr_difference.mean())


makefigure(df_firn_main, df_firn_low, df_firn_high, gi_c3s)

plt.show()



