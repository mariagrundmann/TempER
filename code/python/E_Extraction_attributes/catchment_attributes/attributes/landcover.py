import os
import numpy as np
import pandas as pd
import xarray as xr
from typing import Union
from pathlib import Path

import geopandas as gpd
import exactextract
from shapely.geometry import Point

from catchment_attributes.config import basin_id_name
from catchment_attributes.preprocessing import crop_dataset_to_shape_bbox, calculate_catchment_area, load_landcover_lut, sample_values_2D


def load_corine (path_to_corine:str, crs:str) -> xr.Dataset:

    # load Corine Landcover map of 2018
    corine = xr.open_mfdataset(
                            path_to_corine,
                            chunks={"x": "auto",'y':'auto'},
                            parallel=True,
                        ).rio.write_crs(crs)
    return corine
    
def get_level_lookup_table (level:int) -> dict:
    if not level in [1,2,3]: raise ValueError(f"level must be 1, 2, or 3 but is {level}")

    # load classes lookup table
    lc_classes = load_landcover_lut()
    if level==1: denominator = 100
    elif level==2: denominator = 10
    elif level==3: denominator = 1
    lc_classes[f'level{level}'] = np.floor(lc_classes['class']/denominator).astype(int)
    
    # lookup table of pixel values to the level
    lookup = lc_classes.set_index('index')[f'level{level}'].to_dict()
    # lookup[44] = np.nan # NODATA class

    return lookup

def calculate_landcover_attributes (shape:gpd.GeoDataFrame, corine:xr.Dataset, corine_crs:str, lookup:dict, target_crs:str) -> pd.DataFrame:

    lc = _precrop_corine(shape,corine,corine_crs)
    lc = _map_class_values (lc, lookup)
    if lc is None: # Catchment not covered by CORINE landcover
        return pd.DataFrame({f'clc_2018_{c}':[np.nan] for c in set(lookup.values())}, index=[0])
    df = _get_landcover_perc_from_corine (shape, lc, corine_crs, target_crs, set(lookup.values()))
    
    return df

def calculate_single_landcover_attributes (shape:gpd.GeoDataFrame, corine:xr.Dataset, corine_crs:str, classes_to_keep:Union[int,list[int]], lookup:dict, target_crs:str) -> pd.DataFrame:

    if not type(classes_to_keep)==list: classes_to_keep = [classes_to_keep]
    classes = classes_to_keep
    classes.extend([44])
    
    lc = _precrop_corine(shape,corine,corine_crs)
    if lc is None: # Catchment not covered by CORINE landcover
        return pd.DataFrame({f'clc_2018_{c}':[np.nan] for c in classes}, index=[0])
    
    lc = _map_class_values (lc, lookup)
    lc = _filter_for_class (lc, classes_to_keep) # forest is level 3.1
    
    df = _get_landcover_perc_from_corine (shape, lc, corine_crs, target_crs, classes)
    
    return df

def extract_corine_on_stations (raster:xr.DataArray, stations:gpd.GeoDataFrame, lookup:dict):

    assert stations.crs==raster.rio.crs, "CRS of stations and raster must match. Raster CRS: {}, Stations CRS: {}".format(raster.rio.crs, stations.crs)
    
    df = sample_values_2D(
        data_array = raster,
        point_geodataframe = stations,
        geometry_name = "geometry",
        var_name="lc",
    )

    # change class values to specific level values
    mapper = np.vectorize(lambda v: lookup.get(v, v))
    df = pd.DataFrame(df['lc'].apply(mapper))

    return df

def _filter_for_class (lc:xr.Dataset, classes_to_keep:Union[int,list[int]]):
    # only keep certain class and set all others to Nan
    if not type(classes_to_keep)==list: classes_to_keep = [classes_to_keep]
    # set to Nan
    band_data = lc['band_data'].compute()
    band_data = band_data.where(band_data.isin(np.array(classes_to_keep, dtype='float')), other=44).astype('int') # set Nan to 44, which is the Landcover value for NODATA
    lc['band_data'] = band_data
    
    return lc

def _precrop_corine (shape:gpd.GeoDataFrame, corine:xr.Dataset, corine_crs:str) -> xr.Dataset:
    
    # crop to bbox of catchment
    lc = crop_dataset_to_shape_bbox (corine, shape.to_crs(corine_crs), lon_name='x', lat_name='y', buffer=0.01e6)
    if len(lc['band_data'].values.flatten())==0: print('Catchment not covered by CORINE landcover'); return
    
    return lc

def _map_class_values (lc:xr.Dataset, lookup:dict) -> xr.Dataset:
    
    # change class values to specific level values
    mapper = np.vectorize(lambda v: lookup.get(v, v))
    band_data = lc['band_data'].compute()
    band_data = band_data.where(band_data.isin(np.array(list(lookup.keys()),dtype='float')), other=44).astype('int') # set Nan and all other weird values to 44, which is the Landcover value for NODATA
    lc['band_data'] = xr.apply_ufunc(mapper, band_data)
    
    return lc

def _get_landcover_perc_from_corine (shape:gpd.GeoDataFrame, corine:xr.Dataset, corine_crs:str, target_crs:str, classes:list):
    
    # prepare raster
    lc = corine.rio.write_crs(corine_crs)
    if not lc.rio.crs==target_crs: lc = lc.rio.reproject(target_crs)
    
    # prepare shape
    shape = shape.to_crs(target_crs)

    # loop over level classes, aggregate per class
    landcover_basin={}
    for c in classes:

        # extract % of class in shape
        ds_clipped = exactextract.exact_extract(rast=(lc==c).astype('float').squeeze(), vec=shape, ops=["mean"],
                                            output='pandas', progress=False,
        )
        landcover_basin[f'clc_2018_{c}'] = ds_clipped["mean"]

    return pd.DataFrame(landcover_basin, index=[0])#.round(4)


def extract_glacier_cover_fraction (catchment_shapes:gpd.GeoDataFrame, dir_rgi7:str)->pd.DataFrame:
    """Counting a glacier when its centroid falls into the catchment shape. Then use its full area to calculate the total glacier area in the catchment."""

    dir_rgi7 = Path(dir_rgi7) / 'glacier'

    # Load RGI centroid coordinates

    rgi=[]
    regions = [i for i in os.listdir(dir_rgi7) if (dir_rgi7 / i).is_dir()]
    # loop over region folders (need: 11_central_europe, 08_scandinavia, 12_caucasus_middle_east, 06_iceland, 07_svalbard_jan_mayen)
    for region in regions:
        df = pd.read_csv(dir_rgi7 / region / f"{region}-attributes.csv")
        rgi.append(df)
    rgi = pd.concat(rgi,axis=0)

    # Make a GeoDataFrame of glacier centroids
    geometry = [Point(xy) for xy in zip(rgi['cenlon'], rgi['cenlat'])]
    glacier_centroids = gpd.GeoDataFrame(rgi[['rgi_id','cenlon','cenlat','area_km2']], geometry=geometry, crs="EPSG:4326")

    # Spatial join of catchment shapes and glacier centroids
    if not catchment_shapes.crs==glacier_centroids.crs: glacier_centroids = glacier_centroids.to_crs(catchment_shapes.crs)
    joined = gpd.sjoin(glacier_centroids, catchment_shapes, how="right", predicate="within")

    # get catchment area
    catchment_shapes['area_calc_km2'] = calculate_catchment_area(catchment_shapes)
    
    # Calculate glacier cover %
    total_glacier_area = joined.groupby(basin_id_name)['area_km2'].sum().rename('total_glacier_area')
    catchment_shapes = catchment_shapes.join(total_glacier_area, how='left', on=basin_id_name).set_index(basin_id_name)
    glacier_fraction = catchment_shapes['total_glacier_area'] / catchment_shapes['area_calc_km2']
    glacier_fraction = glacier_fraction.rename('glac_frac').round(4)

    assert (glacier_fraction <= 1).all(), "Glacier fraction is sometimes larger than 1."

    return glacier_fraction