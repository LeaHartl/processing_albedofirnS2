import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt

# makes a figure showing how many suitable images are available in each year and exports some related statistics.

# load netcdf file with glacier time series data:
ds_TS = xr.open_dataset('data/main_files/perglacier_timeseries.nc')
print(ds_TS)

# Convert to a DataFrame for easier unique counting
df_imids = ds_TS["image_id"].to_dataframe().reset_index()

# Extract year
df_imids["year"] = df_imids["date"].dt.year
# month
df_imids["month"] = df_imids["date"].dt.month

# extract May to October time period (redundant, should already be the case in the .nc file)
df_imids = df_imids.loc[(df_imids["month"] >= 5) & (df_imids["month"] <= 10)]
# make subset of the summer months (July-October)
summer = df_imids.loc[(df_imids["month"] >= 7) & (df_imids["month"] <= 10)]
# make another subset of 2018-2026 only (period of improved coverage):
summer_1826 = summer.loc[(summer["year"] >= 2018)]

# ----------- #
# Count unique image_ids per glacier and year
n_unique = (
    df_imids.groupby(["gl_id", "year"])["image_id"]
    .nunique()
    .rename("n_unique_imid")
)

# turn into a simpler dataframe:
table_ims = n_unique.unstack("year")

# make another one for 2018-2026:
table_ims_1826 = table_ims.drop(columns=[2015, 2016, 2017])

## print some things as reality check:
# print(table_ims)
# print(table_ims.max(axis=0))
# print(table_ims.min(axis=0))

print('sum of images per year', table_ims.sum(axis=0))
# print mean number of suitable images per year for all glaciers, 2018-2026
print('average number of images per year, 2018-2026:', table_ims_1826.sum(axis=0).mean().round(decimals=0).astype(int))
# ----------- #


# ----------- #
# Count unique image_ids per glacier and year and month, 2018-2026
n_unique_summer = (
    summer.groupby(["gl_id", "year"])["image_id"]
    .nunique()
    .rename("n_unique_imid")
)

table_ims_summer = n_unique_summer.unstack("year")

# check how many glaciers habe 5 or more images during the summer period:
highcoverage = table_ims_summer[table_ims_summer >= 5]
# express as a percentage of all glacier instances:
prc_cover = highcoverage.count() / len(table_ims_summer.index.values)
print('percentage high coverage (>= 5 imgs, Jul-Oct, 2015-2026):', prc_cover.round(decimals=2))
# ----------- #

# ----------- #
# optional subfunctions to compute average time between acquisitons
def mean_date_gap(image_ids, dates):
    valid_dates = dates[image_ids != ""]
    if len(valid_dates) < 2:
        return np.nan
    return np.diff(valid_dates).mean() / np.timedelta64(1, "D")


def yearly_mean_gap(group):
    mean_gap_per_glacier = xr.apply_ufunc(
        mean_date_gap,
        group["image_id"],
        group["date"],
        input_core_dims=[["date"], ["date"]],
        output_core_dims=[[]],
        vectorize=True,
        output_dtypes=[float],
    )

    # Average over glaciers
    return mean_gap_per_glacier.mean("gl_id")


## uncomment to run:
# ds_TS_summer = ds_TS.sel(
#     date=ds_TS.date.dt.month.isin([7, 8, 9, 10])
# )
# avggap_days_per_year = (
#     ds_TS_summer.groupby("date.year")
#       .map(yearly_mean_gap)
# )
# print(avggap_days_per_year.to_pandas())
# print(highcoverage.count())
# ----------- #



# subfunction to make the figure:
# make figure showing data coverage and export some stats related to the coverage
def coverage_TS(table_ims, prc_cover):

    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    ax = ax.flatten()

    ax0 = ax[0].twinx()
    ax0.bar(table_ims.columns, table_ims.sum(axis=0), label='total', zorder=500, color='k', alpha=0.2)

    ax[0].scatter(table_ims.columns, table_ims.median(axis=0), label='median', zorder=100, color='k')
    ax[0].fill_between(table_ims.columns, table_ims.min(axis=0), table_ims.max(axis=0), alpha=0.2, label='range',zorder=200)
    ax[0].set_ylim(0, 50)
    ax[0].set_ylabel('# images per glacier')
    ax0.set_ylabel('# images, total')
    
    ax[0].legend(loc='center left', bbox_to_anchor=(0, 0.6))
    ax0.legend(loc='center left', bbox_to_anchor=(0, 0.4))
    ax[0].grid('both')


    ax[0].annotate("a",
             xy=(0.05, 0.92), xycoords='axes fraction', fontsize=14,
             ha="center", va="center",
             bbox=dict(boxstyle="square,pad=0.1",
             fc="silver", ec="k", lw=0.5))


    ax[1].bar(prc_cover.index, 100*prc_cover, label='% glaciers with >=5 summer images', zorder=500, color='k', alpha=0.5)

    ax[1].set_ylim(0, 100)
    ax[1].set_ylabel('%')

    ax[1].grid('both')
    ax[1].legend(loc='lower left', bbox_to_anchor=(0, -0.3))
    ax[1].annotate("b",
             xy=(0.05, 0.92), xycoords='axes fraction', fontsize=14,
             ha="center", va="center",
             bbox=dict(boxstyle="square,pad=0.1",
             fc="silver", ec="k", lw=0.5))

    fig.savefig('figs/coverage_TS_2026.png', dpi=200, bbox_inches='tight')


coverage_TS(table_ims, prc_cover)
plt.show()
