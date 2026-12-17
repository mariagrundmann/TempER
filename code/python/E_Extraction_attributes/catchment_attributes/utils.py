import pandas as pd
from typing import Union

import geopandas as gpd

from catchment_attributes.config import path_to_catchments_shapes,path_to_meta,lon_name,lat_name,basin_id_name


def load_catchment_shapes () -> gpd.GeoDataFrame:
    # load catchment shapes
    if len(gpd.list_layers(path_to_catchments_shapes))>1:
        catchment_shapes = gpd.read_file(path_to_catchments_shapes,layer='catchments')
    else:
        catchment_shapes = gpd.read_file(path_to_catchments_shapes)
    return catchment_shapes.sort_values(by=basin_id_name)


def load_stations_as_geodataframe () -> gpd.GeoDataFrame:
    # load station locations
    meta = pd.read_csv(path_to_meta,usecols=[basin_id_name,lon_name,lat_name]).set_index(basin_id_name)
    stations = gpd.GeoDataFrame(
        meta, geometry=gpd.points_from_xy(meta[lon_name], meta[lat_name]), crs="EPSG:4326"
    )
    return stations


def m3s_to_mmday(m3s, area_km2):
    # turn a series of discharge in m3/s into mm/day
    scaling = (60*60*24) * 1e3 / (area_km2*1e6)
    return m3s * scaling
