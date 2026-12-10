These scripts contain examples showing how data was obtained from GEE. The S2 image collection was filtered and albedo statistics were extracted for each suitable image per glacier and year. Data were saved to drive as .csv files (one file per year and glacier). The numerous csv files were then downloaded and locally merged into the netcdf files used for further processing. This approach keeps the GEE computation cost relatively low by breaking the download into many small pieces (.csv files).


## timeseries_S2_all.py
- main file to make filtered image collection and extract per-glacier statistics and image IDs.


## albedoelevation_timeseries.py
- requires the .nc file produced from the output of the above function to get image IDs. 
- loops through glaciers and years to get albedo data per 20 m elevation band (based on Copernicus GLODEM 30)
- saves output as tabular data (.csv) to drive


## export_mintifs.py
- loop to create and dowload per glacier per year minimum composite images based on image IDs in the main file
- similar loop to extract minimum snow cover images per year and glacier (image with highest dark pixel ratio)


## helpers_S2.py
- loaded in the above scripts, contains some helper functions



