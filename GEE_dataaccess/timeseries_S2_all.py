import ee
import geemap
import geetools
import numpy as np
import geopandas as gpd
import pandas as pd
from pandas.errors import EmptyDataError
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
import os
import glob
import requests
import helpers_S2 as hlp


# Only once!
ee.Authenticate()

# Intialize Google Earth Engine API with your project
ee.Initialize(project='YOURPROJECT')


## GEE helper functions:
# check fimage ootprint against glacier outline
def fully_contains(img, geom):
    footprint = img.geometry()
    return footprint.contains(geom, maxError=1)

# extract albedo statistics
def get_stats(img, geom):
    scale = 10

    # Base band
    alb = img.select('liangAlbedo')

    # Masks
    bright = alb.gte(0.4) # only bright pixels
    dark = alb.lt(0.4) # only dark pixels

    img_all = alb
    img_bright = alb.updateMask(bright)
    img_dark = alb.updateMask(dark)

    # reducer chain 
    reducer = (
        ee.Reducer.min()
        .combine(ee.Reducer.max(), sharedInputs=True)
        .combine(ee.Reducer.mean(), sharedInputs=True)
        .combine(ee.Reducer.median(), sharedInputs=True)
        .combine(ee.Reducer.stdDev(), sharedInputs=True)
        .combine(ee.Reducer.count(), sharedInputs=True)
    )

    def compute(image, suffix):
        stats = image.rename("liangAlbedo").reduceRegion(
            reducer=reducer,
            geometry=geom,
            scale=scale,
            maxPixels=1e13
        )

        nodata = -9999

        def safe_get(key, default):
            value = stats.get(key)

            return ee.Algorithms.If(
                ee.Algorithms.IsEqual(value, None),
                default,
                value
            )

        return ee.Dictionary({
            "liangAlbedo_min_" + suffix:
                stats.get("liangAlbedo_min", nodata),

            "liangAlbedo_max_" + suffix:
                stats.get("liangAlbedo_max", nodata),

            "liangAlbedo_mean_" + suffix:
                stats.get("liangAlbedo_mean", nodata),

            "liangAlbedo_median_" + suffix:
                stats.get("liangAlbedo_median", nodata),

            "liangAlbedo_stdDev_" + suffix:
                stats.get("liangAlbedo_stdDev", nodata),

            "liangAlbedo_count_" + suffix:
                stats.get("liangAlbedo_count", 0)
        })

    stats_all = compute(img_all, "all")
    stats_bright = compute(img_bright, "bright")
    stats_dark = compute(img_dark, "dark")

    stats = (
        stats_all
        .combine(stats_bright)
        .combine(stats_dark)
    )

    return ee.Feature(None, stats).set({
        "image_id": img.id(),
        "date": img.date().format("YYYY-MM-dd")
    })




def getTimeseries(geom, glnr, y):
    # obtain glacier area
    glacierArea = ee.Feature(geom.first()).area().divide(1e6)
    glacierArea = glacierArea.getInfo()
    
    print(str(y)+', getting data')
    # SET DESIRED DATE RANGE - ADJUST AS NEEDED
    date_start = str(y)+'-05-01'
    date_end = str(y)+'-10-31'


    col_filter = ee.Filter.And(
        ee.Filter.bounds(geom),
        ee.Filter.date(date_start, date_end),
    )

    # load collections
    csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
    #Use 'cs' or 'cs_cdf', depending on your use case; see docs for guidance.
    #The threshold for masking; values between 0.50 and 0.65 generally work well.
    #Higher values will remove thin clouds, haze & cirrus shadows.
    QA_BAND = 'cs'
    CLEAR_THRESHOLD = 0.6

    # create a filtered, masked (clouds, shadow, non-snow and ice pix) image collection with an albedo band
    Col = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
            # require all of glacier outline to be in the image, filter by full cover:
            .map(lambda img: img.set('full_cover', fully_contains(img, geom)))
            .filter(ee.Filter.eq('full_cover', True)) # filter by full cover
            .linkCollection(csPlus, [QA_BAND])# link collections
            .filter(col_filter)# apply colfilter
            .map(lambda image: hlp.apply_scale_factorsS2(image)) # divide by 10000
            .map(lambda image: hlp.renameS2(image))         # Rename bands
            .map(lambda image: hlp.add_date(image)) # Add date
            .map(lambda image: image.clip(geom))  # Clip to glacier boundaries
            .map(lambda image: hlp.add_liang_albedo(image, 'S2', geom))  # Add broadband albedo band
            # mask non-valid pixels (clouds, terrain shadow, saturated/defective, too dark)
            .map(lambda image: hlp.addCloudAndShadowPixels(image, CLEAR_THRESHOLD, geom, glacierArea))
            .filter(ee.Filter.gt('clearratio', 0.8)) # 80 % of glacier area classified as clear/valid
            .map(lambda image: hlp.maskNDSI(image)) # mask ndsi non snow/ice values 0.4
            )

    # ----------------------------------------
    collection_sorted = Col.sort('year')
    
    # collect statistics for all snow/ice pixels, only dark ones, only bright ones, and export to drive as csv tables (1 table per glacier)
    fc = ee.FeatureCollection(
    collection_sorted.map(lambda img: get_stats(img, geom))
    )
    # force the output columns: 
    suffixes = ["all", "bright", "dark"]
    metrics = ["min", "max", "mean", "median", "stdDev", "count"]

    selectors = ["image_id", "date"] + [
        f"liangAlbedo_{metric}_{suffix}"
        for suffix in suffixes
        for metric in metrics
    ]
  
    task = ee.batch.Export.table.toDrive(
    collection=fc,
    description='stats_' + str(glnr)+'_timeseries_'+str(y),
    fileNamePrefix='stats_' + str(glnr)+'_timeseries_'+str(y),
    fileFormat='CSV',
    selectors=selectors
    )

    task.start()



# ----------------------- SET PARAMETERS -------------------------------------#


# prepare loop to extract GEE data per glacier

# get the same as a GEE feature collection [THIS MUST BE PRESENT - the glacier outlines must be uploaded as a GEE asset.]
# SET CORRECT PATH TO YOUR ASSET!!
c3s_gi = ee.FeatureCollection('projects/YOURPROJECT/assets/c3s_gi_rgi11_s2_2015_v2')

# # select desired glaciers by size
# load inventory shapefile
# gi_c3s = gpd.read_file('data/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS.shp')
# gisub = gi_c3s.loc[gi_c3s.AREA_KM2>=0.5].sort_values(by='AREA_KM2', ascending=False)

# # OPTIONAL: CHECK WHICH GLACIERS HAVE ALREADY BEEN DOWNLOADED TO A SPECIFIC FOLDER (used to start downloads in smaller batches)
# # dir where GEE .csv files are saved:
# fls_done = glob.glob('timeseries_gee_2026_Oct_Nov2/*.csv')
# # create dataframe of present files/glaciers:
# df_done = pd.DataFrame(columns=['fn', 'gl_id'])
# df_done['fn'] = fls_done
# df_done['gl_id'] = df_done['fn'].str.split('_').str[-3].astype(int)
# df_done['year'] = df_done['fn'].str.split('_').str[-1].str.strip('.csv').astype(int)
# # check against the selection crates earliers
# msk = ~gisub['GLACIER_NR'].isin(df_done['gl_id'].unique())
# # make list of glacier IDs still to be collected. Can be used as input to the loop
# get = gisub['GLACIER_NR'][msk].values


# set desired glacier numbers here - IDs correspond to "GLACIER_NR" in the Paul et al dataset (https://doi.org/10.1594/PANGAEA.909133)
# these examples are Adamello and Forni glacier:
# loop through glaciers
for i, glnr in enumerate([1284, 3036]):
    print(i, glnr)
    # Assumes c3s_gi is an existing ee.FeatureCollection!!
    geom = c3s_gi.filter(ee.Filter.eq('GLACIER_NR', int(glnr)))

    # set desired years:
    years = np.arange(2025, 2027)
    # loop through years
    for y in years:
        getTimeseries(geom, int(glnr), y)






