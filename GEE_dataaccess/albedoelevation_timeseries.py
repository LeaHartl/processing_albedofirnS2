import ee
import geemap
import geetools
import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
import os
import glob
import xarray as xr
import requests
import helpers_S2 as hlp

# Only once!
ee.Authenticate()

# Intialize Google Earth Engine API with your project
ee.Initialize(project='YOURPROJECT')



def add_dem_band(image, dem_mosaic):
    # Get the CRS (projection) from the 'Blue' band
    crs = image.select('Blue').projection()

    # Reproject the DEM mosaic to match the image CRS and rename the band
    dem_reproj = dem_mosaic \
        .reproject(crs=crs) \
        .rename('DEM')

    # Add the DEM band and set the image name property based on its date
    return image.addBands(dem_reproj) \
                .set('name', image.date().format('yyyyMMddHHmmss'))



def compute_elev(image):
    # reducer chain
    reducer_elev = (
        ee.Reducer.min()
        .combine(ee.Reducer.median(), sharedInputs=True)
        .combine(ee.Reducer.count(), sharedInputs=True)
        )

    stats = image.rename('liangAlbedo').reduceRegion(
        reducer=reducer_elev,
        geometry=geom,
        scale=10,
        )

    return stats


def compute_bin_stats(bin_start, image, bin_size):

    bin_start = ee.Number(bin_start)
    bin_end = bin_start.add(bin_size)

    dem = image.select('DEM')
    alb = image.select('liangAlbedo')
    alb = alb.updateMask(dem.mask())

    # mask elevation range
    mask = dem.gte(bin_start).And(dem.lt(bin_end))

    alb_bin = alb.updateMask(mask)

    stats_elev = compute_elev(alb_bin)

    return ee.Feature(None, {
        'image_id': image.get('name'),
        'elev_min': bin_start,
        'elev_max': bin_end,
        'median_alb': stats_elev.get('liangAlbedo_median'),
        'pixel_count': stats_elev.get('liangAlbedo_count'),  # count output
        'system_time_start': image.get('system:time_start'),
        'date': image.date().format("YYYY-MM-dd")
    })



def extract_by_elevation(image, min_elev, max_elev):

    bin_size = 20
    # this assumes min and max elev are known and passed to the function:
    elev_min = min_elev#1400
    elev_max = max_elev#5000
    bins = ee.List.sequence(elev_min, elev_max - bin_size, bin_size)

    # Alternative: hardcoded min and max elevations
    # elev_min = 1800
    # elev_max = 4000

    # stats = image.select("DEM").reduceRegion(
    #     reducer=ee.Reducer.minMax(),
    #     geometry=image.geometry(),
    #     scale=20,
    #     bestEffort=True,
    #     maxPixels=1e9
    # )

    # elev_min = (
    #     ee.Number(stats.get("DEM_min"))
    #     .divide(bin_size).floor().multiply(bin_size)
    # )

    # elev_max = (
    #     ee.Number(stats.get("DEM_max"))
    #     .divide(bin_size).ceil().multiply(bin_size)
    # )

    # bins = ee.List.sequence(elev_min, elev_max, bin_size)

    
    features = bins.map(lambda b: compute_bin_stats(b, image, bin_size))

    return features


def getElevTables(col, geom, y, min_elev, max_elev):

    # Load the DEM ImageCollection and select the 'DEM' band
    dem = ee.ImageCollection('COPERNICUS/DEM/GLO30') \
            .select('DEM').filterBounds(geom)

    # Mosaic the DEM 
    dem_mosaic = dem.mosaic()

    # Add dem band
    col = col.map(lambda image: add_dem_band(image, dem_mosaic))
    
    def merge(image, acc):
        acc = ee.List(acc)
        fc_list = extract_by_elevation(image, min_elev, max_elev)
        return acc.cat(fc_list)


    all_features = ee.List(
        col.iterate(merge, ee.List([]))
    )

    fc = ee.FeatureCollection(all_features)

    # start output task:
    task = ee.batch.Export.table.toDrive(
        collection=fc,
        description='elev_albedo_TS_' + str(glnr)+'_'+str(y),
        fileNamePrefix='elev_albedo_TS_' + str(glnr)+'_'+str(y),
        fileFormat='CSV'
    )

    task.start()
    print("Started:", "elev_albedo_"+str(y)+"_"+str(glnr))


def getElev(geom, imids, y, min_elev, max_elev):
    glacierArea = ee.Feature(geom.first()).area().divide(1e6)
    glacierArea = glacierArea.getInfo()

    
    imids['fn2'] = 'COPERNICUS/S2_SR_HARMONIZED/' + imids['imids']
    years = imids.index.year.unique().values
    ee_ims = []
    for im in imids['fn2'].values: 
        ee_ims.append(ee.Image(im))


    csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
    #Use 'cs' or 'cs_cdf', depending on your use case; see docs for guidance.
    #The threshold for masking; values between 0.50 and 0.65 generally work well.
    #Higher values will remove thin clouds, haze & cirrus shadows.
    QA_BAND = 'cs'
    CLEAR_THRESHOLD = 0.6

    Col = (ee.ImageCollection.fromImages(ee_ims)
                .linkCollection(csPlus, [QA_BAND])
                .filterBounds(geom)
                # # adjusted here to get last days of oct 2026 - uncomment only if needed:
                # .filter(ee.Filter.date(date_start, date_end))
                # .filter(ee.Filter.calendarRange(10, 10, 'month'))
                .map(lambda image: hlp.apply_scale_factorsS2(image)) # divide by 10000
                .map(lambda image: hlp.renameS2(image))   # Rename bands
                .map(lambda image: hlp.add_date(image)) # Add date      
                .map(lambda image: image.clip(geom))  # Clip to glacier boundaries
                .map(lambda image: hlp.add_liang_albedo(image, 'S2', geom))  # Add broadband albedo band
                # mask non-valid pixels (clouds, terrain shadow, saturated/defective, too dark)
                .map(lambda image: hlp.addCloudAndShadowPixels(image, CLEAR_THRESHOLD, geom, glacierArea))
                .map(lambda image: hlp.maskNDSI(image)) # mask ndsi non snow/ice values 0.4
                .select(['Red', 'Green', 'Blue', 'ndsi', 'liangAlbedo', 'clear_mask'])
                )


    # Apply to ImageCollection
    # ----------------------------------------
    collection_sorted = Col.sort('year')

 
    # deal with elevation tables:
    getElevTables(collection_sorted, geom, y, min_elev, max_elev)




# ----------------------- SET PARAMETERS -------------------------------------#

# get the feature collection - ASSET MUST BE PRESENT!
c3s_gi = ee.FeatureCollection(
    'projects/YOURPROJECT/assets/c3s_gi_rgi11_s2_2015_v2'
    )

# load the previously produced .nc files:
ds_TS = xr.open_dataset('data/main_files/perglacier_timeseries.nc')

# load outline shapefile (Paul et al, https://doi.pangaea.de/10.1594/PANGAEA.909133)
gi_c3s = gpd.read_file('data/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS_elev.shp')

# set glacier numbers for the loop, examples are Adamello and Forni:
for i, glnr in enumerate([1284, 3036]):
    # this uses min and max elevations present in glacier outline shapefile to create the elevation bins. 
    # Uncomment alternative option in the function if needed.
    gdf = gi_c3s.loc[gi_c3s.GLACIER_NR == glnr]
    min_elev = gdf['elev_min_1'].values[0]
    max_elev = gdf['elev_max_1'].values[0]

    # Assuming c3s_gi is an ee.FeatureCollection!
    geom = c3s_gi.filter(ee.Filter.eq('GLACIER_NR', int(glnr)))

    # get image ids for that glacier:
    im_ids = ds_TS["image_id"].sel(gl_id=glnr)
    mask = im_ids.values != ""
    im_ids_nonempty = im_ids.isel(date=mask).to_pandas()
    im_ids_nonempty = im_ids_nonempty.to_frame(name='imids')

    # loop through the desired years
    for y in np.arange(2024, 2027):
        im_ids_nonempty_an = im_ids_nonempty.loc[im_ids_nonempty.index.year ==y]
        getElev(geom, im_ids_nonempty_an, y, min_elev, max_elev)


