import ee


def apply_scale_factorsS2(image):
    optical_bands = image.select('B.*').divide(10000)
    # thermal_band = image.select('ST_B6').multiply(0.00341802).add(149.0)
    return image.addBands(optical_bands, None, True)


# Function to get and rename bands of interest from Sentinel 2.
def renameS2(img):
    return img.select(
    ['B2',   'B3',    'B4',  'B8',  'B11', 'B12', 'QA60', 'SCL', 'cs'],
    ['Blue', 'Green', 'Red', 'NIR', 'SWIR1', 'SWIR2', 'QA60', 'SCL', 'cs']
  )


def add_date(image):
    # set the image name property based on its date
    return image.set('name', image.date().format('yyyyMMddHHmmss'))


# function to add albedo band:
def add_liang_albedo(image, sat, region):
    image = ee.Image(image)  
    liangalbedo = image.expression(
        '0.356 * Blue + 0.130 * Red + 0.373 * NIR + 0.085 * SWIR1 + 0.072 * SWIR2 - 0.0018',
        {
            'Blue': image.select('Blue'),
            'Green': image.select('Green'),
            'Red': image.select('Red'),
            'NIR': image.select('NIR'),
            'SWIR1': image.select('SWIR1'),
            'SWIR2': image.select('SWIR2'),
        }
    ).rename('liangAlbedo')
    scale = 10

    # Count total pixels (non-null) in the image for one band (e.g. 'Blue')
    total_pixels_dict = image.select('Blue').reduceRegion(
        reducer=ee.Reducer.count(),
        geometry=region,
        scale=scale,
        maxPixels=1e9
    )#.get('Blue')
    total_pixels = ee.Number(total_pixels_dict.getNumber('Blue'))


    darkalbedo = liangalbedo.lt(0.4).rename('darkmask')
    # # Count dark pixels in the mask
    dark_pixels_dict = darkalbedo.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=region,
        scale=scale,
        maxPixels=1e9
    )#.get('QA_PIXEL')

    dark_pixels = ee.Number(dark_pixels_dict.getNumber('darkmask'))
    ratio_dark = ee.Number(dark_pixels).divide(ee.Number(total_pixels))

    
    return image.addBands(liangalbedo).copyProperties(image, ['system:time_end']).set('sensor', sat).set('darkratio', ratio_dark)


def addCloudAndShadowPixels(image, CLEAR_THRESHOLD, geom, glacierArea):
    image = ee.Image(image) 
    scale = 10

    ## apply terrain shadow mask:
    # Load the DEM ImageCollection, select the 'DEM' band
    dem = ee.ImageCollection('COPERNICUS/DEM/GLO30') \
    .select('DEM').filterBounds(geom)
    # clip to geom
    dem_mosaic = dem.mosaic().clip(geom)

    # Get the CRS (projection) from the 'Blue' band
    crs = image.select('Blue').projection()

    # Reproject the DEM mosaic to match the image CRS and rename the band
    dem_reproj = dem_mosaic \
        .reproject(crs=crs, scale=scale) \
        .rename('elevation')

    # Get solar geometry
    azimuth = ee.Number(image.get('MEAN_SOLAR_AZIMUTH_ANGLE'))
    zenith = ee.Number(image.get('MEAN_SOLAR_ZENITH_ANGLE'))

    # Terrain shadow calculation
    terrain_shadow = ee.Terrain.hillShadow(
        dem_reproj,
        azimuth,
        zenith,
        200,   # shadow search distance
        True   # cast shadows
        # hysteresis: true
    )

    # Terrain shadow mask (1 = illuminated, 0 = terrain shadow)
    terrain_mask = terrain_shadow.eq(1)
    ## -----

    ## mask saturated or defective bands - 1 is saturated or defective pixel
    not_saturated = image.select('SCL').neq(1)

    ## apply cloud mask based on cs band and trheshold: 
    # Get pixel QA band
    cloud_mask = image.select('cs').gte(CLEAR_THRESHOLD).rename('cloud_mask')

    # mask super dark albedo areas (-->shadow)
    nottoodark = image.select('liangAlbedo').gte(0.05)
    

    ## combine terrain and cloud masks: 
    # Keep only pixels that are both cloud-free and not terrain-shadowed
    clear_mask = not_saturated.And(cloud_mask).And(terrain_mask).And(nottoodark).rename('clear_mask')


    # Count total pixels (non-null) in the image for one band (e.g. 'Blue')
    total_pixels_dict = image.select('Blue').reduceRegion(
        reducer=ee.Reducer.count(),
        geometry=geom,
        scale=scale,
        maxPixels=1e9
    )#.get('Blue')
    total_pixels = ee.Number(total_pixels_dict.getNumber('Blue'))

    # Count clear and valid pixels in the mask
    clear_pixels_dict = clear_mask.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geom,
        scale=scale,
        maxPixels=1e9
    )#.get('QA_PIXEL')

    clear_pixels = ee.Number(clear_pixels_dict.getNumber('clear_mask'))

    ndsi = image.normalizedDifference(["Green", "SWIR1"]).rename("ndsi")


    areacovered = ee.Number(total_pixels).multiply(scale).multiply(scale).divide(1e6)
    areaclear = ee.Number(clear_pixels).multiply(scale).multiply(scale).divide(1e6)
    coverage_ratio = ee.Number(areacovered).divide(glacierArea)

    # Calculate ratio (clear / total)
    clear_ratio = ee.Number(areaclear).divide(glacierArea)


    # Apply mask 
    return image.addBands(clear_mask).addBands(ndsi).updateMask(clear_mask).copyProperties(image, ['system:time_end']).set('clearratio', clear_ratio).set('coverage', coverage_ratio).set('year', image.date().format('yyyy'))



def maskNDSI(image):
    snow_mask = image.select('ndsi').gte(0.4)
    return image.updateMask(snow_mask)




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





def dem_hillshadow(image, geom):

    # Load the DEM ImageCollection, select the 'DEM' band
    dem = ee.ImageCollection('COPERNICUS/DEM/GLO30') \
    .select('DEM').filterBounds(geom)
    # clip to geom
    dem_mosaic = dem.mosaic().clip(geom)

    # Get the CRS (projection) from the 'Blue' band
    crs = image.select('Blue').projection()


    # Reproject the DEM mosaic to match the image CRS and rename the band
    dem_reproj = dem_mosaic \
        .reproject(crs=crs, scale=10) \
        .rename('elevation')


    # Get solar geometry
    azimuth = ee.Number(image.get('MEAN_SOLAR_AZIMUTH_ANGLE'))
    zenith = ee.Number(image.get('MEAN_SOLAR_ZENITH_ANGLE'))

    # Terrain shadow calculation
    terrain_shadow = ee.Terrain.hillShadow(
        dem_reproj,
        azimuth,
        zenith,
        200,   # shadow search distance
        True   # cast shadows
        # hysteresis: true
    )
    # Apply mask to image
    return image.updateMask(terrain_shadow).addBands(terrain_shadow.rename('terrain_shadow'))




