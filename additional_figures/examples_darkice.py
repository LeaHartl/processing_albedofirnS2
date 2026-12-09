import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib_scalebar.scalebar import ScaleBar
from matplotlib.lines import Line2D
import os
import glob
import rioxarray as rxr
import xarray as xr



gi_c3s = gpd.read_file('/Users/leahartl/Desktop/inventare_2025/c3s_gi_rgi11_s2_2015_v2/c3s_gi_rgi11_s2_2015_v2.shp')
gls = [4384, 3036, 1284]

folder_minscf = '/Users/leahartl/Desktop/WSS/snowcover_glaciers/annual_min_scf/'


def pct_clip(xrdata, pct=(1, 99)):
    array = xrdata.values.astype(float)

    array_min, array_max = np.nanpercentile(array, pct)

    if array_max == array_min:
        return xrdata * 0

    clipped = (xrdata - array_min) / (array_max - array_min)
    return clipped.clip(min=0, max=1)


def getTifs(glnr, folder_minscf):
    fl2022 = folder_minscf+'annual_min_minscf_2022_'+str(glnr)+'.tif'
    fl2023 = folder_minscf+'annual_min_minscf_2023_'+str(glnr)+'.tif'
    fl2024 = folder_minscf+'annual_min_minscf_2024_'+str(glnr)+'.tif'

    ds2022 = rxr.open_rasterio(fl2022)
    ds2023 = rxr.open_rasterio(fl2023)
    ds2024 = rxr.open_rasterio(fl2024)

    ds2022 = ds2022.where(ds2022.sel(band=4) >= 0.4)
    ds2023 = ds2023.where(ds2022.sel(band=4) >= 0.4)
    ds2024 = ds2024.where(ds2022.sel(band=4) >= 0.4)

    for ds in [ds2022, ds2023, ds2024]:
        ds.loc[dict(band=1)] = pct_clip(ds.sel(band=1))
        ds.loc[dict(band=2)] = pct_clip(ds.sel(band=2))
        ds.loc[dict(band=3)] = pct_clip(ds.sel(band=3))

    return(ds2022, ds2023, ds2024)


def getTif_1(glnr, y, folder_minscf):
    fl = folder_minscf+'annual_min_minscf_'+str(y)+'_'+str(glnr)+'.tif'

    ds = rxr.open_rasterio(fl)
    ds = ds.where(ds.sel(band=4) >= 0.4)
    #ds = ds.rio.reproject("EPSG:4326")

    ds.loc[dict(band=1)] = pct_clip(ds.sel(band=1))
    ds.loc[dict(band=2)] = pct_clip(ds.sel(band=2))
    ds.loc[dict(band=3)] = pct_clip(ds.sel(band=3))

    return(ds)


def visual(gi_c3s, gls):
    fig, ax = plt.subplots(3, 3, figsize=(10, 8))
    fig2, ax2 = plt.subplots(3, 3, figsize=(10, 8), sharex=True, sharey=True)
    # ax = ax.flatten()

    for i, gl in enumerate(gls):
        # rgb plots:
        gdf = gi_c3s.loc[gi_c3s.GLACIER_NR==gl]
        ds2022, ds2023, ds2024 = getTifs(gl, folder_minscf)
        gdf = gdf.to_crs(ds2022.rio.crs)
        bounds = gdf.total_bounds

        rgb22 = ds2022.sel(band=[1, 2, 3])
        rgb23 = ds2023.sel(band=[1, 2, 3])
        rgb24 = ds2024.sel(band=[1, 2, 3])

        alb22 = ds2022.sel(band=5)
        alb23 = ds2023.sel(band=5)
        alb24 = ds2024.sel(band=5)

        gdf.boundary.plot(ax=ax[i, 0], color="grey", linewidth=1, linestyle='--',zorder=500)
        gdf.boundary.plot(ax=ax[i, 1], color="grey", linewidth=1, linestyle='--',zorder=500)
        gdf.boundary.plot(ax=ax[i, 2], color="grey", linewidth=1, linestyle='--',zorder=500)

        rgb22.squeeze().plot.imshow(ax=ax[i, 0])
        rgb23.squeeze().plot.imshow(ax=ax[i, 1])
        rgb24.squeeze().plot.imshow(ax=ax[i, 2])


        for j, alb in enumerate([alb22, alb23, alb24]):
            # print(alb)
            ax[i, j].contour(alb.x, alb.y, alb.values,
            levels=[0.15],
            colors='yellow',
            linewidths=0.25,
            zorder=600
            )

        for j, alb in enumerate([alb22, alb23, alb24]):
            # print(alb)
            ax[i, j].contour(alb.x, alb.y, alb.values,
            levels=[0.4],
            colors='tomato',
            linewidths=0.4,
            zorder=600
            )



        # hist plots:
        for j, alb in enumerate([alb22, alb23, alb24]):
            values = alb.values
            alb_low = values[(values < 0.4) & ~np.isnan(values)]
            alb_high = values[(values >= 0.4) & ~np.isnan(values)]
            # bins = np.arange(0.05, 0.45, 0.05)
            
            alb = values[~np.isnan(values)]
            bins = np.arange(0.05, 1.05, 0.05)
            # Calculate histogram
            counts, edges = np.histogram(alb, bins=bins)

            ax2[i, j].stairs(100*counts/len(alb), edges, linewidth=1, color='k')
        
            shaded_counts_dark = np.where(edges[:-1] < 0.4, counts, 0)
            shaded_counts_bright = np.where(edges[:-1] >= 0.4, counts, 0)
            ax2[i, j].stairs(100*shaded_counts_dark/len(alb), edges, baseline=0, fill=True, color='grey', alpha=0.25)
            ax2[i, j].stairs(100*shaded_counts_bright/len(alb), edges, baseline=0, fill=True, color='lightblue', alpha=0.25)
            ax2[i, j].set_xlim(0.04, 0.81)
            ax2[i, j].set_xticks(np.arange(0.1, 0.9, 0.1))

            alb_median = np.median(alb)
            alb_low_median = np.median(alb_low)
            alb_high_median = np.median(alb_high)


            ax2[i, j].annotate(
                   f"Low: {alb_low_median:.2f}\n"
                   f"High: {alb_high_median:.2f}\n"
                   f"All: {alb_median:.2f}",
                xy=(0.97, 0.95),
                xycoords="axes fraction",
                ha="right",
                va="top",
                fontsize=9,
                bbox=dict(
                facecolor="white",
                alpha=0.7,
                edgecolor="none",
                boxstyle="round,pad=0.3"
            )   
            )   



        for j, gl in enumerate(['Gepatsch', 'Forni', 'Adamello']):
            ax2[j, i].set_title(gl+', '+str(2022+i))

    ax[0, 0].add_artist(ScaleBar(dx=1, location="upper left"))
    ax[1, 0].add_artist(ScaleBar(dx=1, location="upper left"))
    ax[2, 0].add_artist(ScaleBar(dx=1, location="upper left"))


    for j, gln in enumerate(['Gepatsch', 'Forni', 'Adamello']):
        for jj, yr in enumerate([2022, 2023, 2024]):
            ax[j, jj].set_title(gln+', '+str(yr))

    for a in ax.flatten():
        a.set_xlabel('')
        a.set_ylabel('')
        a.set_yticklabels('')
        a.set_xticklabels('')

    for a in ax2.flatten():
        a.grid('both', linewidth=0.3, alpha=0.5)

    ax2[1, 0].set_ylabel('% of valid pixels')
    ax2[2, 1].set_xlabel('S2-derived albedo (bin width: 0.05)')


    contour_legenddark = Line2D([0], [0],color="yellow",linewidth=1.5,label="0.15")
    contour_legendsnow = Line2D([0], [0],color="tomato",linewidth=1.5,label="0.40")

    ax[1, 1].legend(
    handles=[contour_legenddark, contour_legendsnow],
    loc="upper left",
    # facecolor="black",
    framealpha=0.6,
    # labelcolor="white"
    )

    fig.savefig('figs/examples_gepatschforniadamello.png', dpi=200, bbox_inches='tight')
    fig2.savefig('figs/examples_gepatschforniadamello_hists.png', dpi=200, bbox_inches='tight')



def visual_allyears(gi_c3s, gl, nm):
    fig, ax = plt.subplots(3, 3, figsize=(10, 8))

    if gl == 3073:
        fig, ax = plt.subplots(3, 3, figsize=(7, 8))
        linewidths = 0.01

    else:
        fig, ax = plt.subplots(3, 3, figsize=(10, 8))
        linewidths = 0.2


    fig2, ax2 = plt.subplots(3, 3, figsize=(10, 8), sharex=True, sharey=True)
    ax = ax.flatten()
    ax2 = ax2.flatten()

    gdf = gi_c3s.loc[gi_c3s.GLACIER_NR == gl]

    for i, y in enumerate(np.arange(2018, 2027)):
        # rgb plots:
        ds = getTif_1(gl, y, folder_minscf)
        gdf = gdf.to_crs(ds.rio.crs)
        print(ds.rio.crs)
        bounds = gdf.total_bounds

        rgb = ds.sel(band=[1, 2, 3])
        alb = ds.sel(band=5)

        gdf.boundary.plot(ax=ax[i], color="grey", linewidth=1, linestyle='--',zorder=500)
        rgb.squeeze().plot.imshow(ax=ax[i])

        ax[i].contour(alb.x, alb.y, alb.values,
            levels=[0.15],
            colors='yellow',
            linewidths=0.25,
            zorder=600
            )
        ax[i].contour(alb.x, alb.y, alb.values,
            levels=[0.4],
            colors='tomato',
            linewidths=0.25,
            zorder=600
            )

        # hist plots:
        values = alb.values
        alb_low = values[(values < 0.4) & ~np.isnan(values)]
        alb_high = values[(values >= 0.4) & ~np.isnan(values)]
        # bins = np.arange(0.05, 0.45, 0.05)
            
        alb = values[~np.isnan(values)]
        bins = np.arange(0.05, 1.05, 0.05)
        # Calculate histogram
        counts, edges = np.histogram(alb, bins=bins)

        ax2[i].stairs(100*counts/len(alb), edges, linewidth=1, color='k')
        
        shaded_counts_dark = np.where(edges[:-1] < 0.4, counts, 0)
        shaded_counts_bright = np.where(edges[:-1] >= 0.4, counts, 0)
        # ax2[i, j].stairs(100*shaded_counts_dark/len(alb), edges, baseline=0, fill=True, color='grey', alpha=0.25)
        # ax2[i, j].stairs(100*shaded_counts_bright/len(alb), edges, baseline=0, fill=True, color='lightblue', alpha=0.25)
        ax2[i].set_xlim(0.04, 0.81)
        ax2[i].set_xticks(np.arange(0.1, 0.9, 0.1))
        ax2[i].axvline(0.4, color='tomato', linewidth=0.5, zorder=0)

        alb_median = np.median(alb)
        alb_low_median = np.median(alb_low)
        alb_high_median = np.median(alb_high)


        ax2[i].annotate(
                   f"median, all pixels: {alb_median:.2f}\n"
                   f"bare-ice: {alb_low_median:.2f}\n"
                   f"snow-covered: {alb_high_median:.2f}",
                xy=(0.97, 0.95),
                xycoords="axes fraction",
                ha="right",
                va="top",
                fontsize=9,
                bbox=dict(
                facecolor="white",
                alpha=0.7,
                edgecolor="none",
                boxstyle="round,pad=0.3"
                )   
            )   



        ax2[i].set_title(nm+', '+str(y))

        ax[i].set_title(y)
        
    for a in ax:
        a.set_xlabel('')
        a.set_ylabel('')

    if gl == 1284:
        # a.set_yticklabels('')
        # # a.set_xticklabels('')
        for a in ax:
            a.set_xticks([616000, 618000, 620000])
            a.set_yticks([5.111e6, 5.113e6, 5.115e6])
        for a in [ax[1], ax[2], ax[4], ax[5], ax[7], ax[8],]:
            a.set_yticklabels('')
        for a in ax[:-3]:
            a.set_xticklabels('')

        # gdf.boundary.plot(ax=a, color="grey", linewidth=1, zorder=500, linestyle='--', label='Outline '+ str(y_outline)+', '+str(y_area)+' km$^2$, Paul et al. 2020')
    

    for a in ax2.flatten():
        a.grid('both', linewidth=0.3, alpha=0.5)

    ax2[3].set_ylabel('% of valid pixels')
    ax2[7].set_xlabel('S2-derived albedo (bin width: 0.05)')


    contour_legenddark = Line2D([0], [0],color="yellow",linewidth=1.5,label="0.15")
    contour_legendsnow = Line2D([0], [0],color="tomato",linewidth=1.5,label="0.40")

    ax[0].legend(
    handles=[contour_legenddark, contour_legendsnow],
    loc="upper left",
    # facecolor="black",
    framealpha=0.6,
    # labelcolor="white"
    )

    if gl == 3063:
        fig.subplots_adjust(wspace=0.02, hspace=0.08)
    else:
        fig.subplots_adjust(wspace=0.0, hspace=0.14)

    ax[0].add_artist(ScaleBar(dx=1, location="lower right"))


    fig.savefig('figs/examples_darkice_'+str(gl)+'.png', dpi=200, bbox_inches='tight')
    fig2.savefig('figs/examples_darkicehist_'+str(gl)+'.png', dpi=200, bbox_inches='tight')

    plt.close()




# visual(gi_c3s, gls)
# nms = ['Gepatsch', 'Aletsch', 'Adamello', 'Forni']
# gls = [4384, 3073, 1284, 3036]

nms = ['Adamello']
gls = [1284]

for gl, nm in zip(gls, nms):
    visual_allyears(gi_c3s, gl, nm)


