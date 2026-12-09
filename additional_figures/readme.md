## era5L_normaly_anomalies.py 	
- makes plots of temp, precip, and SSRD anomalies using era5 land data. 
- requires the ERA5L data to already be present as .nc files. These files can be downloaded from the Copernicus data platform.


## catchments.py
- makes a map graphic showing the main river basins of the Alps and the glacier outlines from the inventory by Paul et al, 2020. 
- the script assumes that the glacier outline shapefile and the catchment shapefile have already been merged. There is a commented out section that does this if needed. 
data sources: 
- glacier outlines: Paul et al, 2020, Paper: https://doi.org/10.5194/essd-12-1805-2020; Dataset: https://doi.org/10.1594/PANGAEA.909133
- catchments: Vogt et al, 2008; deJager and Vogt, 2010
https://joint-research-centre.ec.europa.eu/what-we-do/scientific-tools-and-databases/catchment-characterisation-and-modelling-ccm-0_en


## examples_darkice.py 
- makes example figures of recurring dark ice patches at Adamello (can be adapted for different glaciers)
