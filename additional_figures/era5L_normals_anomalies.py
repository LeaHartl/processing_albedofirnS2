import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.cm as cm
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.patheffects as path_effects
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.colors as mcolors
import xarray as xr
import calendar



class MidpointNormalize(mcolors.Normalize):
    def __init__(self, vmin=None, vmax=None, midpoint=None, clip=False):
        self.midpoint = midpoint
        mcolors.Normalize.__init__(self, vmin, vmax, clip)

    def __call__(self, value, clip=None):
        v_ext = np.max( [ np.abs(self.vmin), np.abs(self.vmax) ] )
        x, y = [-v_ext, self.midpoint, v_ext], [0, 0.5, 1]
        return np.ma.masked_array(np.interp(value, x, y))



# load shapefile of country border for plots:
countries = gpd.read_file('data/ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp')

## LOAD ERA5 LAND DATA. THESE FILES MUST EXIST FOR THE PLOTTING FUNCTIONS TO WORK!
## DATA DOWNLOADED VIA ERA5 API
#set file path to the nc file with the normals
datafn = 'download_19912020_2.nc'

#set file path to the folder with the monthly ERA5 data
folderMonth = 'months/'


# read .nc files
def readERA(fn):
    file = fn
    ds = xr.open_dataset(file, engine="netcdf4")
    ds = ds.rename({'longitude':'lon', 'latitude':'lat'})
    return(ds)


def makenormals(datafn, mn, yr):
    # ERA data, read file for normals
    data = readERA(datafn)

    # Select month
    data_month = data.where(
        data.valid_time.dt.month == int(mn),
        drop=True
    )

    print(data_month)
    # Calculate monthly climatological means
    ds_avgT = data_month["t2m"].mean(dim="valid_time")
    ds_avgP = data_month["tp"].mean(dim="valid_time")

    #seconds_in_month = data_month.valid_time.dt.days_in_month * 24 * 60 * 60
    data_month["ssrd"] = data_month["ssrd"] /  86400 # divide by seconds in day!
    ds_avgSSRD = data_month["ssrd"].mean(dim="valid_time")


    # read nc file for the year
    mnthYr_accum = readERA('months/ssr_pp_'+yr+'.nc')
    mnthYr_temp = readERA('months/temp_'+yr+'.nc')

    print(yr, mn)
    data_month_cur_acc = mnthYr_accum.where(
        mnthYr_accum.valid_time.dt.month == int(mn),
        drop=True
    )

    data_month_cur_T = mnthYr_temp.where(
        mnthYr_temp.valid_time.dt.month == int(mn),
        drop=True
    )


    # J/m2 to W/m2:
    data_month_cur_acc['ssrd'] = data_month_cur_acc['ssrd'] / 86400#seconds_in_month


    avT_curmnth = data_month_cur_T["t2m"]#.mean(dim="valid_time")
    avP_curmnth = data_month_cur_acc["tp"]#.mean(dim="valid_time")
    avSSRD_curmnth = data_month_cur_acc["ssrd"]#.mean(dim="valid_time")
    # ds_avtP_curmnth = mnthYr.tp.sel(valid_time=data['valid_time.month'] == int(mn)).mean(dim='valid_time')


    #subtract normal from ERA monthly temp.
    T_an = avT_curmnth - ds_avgT.squeeze()
    ssrd_an = avSSRD_curmnth - ds_avgSSRD.squeeze()
    P_an_prc = 100 * avP_curmnth / ds_avgP.squeeze()

    #print(avT_curmnth)
    return(T_an, P_an_prc, ssrd_an)


def monthlySubplotsTemp(datafn, countries):

    norm = MidpointNormalize(midpoint=0)
    cmap = 'RdBu_r'

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)#, subplot_kw={'projection': proj})
    #ax = ax.flatten()
    fig.subplots_adjust(hspace=0.02)

    mns = ['05', '06', '07', '08', '09', '10']

    param1 = 'tmp'

    for j, y in enumerate(np.arange(2018, 2027)):
        for i, mn in enumerate(mns):
            T_an, P_an_prc, ssrd = makenormals(datafn, mn, str(y))
            dat = T_an.squeeze()

            levels = np.arange(-5, 5.2, 0.2)

            im = dat.plot.contourf(cmap=cmap,levels=levels,
                      ax=ax[j, i],
                      add_colorbar=False)

            countries.boundary.plot(ax=ax[j, i], color='k')

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")
    
    #ax[-1].set_axis_off()
    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        a.set_yticklabels([])
        a.set_xticklabels([])
        a.set_xticks([])
        a.set_yticks([])
        a.set_xlabel('')

    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.78, 0.02])
    cbar = fig.colorbar(im, cax=cbar_ax, orientation='horizontal')
    cbar.set_label('Monthly temperature anomaly in °C (reference period: 1991-2020)')

    fig.savefig('temp_anom_era5land.png', bbox_inches='tight', dpi=200)


def monthlySubplotsPrcp(datafn, countries):

    norm = MidpointNormalize(midpoint=0)
    cmap = 'PRGn'

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)#, subplot_kw={'projection': proj})
    #ax = ax.flatten()
    fig.subplots_adjust(hspace=0.02)
   
    mns = ['05', '06', '07', '08', '09', '10']

    param1 = 'prcp'
    levels = np.arange(0, 205, 5)
    for j, y in enumerate(np.arange(2018, 2027)):
        for i, mn in enumerate(mns):

            T_an, P_an_prc, ssrd = makenormals(datafn, mn, str(y))
            dat = P_an_prc.squeeze()

                #levels = np.arange(0, 200, 20)

            im = dat.plot.contourf(cmap=cmap,levels=levels,
                      ax=ax[j, i],
                      add_colorbar=False)

            countries.boundary.plot(ax=ax[j, i], color='k')


            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")
    
    #ax[-1].set_axis_off()
    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        a.set_yticklabels([])
        a.set_xticklabels([])
        #a.set_ylabel([''])
        a.set_xlabel('')

    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.78, 0.02])
    cbar = fig.colorbar(im, cax=cbar_ax, orientation='horizontal')
    cbar.set_label('Monthly precipitation anomaly in % (reference period: 1991-2020)')

    fig.savefig('test_precp_anom_era5land.png', bbox_inches='tight', dpi=200)


def monthlySubplotsSolar_absolute(datafn, countries):

    cmap = 'plasma'

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)
    #ax = ax.flatten()
    fig.subplots_adjust(hspace=0.02)

    mns = ['05', '06', '07', '08', '09', '10']

    # param1 = 'tmp'
    levels = np.arange(0, 300, 20)

    for j, y in enumerate(np.arange(2018, 2027)):
        fn = 'months/ssr_pp_'+str(y)+'.nc'
        dat = readERA(fn)

        #dat = dat.ssrd.squeeze()

        for i, mn in enumerate(mns):
            dat1 = dat.where(
                dat.valid_time.dt.month == int(mn),
                drop=True
                )
            # print(dat1)
            #seconds_in_month = dat1.valid_time.dt.days_in_month * 24 * 60 * 60

            # J/m2 to W/m2:
            dat1['ssrd'] = dat1['ssrd'] / 86400# seconds_in_day
            

            im = dat1.ssrd.squeeze().plot.contourf(cmap=cmap, levels=levels,
                      ax=ax[j, i],
                      add_colorbar=False)

            countries.boundary.plot(ax=ax[j, i], color='k')

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")
    
    #ax[-1].set_axis_off()
    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        a.set_yticklabels([])
        a.set_xticklabels([])
        a.set_xticks([])
        a.set_yticks([])
        a.set_xlabel('')

    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.78, 0.02])
    cbar = fig.colorbar(im, cax=cbar_ax, orientation='horizontal')
    cbar.set_label('Monthly average incoming solar radiation (W/m$^2$)')

    fig.savefig('SSRD_wm2_era5land.png', bbox_inches='tight', dpi=200)


def monthlySubplotsSolar(datafn, countries):

    norm = MidpointNormalize(midpoint=0)
    cmap = 'twilight_shifted'

    fig, ax = plt.subplots(9, 6, figsize=(10, 8), sharex=True, sharey=True)
    fig.subplots_adjust(hspace=0.02)
   
    mns = ['05', '06', '07', '08', '09', '10']
    levels = np.arange(-50, 55, 5)

    param1 = 'ssr'
    #levels = np.arange(-60, 205, 5)
    for j, y in enumerate(np.arange(2018, 2027)):
        for i, mn in enumerate(mns):

            T_an, P_an_prc, ssrd_an = makenormals(datafn, mn, str(y))
            dat = ssrd_an.squeeze()

            im = dat.plot.contourf(cmap=cmap, levels=levels,
                      ax=ax[j, i],
                      add_colorbar=False)

            countries.boundary.plot(ax=ax[j, i], color='k')

            if j == 0:
                ax[0, i].set_title(calendar.month_name[int(mn)])

            else:
                ax[j, i].set_title("")
        
            if i == 0:
                ax[j, 0].set_ylabel(y)
            else:
                ax[j, i].set_ylabel("")
    
    #ax[-1].set_axis_off()
    for a in ax.flatten():
        a.set_ylim(44, 48)
        a.set_xlim(5, 14)
        a.set_yticklabels([])
        a.set_xticklabels([])
        #a.set_ylabel([''])
        a.set_xlabel('')

    fig.subplots_adjust(bottom=0.15)
    cbar_ax = fig.add_axes([0.12, 0.1, 0.78, 0.02])
    cbar = fig.colorbar(im, cax=cbar_ax, orientation='horizontal')
    cbar.set_label('Monthly SSRD anomaly in W/m$^2$ (reference period: 1991-2020)')
    plt.show()

    fig.savefig('ssrd_anom_era5land.png', bbox_inches='tight', dpi=200)


# call the plotting functions for different parameters:
# temp anomalies:
monthlySubplotsTemp(datafn, countries)
# precip anomalies:
monthlySubplotsPrcp(datafn, countries)
# SSRD absolute (W/m2)
monthlySubplotsSolar_absolute(datafn, countries)
# SSRD anomalies(W/m2)
monthlySubplotsSolar(datafn, countries)


plt.show()


