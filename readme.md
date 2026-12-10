The .py files in this directory contain scripts to produce figures and tabular output from the netcdf files of per-glacier albedo data available from ZENODOLINK (to be added). The main files are "perglacier_timeseries.nc" and "perglacier_elevationbands.nc". See the meta data readme document in the link for more information.

The subdir "additional_figures" contains scripts for extra figures that do not directly rely on the above files (catchment map, ERA5 Land visuals, example glacier plots).



## output generated based on data in "perglacier_timeseries.nc"

### coverage_statistics.py 	
- requires the file with per glacier timeseries data ("perglacier_timeseries.nc")
- loads the file, computes and prints some statistics related to data coverage
- makes a figure showing the same for the 2015-2026 S2 record


### timeseries_perglacier.py 	
- requires the .nc file with per glacier timeseries data ("perglacier_timeseries.nc")
- loads the file, extracts median albedo and snow cover fraction	
- creates interpolated time series of both to use in plotting and for some statistics	
- produces various tables related to annual metrics of snow free conditions (length, timing) and minimum snow cover dates (Tab. S1,2,7,8,9)	
- creates a figure with subplots for each year showing median albedo and individual values, percentage of snow free glaciers and a boxplot of minimum snow cover dates 


### figs_mly_hexmaps.py
- requires the .nc file with per glacier timeseries data ("perglacier_timeseries.nc")
- loads the .nc file, extracts median albedo metrics, snow cover fraction, and lat lon
- feeds the extracted data to plotting functions that make map graphics with different albedo parameters aggregated in a hex grid for easier visualisation (adjust color parameters as needed)
- makes corresponding map plots of solar radiative forcing and derived melt, writes monlthy solar derived melt values to a table (TS11)
- the last point requires ERA5L SSRD data to be present in monthly format for the study period and area. The script assumes a specific filepath for these data and will error if it is not present. ERA5L data can be obtained via the Copernicus data services.


## output generated based on data in "perglacier_elevationbands.nc"

## timeseries_elevationbins.py
- requires the .nc file with the elevation binned per glacier timeseries data ("perglacier_elevationbands.nc")
- loads the file, applies outlier filtering to very high elevation low albedo values (undetected terrain shadows)
- applies linear interpolation between acquisistions to create a continuous daily dataset
- computes area weight median
- makes a table (Tab. S3) of low albedo days per year and month an the main "elevation-area" class (2500-3500m) and creates a figure with annual subplots


##### Firn data and figures 
These processing steps require .tif files of minimum composites per glacier and year in an accessible directory. The .tifs were produced and exported from GEE with export_mintifs.py. Of 593 glaciers in the main data set, one did not have suitable images in one year and was excluded from the persistence analysis. 

## firn_persistence.py
- loops through all glaciers to:
	- load minimum composite .tif files for all years
	- do the persistence analysis
	- collect the persistence counts in a managable format
	- optionally export .tif files with a binary mask of the oldest firn for 2026 (year is hardcoded, can be adapted - these files are needed for "make_firn_vectorfiles.py")
	- optionally exports one .nc file per glacier containing the persistence count maps (slow, uncomment relevant section if needed)
- combines output from all glaciers into one netcdf file containing the persistence counts (9x9 array per glacier for years 2018-2026 and count values 1-9)

## make_firn_vectorfiles.py
- load the .tif files of the oldest firn (generated in above script); alternatively: all snow cover (adapt accordingly)
- produce corresponding .geojson files

## firn_elevation.py
- use the geojson files produced in make_firn_vectorfiles.py to create elevation histograms
- load COP DEM tif file
- clip the DEM with the geojson to make and export tabular histograms

## figs_firn.py
- loads firn .nc files for different thresholds (produced in firn_persistence.py; firnpersistence_gte_0.4.nc, firnpersistence_gte_0.35.nc, firnpersistence_gte_0.45.nc) and produces various statistics and tables for firn extent (Tables S4, S5, S6, S7)
- makes overview figure of the firn data

# Additional, optional:
make_firn_vectorfiles_all.py : This can be used to load per-glacier .nc files of annual persistence maps produced by the optional add-on in firn_persistence.py and generate .geojson maps of all persistence counts (same as make_firn_vectorfiles.py but for all counts and years)










