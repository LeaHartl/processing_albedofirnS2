import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import xarray as xr


# contains subroutines to make:
# tables with metrics related to albedo and snow cover data
# time series figure with subplots for each year


# load netcdf file produced in "makeNetcdf"
ds_TS = xr.open_dataset('data/main_files/perglacier_timeseries.nc')
print(ds_TS)

# function to apply linear interpolation to the S2 observations to create daily timeseries
# requires dataframe created from the xr dataset for the desired variable
def interpDS(df):
    # make interpolated version:
    full_index = pd.date_range(start=df.index.min(), end=df.index.max(), freq="D")
    df_int_x = df.reindex(full_index)
    df_int_x = df_int_x.loc[(df_int_x.index.month >= 5) & (df_int_x.index.month <= 10)]
    yrly = []
    for y in np.arange(2015, 2027):
        tmp = df_int_x.loc[df_int_x.index.year == y]
        tmp = tmp.interpolate(method="time", limit_area="inside")
        yrly.append(tmp)

    df_int = pd.concat(yrly)
    return(df_int)


def make_TS_tables_Basins(ds_TS):
    df_scf = ds_TS.snowcover_fraction.to_pandas()
    df_alb = ds_TS.median_albedo.to_pandas()
    df_dark1 = ds_TS.median_albedo_dark.to_pandas()
    df_bright1 = ds_TS.median_albedo_bright.to_pandas()

    df_scf_int = interpDS(df_scf)
    df_alb_int = interpDS(df_alb)
    df_dark_int = interpDS(df_dark1)
    df_bright_int = interpDS(df_bright1)

    # prepare DFs for tables
    columns = ['all', 'Po', 'Rhone', 'Rhine', 'Adige', 'Danube']
    yrs = np.arange(2018, 2027)
    # minimum snow cover date:
    df_minsnow = pd.DataFrame(columns=columns, index=yrs)
    # mostly snow free glaciers
    df_mostlySF = pd.DataFrame(columns=columns, index=yrs)
    # length of mostly snow free condtions
    df_mostlySF_length = pd.DataFrame(columns=columns, index=yrs)
    # first occurence of mostly SF condtions
    df_mostlySF_first = pd.DataFrame(columns=columns, index=yrs)
    # last occurence
    df_mostlySF_last = pd.DataFrame(columns=columns, index=yrs)

    df_dark = pd.DataFrame(columns=columns, index=yrs)
    df_bright = pd.DataFrame(columns=columns, index=yrs)

    darkdateslist = []

    # loop through the years and fill the tables
    for j, y in enumerate(yrs):
        # get info related to snow cover fraction:
        # interpolated snow cover fraction subset for a given year:
        tmp_scf = df_scf_int.loc[df_scf_int.index.year == y]
        # non-interpolated version:
        tmp_scf_nip = df_scf.loc[df_scf.index.year == y]
        # date of minimum snow cover
        tmp_minscf = tmp_scf.idxmin().dt.dayofyear

        # make another subset of the data that contains only "mostly snow free" (scf < 0.05) glaciers
        tmp_d = tmp_scf.copy()
        tmp_d[tmp_d >= 0.05] = np.nan

        # get info related to glacierwide albedo:
        tmp_alb = df_alb_int.loc[df_alb_int.index.year == y]
        tmp_alb_nip = df_alb.loc[df_alb.index.year == y]

        # get info related to bare ice and snow cover (dark, bright) albedo:
        tmp_dark_annual = df_dark_int.loc[df_dark_int.index.year == y]
        tmp_bright_annual = df_bright_int.loc[df_bright_int.index.year == y]

        # Date of minimum SCF for each glacier
        tmp_minscf_4table = tmp_scf.idxmin()

        tmp_dark = pd.DataFrame(index=['all'], columns=tmp_scf.columns, dtype=float)
        tmp_bright = tmp_dark.copy()

        for c, date in tmp_minscf_4table.dropna().items():
            if date in tmp_dark_annual.index:
                tmp_dark.loc['all', c] = tmp_dark_annual.loc[date, c]

        if date in tmp_bright_annual.index:
            tmp_bright.loc['all', c] = tmp_bright_annual.loc[date, c]

        # count number of msf occurrences (interpolated!)
        tmp_d_count = tmp_d.count()
        tmp_d_first = tmp_d.apply(lambda col: col.first_valid_index())
        tmp_d_last = tmp_d.apply(lambda col: col.last_valid_index())
        tmp_d_first = pd.to_datetime(tmp_d_first)
        tmp_d_last = pd.to_datetime(tmp_d_last)

        df_minsnow.loc[y, 'all'] = tmp_minscf_4table.median()

        # add to DF as a percentage
        #df_mostlySF.loc[y, 'all'] = 100*len(tmp_d_sm[tmp_d_sm > 0.0].index)/len(df_scf_int.columns)
        df_mostlySF.loc[y, 'all'] = 100 * (tmp_d_count > 0).mean()
        # add median length to DF
        df_mostlySF_length.loc[y, 'all'] = tmp_d_count[tmp_d_count > 0.0].median()

        df_mostlySF_first.loc[y, 'all'] = tmp_d_first.median()
        df_mostlySF_last.loc[y, 'all'] = tmp_d_last.median()

        df_dark.loc[y, 'all'] = tmp_dark.median(axis=1).values[0]
        df_bright.loc[y, 'all'] = tmp_bright.median(axis=1).values[0]

        tmp = tmp_alb
        tmp_nip = tmp_alb_nip

        # # count consecutive duration of median value below thresh
        thresh = 0.4

        df = tmp.median(axis=1).sort_index()
        below = df < thresh
        group_ids = below.ne(below.shift()).cumsum()

        result = (
            df[below]
            .groupby(group_ids[below])
            .agg(
                start=lambda x: x.index.min(),
                end=lambda x: x.index.max(),
                n_days="size"
                )
            )

        if len(result) > 0:
            result["year"] = y
            result.index = result["year"]
            result = result[["start", "end", "n_days"]]

            darkdateslist.append(result)
  

        # # basins:
        basins = ['Po', 'Rhone', 'Rhine', 'Adige', 'Danube']
        for c in basins:
            gls = ds_TS.gl_id.values[ds_TS.basin.values == c].tolist()
            gls_sub = [i for i in gls if i in tmp_d.columns.values]

            min_c = tmp_scf[gls_sub].idxmin()

            dark_c = tmp_dark[gls_sub]
            bright_c = tmp_bright[gls_sub]

            tmp_c = tmp_d[gls_sub]
            # count all glaciers with at least one occurence of mostly snow free conditions
            # by basin
            tmp_c_count = tmp_c.count()
            # get first and last valid indices
            tmp_c_first = tmp_c.apply(lambda col: col.first_valid_index())
            tmp_c_first = pd.to_datetime(tmp_c_first)
            tmp_c_last = tmp_c.apply(lambda col: col.last_valid_index())
            tmp_c_last = pd.to_datetime(tmp_c_last)

            # add to DF as prcentage
            df_mostlySF.loc[y, c] = 100 * (tmp_c_count > 0).mean()
            # add median length to DF
            df_mostlySF_length.loc[y, c] = tmp_c_count[tmp_c_count > 0.0].median()

            df_mostlySF_first.loc[y, c] = tmp_c_first.median()
            df_mostlySF_last.loc[y, c] = tmp_c_last.median()

            df_minsnow.loc[y, c] = min_c.median()

            df_dark.loc[y, c] = dark_c.median(axis=1).values[0]
            df_bright.loc[y, c] = bright_c.median(axis=1).values[0]
    
            tmp_c_frc = 100*tmp_c.count(axis=1)/len(tmp_c.columns)

    df_mostlySF = df_mostlySF.round(decimals=0).astype(int)
    df_mostlySF.index.name = 'year'
    df_mostlySF = df_mostlySF.rename(columns={
        'all': 'snow-free glaciers, all basins (% of total)',
        'Po': 'Po (%  of glaciers in basin)',
        'Rhone': 'Rhone (%  of glaciers in basin)',
        'Rhine': 'Rhine (%  of glaciers in basin)',
        'Adige': 'Adige (%  of glaciers in basin)',
        'Danube': 'Danube (%  of glaciers in basin)'})

    df_mostlySF.to_csv('output/tables/TableS1_snowfree_glaciers_percentage.csv')

    df_mostlySF_length = df_mostlySF_length.rename(columns={
        "all": "Median duration of snow-free conditions (days, all basins)"})
    df_mostlySF_length.index.name = 'year'
    df_mostlySF_length.to_csv('output/tables/TableS2_snowfreeperiod_mediantotallength.csv')

    df_mostlySF_first = df_mostlySF_first.apply(lambda col: pd.to_datetime(col).dt.date)
    df_mostlySF_last = df_mostlySF_last.apply(lambda col: pd.to_datetime(col).dt.date)
    df_mostlySF_first.to_csv('output/tables/msf_first_interp_basins.csv')
    df_mostlySF_last.to_csv('output/tables/msf_last_interp_basins.csv')


    df_minsnow = df_minsnow.apply(lambda x: pd.to_datetime(x).dt.strftime('%Y-%m-%d'))
    df_minsnow.to_csv('output/tables/median_date_min_snowcover.csv')

    df_dark.astype(float).round(decimals=2).to_csv('output/tables/median_albedo_bareice.csv')
    df_bright.astype(float).round(decimals=2).to_csv('output/tables/median_albedo_snow.csv')

    df_mediandarkcont = pd.concat(darkdateslist)
    df_mediandarkcont.to_csv('output/tables/median_albedo_consecutivedays_LT04.csv')

    return()


def make_TS_figure(ds_TS):

    df_scf = ds_TS.snowcover_fraction.to_pandas()
    df_alb = ds_TS.median_albedo.to_pandas()

    df_scf_int = interpDS(df_scf)
    df_alb_int = interpDS(df_alb)

    fig, ax = plt.subplots(9, 1, figsize=(9, 10), sharey=True)
    ax = ax.flatten()
    basins = ['Po', 'Rhone', 'Rhine', 'Adige', 'Danube']
    clrs_basins = ['r', 'purple', 'orange', 'k', 'magenta']
    yrs = np.arange(2018, 2027)

    for j, y in enumerate(yrs):

        tmp_scf = df_scf_int.loc[df_scf_int.index.year==y]
        tmp_scf_nip = df_scf.loc[df_scf.index.year==y]

        tmp_minscf = tmp_scf.idxmin()#.dt.dayofyear
    
        tmp_d = tmp_scf.copy()
        # only gl with mostly snow free conditions, all others masked
        tmp_d[tmp_d >= 0.05] = np.nan

        tmp = df_alb_int.loc[df_alb_int.index.year==y]
        tmp_nip = df_alb.loc[df_alb.index.year==y]

        # plot:
        # dummy scatter for the label:
        ax[j].scatter(tmp_nip.index, tmp_nip[4384]*np.nan, s=1, color='cornflowerblue', label='per-glacier albdo')
        
        ax[j].plot(tmp.index, 100*tmp.median(axis=1), label='median albedo')

        for g in tmp_nip.columns:
            ax[j].scatter(tmp_nip.index, 100*tmp_nip[g], s=1, color='cornflowerblue')
        

        # add shading for IQR or variations - adjust as needed:
        q01 = tmp.quantile(0.1, axis=1)
        q09 = tmp.quantile(0.9, axis=1)
        iqr = q09 - q01
        #print('deciles (0.1, 0.9) and IDR:', q01, q09, iqr)
        ax[j].fill_between(tmp.index, 100*q01, 100*q09, alpha=0.2, label='interdeciles')

        ax[j].set_xlim(pd.to_datetime(str(y)+'-06-01'), pd.to_datetime(str(y)+'-10-31'))
        
        # add boxplot of min snow cover date:
        ax[j].boxplot(mdates.date2num(tmp_minscf.dropna().values), vert=False, positions=[80],  widths=20, showfliers=False, manage_ticks=False,
                     patch_artist=True,
                     zorder=0,
                     boxprops=dict(facecolor='silver', edgecolor='grey'),
                     medianprops=dict(color='black'),
                     whiskerprops=dict(color='black'),
                     capprops=dict(color='black'),
                     label='minimum snow cover date')


        # # basins:
        for jj, c in enumerate(basins):
            gls = ds_TS.gl_id.values[ds_TS.basin.values == c].tolist()
            gls_sub = [i for i in gls if i in tmp_d.columns.values]
            min_c = tmp_scf[gls_sub].idxmin()

            tmp_c = tmp_d[gls_sub]
            # count all glaciers with at least one occurence of mostly snow free conditions
            # by basin
            tmp_c_sm = tmp_c.sum()
            tmp_c_count = tmp_c.count()
            # get first and last valid indices
            tmp_c_first = tmp_c.apply(lambda col: col.first_valid_index())
            tmp_c_first = pd.to_datetime(tmp_c_first)
            tmp_c_last = tmp_c.apply(lambda col: col.last_valid_index())
            tmp_c_last = pd.to_datetime(tmp_c_last)
   
            tmp_c_frc = 100*tmp_c.count(axis=1)/len(tmp_c.columns)
            ax[j].plot(tmp_c.index, tmp_c_frc, color=clrs_basins[jj], label='% snow free, '+c)

        ax[j].annotate(str(y), xy=(pd.to_datetime(str(y)+'-06-10'), 0.4), xycoords="data", ha="center", va="bottom")

    for a in ax:
        a.set_ylim(0, 100)
        a.set_ylabel('%', fontsize=12)
        a.grid('both')
        a.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1))
        a.xaxis.set_major_formatter(mdates.DateFormatter('%b-1'))

    for a in ax[:-1]:
        a.set_xticklabels('')

    ax[-1].legend(loc='lower left', bbox_to_anchor=(0, -1.4), ncol=3)
    fig.savefig('figs/timeseries_perglacier_albedo.png', dpi=200, bbox_inches='tight') 


# helper function to extract specified values at min. snow cover date
def get_value_at_min_scf(x, var):
    valid = x.snowcover_fraction.notnull().any(dim="date")
    idx = x.snowcover_fraction.fillna(np.inf).argmin(dim="date")
    values = x[var].isel(date=idx)
    return values.where(valid)


def get_albedo_bins(ds_TS):
    # dates of minimum scf
    min_dates = ds_TS.snowcover_fraction.groupby("date.year").map(
        lambda x: x.idxmin(dim="date", skipna=True))

    all_at_min = ds_TS.groupby("date.year").map(get_value_at_min_scf, args=('median_albedo',))
    bright_at_min = ds_TS.groupby("date.year").map(get_value_at_min_scf, args=('median_albedo_bright',))
    dark_at_min = ds_TS.groupby("date.year").map(get_value_at_min_scf, args=('median_albedo_dark',))

    # monthly version - not used here
    # dark_monthly = ds_TS["median_albedo_dark"].groupby("date.month").median(dim="date")
    # dark_monthly = dark_monthly.to_pandas()

    # bright_monthly = ds_TS["liangAlbedo_median_bright"].groupby("date.month").median(dim="date")
    # bright_monthly = bright_monthly.to_pandas()

    df_dark = dark_at_min.to_pandas()
    df_bright = bright_at_min.to_pandas()
    df_all = all_at_min.to_pandas()

    df_summary_minscf = pd.DataFrame(columns=['median_all', 'median_dark', 'median_bright'], index=np.arange(2015, 2027))
    df_summary_minscf['median_all'] = df_all.median(axis=1).values
    df_summary_minscf['median_dark'] = df_dark.median(axis=1).values
    df_summary_minscf['median_bright'] = df_bright.median(axis=1).values

    df_all = df_all.loc[df_all.index >= 2018]
    df_bright = df_bright.loc[df_bright.index >= 2018]
    df_dark = df_dark.loc[df_dark.index >= 2018]

    binsAll =np.linspace(0, 1, 11)
    binsIce =np.linspace(0, 0.4, 5)
    binsSnow =np.linspace(0.4, 1, 7)

    counts_by_year_all = (
        df_all.stack()
        .pipe(lambda s: pd.cut(s, bins=binsAll, right=False))
        .groupby(level=0)
        .value_counts(sort=False)
        .unstack(fill_value=0)
        .div(df_all.shape[1])
        .mul(100)
    )    

    counts_by_year_dark = (
        df_dark.stack()
        .pipe(lambda s: pd.cut(s, bins=binsIce, right=False))
        .groupby(level=0)
        .value_counts(sort=False)
        .unstack(fill_value=0)
        .div(df_dark.shape[1])
        .mul(100)
    )   

    counts_by_year_bright = (
        df_bright.stack()
        .pipe(lambda s: pd.cut(s, bins=binsSnow, right=False))
        .groupby(level=0)
        .value_counts(sort=False)
        .unstack(fill_value=0)
        .div(df_bright.shape[1])
        .mul(100)
    )   


    counts_by_year_all = counts_by_year_all.round(decimals=1).T
    counts_by_year_all.index.name = 'albedo bin'

    counts_by_year_dark = counts_by_year_dark.round(decimals=1).T
    counts_by_year_dark.index.name = 'albedo bin'

    counts_by_year_bright = counts_by_year_bright.round(decimals=1).T
    counts_by_year_bright.index.name = 'albedo bin'

    counts_by_year_all.to_csv('output/tables/TableS8_albedobins_glacierwide.csv')
    counts_by_year_dark.to_csv('output/tables/TableS9_albedobins_bareice.csv')
    counts_by_year_bright.to_csv('output/tables/TableS10_albedobins_snow.csv')




# export tables
make_TS_tables_Basins(ds_TS)


get_albedo_bins(ds_TS)



# make the figure (this is a bit slow)
# make_TS_figure(ds_TS)




