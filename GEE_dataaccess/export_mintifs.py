import ee
import geemap
import geetools
import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
# from matplotlib.colors import ListedColormap, BoundaryNorm
# from matplotlib.lines import Line2D
# import matplotlib.patches as mpatches
import os
import glob
# import logging
# import time
# import json
import helpers_S2 as hlp
import folium
import rioxarray as rxr
import xarray as xr
# from matplotlib_scalebar.scalebar import ScaleBar

import requests

# Only once!
# ee.Authenticate()

# Intialize Google Earth Engine API
#ee.Initialize(project='ee-leaoeaw')
ee.Initialize(project='albedo-507014')



def export_image(img, i, geom, sufx, yr):
    crs = img.select(0).projection().crs().getInfo()
    # crs = "EPSG:4326"
    img = ee.Image(img).toFloat()
    task = ee.batch.Export.image.toDrive(
        image=img,
        description="annual_min_"+sufx+str(yr)+"_"+str(glnr),
        fileNamePrefix="annual_min_"+sufx+str(yr)+"_"+str(glnr),
        region=geom.geometry(),
        scale=10,
        maxPixels=1e13,
        crs=crs
    )
    task.start()
    print("Started:", "annual_min_"+sufx+str(yr)+"_"+str(glnr))



def getRGB(startyear, endyear,  glnr, what, sufx):
    # Assuming c3s_gi is an ee.FeatureCollection and glnr is defined
    geom = c3s_gi.filter(ee.Filter.eq('GLACIER_NR', int(glnr)))
    glacierArea = ee.Feature(geom.first()).area().divide(1e6)
    glacierArea = glacierArea.getInfo()

    csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
    # same CS settings as in the main script
    QA_BAND = 'cs'
    CLEAR_THRESHOLD = 0.60

    yrs = np.arange(startyear, endyear+1)
    # get all images (July-October) for a given glacier and year:
    if what == '1yallims':
        ims = []
        for yr in yrs: 
            meta = pd.read_csv('timeseries_gee/stats_'+str(glnr)+'_timeseries_'+str(yr)+'.csv')
            ims_y = 'COPERNICUS/S2_SR_HARMONIZED/' + meta['image_id']
            print(yr)
            # nrim = len(ims)
            ims.extend(ims_y.tolist())
            print(str(len(ims_y.tolist())) + ' images')

        # print(ims)
        ee_ims = []
        for im in ims: 
            ee_ims.append(ee.Image(im))

    if what == 'AllyMinims':
        # load netcdf file produced in "makeNetcdf"
        ds_TS = xr.open_dataset('data/main_files/perglacier_timeseries.nc')
        ds_TS = ds_TS.sel(gl_id=glnr)

        da = ds_TS.scf
        da = da.sel(date=(da.date.dt.year > 2017) & (da.date.dt.year < 2027) )

        # index (along date dimension) of annual minima
        min_dates = da.groupby("date.year").map(
            lambda x: x.date[x.argmin(dim="date")]
        )

        # image_ids corresponding to annual minima
        min_image_ids = ds_TS.image_id.sel(date=min_dates).to_pandas()
        # print(min_image_ids)
        ims ='COPERNICUS/S2_SR_HARMONIZED/' + min_image_ids
        # print(ims)


        ee_ims = []
        for im in ims.values: 
            ee_ims.append(ee.Image(im))


    # make the image collection:
    Col = (ee.ImageCollection.fromImages(ee_ims)

                .linkCollection(csPlus, [QA_BAND])
                .filterBounds(geom)
                ## for min comps: July to October - careful with this filter!
                .filter(ee.Filter.calendarRange(7, 10, 'month'))                
                .map(lambda image: hlp.apply_scale_factorsS2(image)) # divide by 10000
                .map(lambda image: hlp.renameS2(image))   # Rename bands
                .map(lambda image: hlp.add_date(image)) # Add date      
                .map(lambda image: hlp.add_liang_albedo(image, 'S2', geom))  # Add broadband albedo band

                # mask non-valid pixels (clouds, terrain shadow, saturated/defective)
                .map(lambda image: hlp.addCloudAndShadowPixels(image, CLEAR_THRESHOLD, geom, glacierArea))
                #.map(lambda image: hlp.maskNDSI(image)) # mask ndsi non snow/ice values 0.4
                .select(['Red', 'Green', 'Blue', 'ndsi', 'liangAlbedo'])
                )


    
    # nryrs = 8 # number of years: 8 for 2018-2025 time series. adjust if needed!!
    # ee list is inclusive of last value:
    years = ee.List.sequence(startyear, endyear)

    if what == '1yallims':

        annual_min = ee.ImageCollection.fromImages(
            years.map(
            lambda y: (
                Col.filter(ee.Filter.calendarRange(y, y, 'year'))
                .min()
                .set('year', y)
            )
            )
        )

        masked_annualmin = annual_min.map(
            lambda img: img.updateMask(
                img.select('ndsi').gte(0.4)
            ) 
            )

        # Convert to list and iterate
        image_list = masked_annualmin.toList(masked_annualmin.size())
        ## if range is not known the get info call is needed. if it is known in all cases, hardcode it to reduce potential for GEE problems. 
    
         # for i in range(nryrs):
        for i, y in enumerate(np.arange(startyear, endyear+1)):
            img = ee.Image(image_list.get(i))
            export_image(img, i, geom, sufx, y)
    

    if what == 'AllyMinims':
        # Convert to list
        image_list = Col.toList(Col.size())
        ## if range is not known the get info call is needed. if it is known in all cases, hardcode it to reduce potential for GEE problems. 
        # for i in range(nryrs):
        for i, y in enumerate(np.arange(startyear, endyear+1)):
            img = ee.Image(image_list.get(i))
            export_image(img, i, geom, sufx, y)


# ----------------------- SET PARAMETERS -------------------------------------#


gi_c3s = gpd.read_file('/Users/leahartl/Desktop/inventare_2025/c3s_gi_rgi11_s2_2015_v2/c3s_gi_rgi11_s2_2015_v2.shp')
gisub = gi_c3s.loc[gi_c3s['AREA_KM2']>=0.5].sort_values(by='AREA_KM2', ascending=False)
# get the feature collection
c3s_gi = ee.FeatureCollection(
    'projects/ee-leaoeaw/assets/c3s_gi_rgi11_s2_2015_v2'
    )


# check existing files: 

# # minimum composites
fls_done = glob.glob('mincomps_annual_2026/*.tif')
df_done = pd.DataFrame(columns=['fn', 'gl_id'])
df_done['fn'] = fls_done
df_done['gl_id'] = df_done['fn'].str.split('_').str[-1].str.strip('.tif').astype(int)
df_done['gl_id'] = df_done['gl_id'].drop_duplicates()
df_done = df_done.dropna()
print(df_done)


msk = ~gisub['GLACIER_NR'].isin(df_done['gl_id'].unique())
get = gisub['GLACIER_NR'][msk].values#[:20]

print(get)

# this handles annual minimum composites - loads all images from a given year,
# creates composites, exports:
startyear = 2018
endyear = 2026

for i, glnr in enumerate(get):
    print(i, glnr)
    # min composites!!
    getRGB(startyear, endyear, glnr, '1yallims', 'mincomp_')
#     # CHECK CORRECT NUMBER OF YEARS WHEN DONE!


# this gets the minimum scf images of each year. Uncomment if needed!
# for i, glnr in enumerate([4384, 1284, 3036, 3073]):
#     # min scf ims # no year loop needed
#     getRGB(startyear, endyear, glnr, 'AllyMinims', 'minscf_4326_')




