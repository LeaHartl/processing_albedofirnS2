import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

# this makes a map graphic showing the major river basins in the Alps and the glacier outlines of Paul et al, 2020.

# load shape file with glacier outlines. The script assumes this has been merged with the basins file so that a basin is assigned to each glacier.
inv = gpd.read_file('data/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS.shp')
# load shapefile with the basins
basins = gpd.read_file('data/basins.shp')
# load a file with country borders to include in the plot
countries = gpd.read_file('data/ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp')

# set crs, get bounds
inv = inv.to_crs(4326)
bounds = inv.total_bounds
basins = basins.to_crs(4326)
# separate large and small glaciers
inv_L = inv.loc[inv.AREA_KM2 >= 0.5]
inv_S = inv.loc[inv.AREA_KM2 < 0.5]

# extract glacier count and total area per basin
perbasin = inv_L.groupby('BASIN').agg(
    count=('AREA_KM2', 'count'),
    total_area=('AREA_KM2', 'sum'))

names = sorted(inv_L['BASIN'].dropna().unique())
glcounts = perbasin.count
areas = perbasin.total_area.round(decimals=0).astype(int)
basins = basins.loc[basins.NAME.isin(names)]
# make labels for plotting
perbasin['labels'] = perbasin.index + ', '+perbasin['count'].astype(str) +' glaciers, '+perbasin.total_area.round(decimals=0).astype(int).astype(str) +' km$^2$'
labels = perbasin['labels'].values

# Assign colors by basin name
# names = perbasin.index
# cmap = plt.get_cmap('tab20', len(names))
# color_map = dict(zip(names, [cmap(i) for i in range(len(names))]))

# set colors to match Fig 1 in the main text:
clrs_basins = ['r', 'purple', 'orange', 'k', 'magenta']
nms = ['Po', 'Rhone', 'Rhine', 'Adige', 'Danube']
color_map = dict(zip(nms, [clrs_basins[i] for i in range(len(nms))]))

# Map colors to basins
basins['color'] = basins['NAME'].map(color_map)

## set up the plot: 
fig, ax = plt.subplots(1, 1, figsize=(10, 8), sharex=True, sharey=True)

ax.set_ylim(44.5, 47.8)
ax.set_xlim(5.8, bounds[2]+0.2)
basins.plot(ax=ax, color=basins['color'], alpha=0.2)

countries.boundary.plot(ax=ax, color='k', linewidth=0.5)
inv_L.plot(ax=ax, color='blue')
inv_S.plot(ax=ax, color='red')

# legend handles
handles = [
    Patch(facecolor='blue', label='Glaciers >= 0.5 km²'),
    Patch(facecolor='red', label='Glaciers < 0.5 km²'),
    Line2D([0], [0], color='black', linewidth=0.5, label='Country borders')
]

handles += [
    Patch(
        facecolor=color_map[name],
        alpha=0.2,
        label=perbasin.loc[name, 'labels']
    )
    for name in names
]

ax.set_ylabel('Latitude (°)')
ax.set_xlabel('Longitude (°)')

ax.legend(
    handles=handles,
    frameon=True,
    loc='upper center',
    bbox_to_anchor=(0.5, -0.08),
    ncol=3,
)

country_labels = {
    'CH': (8.2, 47.0),
    'AT': (12.5, 47.4),
    'IT': (10.5, 45.5),
    'F':  (6.4, 45.5)
}

for country, (lon, lat) in country_labels.items():
    ax.text(
        lon, lat, country,
        fontsize=18,
        #fontweight='bold',
        color='black',
        ha='center',
        va='center',
        alpha=0.7,
        zorder=10
    )

plt.savefig('figs/basinmap.png', dpi=300, bbox_inches='tight')
plt.show()


## uncomment this section of the basin file needs to be merged with the glacier outline shapefile

## load the glacier outlines:
# c3s = gpd.read_file('/Users/leahartl/Desktop/inventare_2025/c3s_gi_rgi11_s2_2015_v2/c3s_gi_rgi11_s2_2015_v2.shp')
# c3s_coords = c3s.copy()
## get the centroids:
# c3s_coords.geometry = c3s.geometry.centroid

## basin outlines obtained from here:
## watersheds: https://joint-research-centre.ec.europa.eu/what-we-do/scientific-tools-and-databases/catchment-characterisation-and-modelling-ccm-0_en
## load the file:
# basins = gpd.read_file('/Users/leahartl/Desktop/WSS/snowcover_glaciers/basins.shp')
# basins = basins.to_crs(c3s.crs)
# basins = basins[['OBJECTID', 'NAME', 'geometry']]

## print as reality check:
# print(basins.columns)
# print(c3s_coords)

## spatial join:
# join = c3s_coords.sjoin(basins, how="left", predicate="within")

## merge with the glacier outlines: 
# c3s = c3s.merge(join[['GLACIER_NR', 'NAME']], left_on='GLACIER_NR', right_on='GLACIER_NR')
# c3s = c3s.rename(columns={'NAME': 'BASIN'})

## reality check:
# print(c3s.sort_values(by='BASIN'))

## save new version of glacier outlines that includes basin values as a shapefile:
# c3s.to_file('data/inventory/c3s_gi_rgi11_s2_2015_v2_BASINS.shp')

