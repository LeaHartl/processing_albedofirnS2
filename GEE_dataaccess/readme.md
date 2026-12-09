These scripts contain examples showing how data was obtained from GEE. The S2 image collection was filtered and albedo statistics were extracted for each suitable image per glacier and year. Data were saved to drive as .csv files (one file per year and glacier). The numerous csv files were then downloaded and locally merged into the netcdf files used for further processing. This approach keeps the GEE computation cost relatively low by breaking the download into many small pieces (.csv files).


## timeseries_S2_all.py
- main file to make filtered image collection and extract per-glacier statistics and image IDs.


## albedoelevation_timeseries.py
- requires the .nc file produced from the output of the above function to get image IDs. 
- loops through glaciers and years to get albedo data per 20 m elevation band (based on Copernicus GLODEM 30)
- saves output as tabular data (.csv) to drive


## helpers_S2.py
- loaded in timeseries_S2_all.py and albedoelevation_timeseries.py, contains some helper functions



