import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import MultipleLocator, FixedLocator
# from matplotlib import cm
from matplotlib.lines import Line2D
import xarray as xr

# import shutil

# print(shutil.disk_usage(".").free / 1e9, "GB free")

# stop

def interp_one_year(da):
    # interpolate for one year only
    return da.interpolate_na(
        dim="date",
        method="linear",
    )


# get statistics for area weighted median data
def elev_ice_snow_weighted(ds, fn, tr):
    # area between 2500 and 3500 m: 
    mainarea = ds.sel(elev=slice(2500, 3480)).sel(date=(ds.date.dt.month >= 7) & (ds.date.dt.month <= 10))
    area3k = ds.sel(elev=slice(3000, 3800)).sel(date=(ds.date.dt.month >= 7) & (ds.date.dt.month <= 10))
    
    # Calculate median albedo across elevations for each day
    daily_alb = mainarea.median(dim="elev", skipna=True)
    # Identify days with albedo below 0.4
    below_04 = daily_alb < tr

    daily_alb_3k = area3k.median(dim="elev", skipna=True)
    # Identify days with albedo below 0.4 at any elev above threshold
    below_04_3k = (area3k < tr).any(dim="elev")


    def getdata(alb, below, tr):

        # Count days below threshold for each month
        days_per_month = (below.assign_coords(year_month=below.date.dt.strftime("%Y-%m"))
            .groupby("year_month")
            .sum(dim="date")
            )

        # Convert to DataFrame
        df = days_per_month.to_series().reset_index(name="days_below_04")
        df[["year", "month"]] = (df["year_month"].str.split("-", expand=True).astype(int))

        # Pivot into year × month table
        table = df.pivot(index="year",columns="month",values="days_below_04")

        # Dates satisfying the condition
        dates = alb.date.where(below, drop=True)
        # First qualifying date in each year
        first_dates = (dates.to_series().groupby(dates.dt.year.values).first())
        # last qualifying date in each year
        last_dates = (dates.to_series().groupby(dates.dt.year.values).last())

        # For each date, highest elevation satisfying the condition
        # Boolean mask where median albedo is below 0.4
        mask = alb < tr
        # For each date, highest elevation satisfying the condition
        max_elev_daily = alb.elev.where(mask).max(dim="elev", skipna=True)

        # Then maximum qualifying elevation within each year
        max_elev_yearly = max_elev_daily.groupby("date.year").max("date", skipna=True)
        # Convert to DataFrame
        df_max_elev = max_elev_yearly.to_dataframe(name="max_elev").reset_index()

        # Combine first and last dates into one DataFrame
        df_dates = pd.DataFrame({'first_date': first_dates,'last_date': last_dates})

        df_dates.index.name = 'year'
        df_dates = df_dates.reset_index()
        df_dates = df_dates.merge(df_max_elev, on="year", how="left")

        return(table, df_dates)


    # save to files
    table, df_dates = getdata(mainarea, below_04, tr)
    table.to_csv('output/tables/TableS3_dark_days_weightedmedian_'+str(tr)+'.csv')
    df_dates.to_csv('output/tables/mainarea_first_last_dates'+fn+'_'+str(tr)+'.csv')

    print(table)




# load netcdf file produced in "makeNetcdf"
ds = xr.open_dataset('/Users/leahartl/Desktop/WSS/snowcover_glaciers/out_ts/OUT_elevationbands.nc')
# remove values that are null across all dimensions
valid_elev = ~ds["median_alb"].isnull().all(dim=("gl_id", "date"))
ds = ds.sel(elev=valid_elev)
print(ds)
ds = ds.sel(date=ds.date.dt.month.isin([5, 6, 7, 8, 9, 10]))

encoding = {
    var: {
        "zlib": True,
        "complevel": 4,
        "dtype": "float32"
    }
    for var in ds.data_vars
}

ds.to_netcdf(
    'data/main_files/timeseries_elevationbands_new.nc',
    engine="netcdf4",
    encoding=encoding
)

ds.to_netcdf('data/main_files/timeseries_elevationbands_v2.nc')
stop

# mask outlier values above 4300 m (almost all are recurring terrain shadows at high elevation in
# late summer due to lower sun angle. This affects only 10 glaciers but due to overall low area in
# this elevation zone it substantially impacts the area weighted median, producing low albedo values
# that are not representative of actual conditions.)

mask = (ds.elev >= 4300) & (ds.median_alb < 0.4) #& (ds.pixel_count < 0.2 * max_pixel_count)

counts_nomask = ds.pixel_count.where(mask).sum(dim="elev", min_count=1)

ds["median_alb"] = ds.median_alb.where(~mask)
ds["pixel_count"] = ds.pixel_count.where(~mask)

counts = ds.pixel_count.where(mask).sum(dim="elev", min_count=1)
# reality check plot of outliers - uncomment if needed
# df = counts_nomask.to_series().dropna().reset_index()
# df = df.sort_values(["date", "gl_id"])

# f, ax = plt.subplots(1, 1, figsize=(8, 6))
# for gl in df.gl_id.unique():
#     sub = df.loc[df.gl_id == gl]
#     ax.scatter(sub.date, sub.pixel_count, label=gl)

# ax.legend()

# print(df)
# plt.show()


# interpolated version with daily data:
median_alb_interp = (ds["median_alb"].groupby("date.year").map(interp_one_year))
pix_count_interp = (ds["pixel_count"].groupby("date.year").map(interp_one_year))

ds_int = ds.copy()
ds_int["median_alb"] = median_alb_interp
ds_int["pixel_count"] = pix_count_interp


ds_median = ds_int['median_alb'].median(dim="gl_id", skipna=True)
ds_count = ds_int['pixel_count'].sum(dim="gl_id", skipna=True)

# make pixel count weighted median
alb_weighted = median_alb_interp.weighted(pix_count_interp.fillna(0))
weighted_median = alb_weighted.quantile(0.5, dim="gl_id", skipna=True)

threshold = 0.4
pixel_sum_thresh = (ds_int.pixel_count.where(ds_int.median_alb < threshold).sum(dim="gl_id"))
pixel_sum_all = ds.pixel_count.sum(dim="gl_id")


# get statistics and export csv tables for the given threshold:
elev_ice_snow_weighted(weighted_median, '_weighted', threshold)

stop
### make the figure: 
fig, ax = plt.subplots(9, 1, figsize=(9, 10), sharey=True)
ax = ax.flatten()


ds_medall = ds_median.to_pandas().dropna(axis=1, how='all')
ds_count = ds_count.to_pandas().dropna(axis=1, how='all')
ds_weighted = weighted_median.to_pandas().dropna(axis=1, how='all')

for i, y in enumerate(np.arange(2018, 2027)):
    # sub = ds_medall.loc[ds_medall.index.year== y]
    sub = ds_weighted.loc[ds_weighted.index.year == y]
    sub = sub.loc[(sub.index.month >= 5) & (sub.index.month <= 10)]
    ax[i].set_xlim(pd.to_datetime(str(y)+'-06-01'), pd.to_datetime(str(y)+'-10-31'))

    # pc mesh plot:
    pcm = ax[i].pcolormesh(sub.index, sub.columns, sub.T,
        shading="auto",
        cmap="cividis",
        vmin=0.05,
        vmax=1
        )

    # add a contourline at the threshold
    cs = ax[i].contour(
        sub.index,
        sub.columns,
        sub.T,
        levels=[threshold],
        colors="tomato",      
        linewidths=1.0,
        zorder=200
    )

    ax[i].annotate(str(y), xy=(pd.to_datetime(str(y)+'-06-10'), 4000), xycoords="data", ha="center", va="bottom")
    ax[i].axhline(y=2500, color="white", linestyle="--", linewidth=1.2)
    ax[i].axhline(y=3500, color="white", linestyle="--", linewidth=1.2)

cbar = fig.colorbar(pcm, ax=ax, orientation="horizontal", pad=0.10, fraction=0.05)
cbar.set_label("Area-weighted median albedo")

for a in ax[:-1]:
    # a.set_xticklabels('')
    a.tick_params(labelbottom=False)
for a in ax:
    a.set_ylim(1900, 4800)
    a.set_yticks([2000, 2500, 3000, 3500, 4000, 4500])
    a.grid('both')
    a.yaxis.set_major_locator(FixedLocator([2000, 3000, 4000]))
    a.yaxis.set_minor_locator(MultipleLocator(500))
    a.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1))
    a.xaxis.set_major_formatter(mdates.DateFormatter('%b-1'))

    a.grid(which="minor", axis="y", linewidth=0.5, alpha=0.8)

ax[4].set_ylabel('Elevation [m]', fontsize=12)

cbar_pos = cbar.ax.get_position()

fig.legend(
    handles=[Line2D([], [], color="tomato", linewidth=1,
                    label=f"{threshold:g} contour")],
    loc="lower right",
    bbox_to_anchor=(cbar_pos.x1, cbar_pos.y1 + 0.015),
    bbox_transform=fig.transFigure,
    fontsize=12,
    frameon=True,
    borderaxespad=0
)

fig.savefig('figs/elev_albedo_timeseries_weightedmedian.png', dpi=200, bbox_inches='tight')

# plt.show()

