import pandas as pd
import xarray as xr
import geopandas as gpd

from exactextract import exact_extract 

from catchment_attributes.config import path_to_glim_classes, basin_id_name
from catchment_attributes.preprocessing import polygon_coverage_ratio, sample_values_2D


# load look up table
geol_classes = pd.read_csv(path_to_glim_classes, sep=";",header=0) 

def extract_glim_on_catchments (raster:xr.DataArray, catchment_shapes:gpd.GeoDataFrame, raster_crs:str, target_crs:str):

    # prepare raster
    print('reproject raster')
    if not raster.rio.crs==target_crs: raster = raster.rio.reproject(target_crs)
    
    df = exact_extract(
        raster, 
        catchment_shapes, 
        ["unique", "frac"], 
        include_cols=basin_id_name, 
        output='pandas',
        progress=True
        )
    df = df.explode(['unique', 'frac'])
    
    categories = pd.DataFrame({'unique': range(1, geol_classes.shape[0]+1)}) # Ensure categories go from 1 to number of categories
    id_order = df[basin_id_name].drop_duplicates() # to preserve catchments order when widening the dataframe
    df_wide = (
        df
        .pivot(index='unique', columns=basin_id_name, values='frac')
        .reindex(columns=id_order)
        .reset_index()
    )
    df_wide = ( # Right join with categories to ensure all values exist
        categories
        .merge(df_wide, on='unique', how='left')
        .sort_values('unique')
    )
    df_wide = df_wide.drop(columns='unique') # Remove columns not needed later
    df_wide = df_wide.fillna(0.) # Put zeros for classes not in the catchments 
    
    df_geol = df_wide.T.astype('float32')
    df_geol.columns = geol_classes['xx']
    df_geol.index.name = basin_id_name

    print('Calculate coverage')
    coverage = polygon_coverage_ratio(catchment_shapes, raster)
    coverage = pd.DataFrame({'coverage_ratio_glim': coverage}, index=catchment_shapes[basin_id_name])

    return df_geol, coverage

def extract_glim_on_stations (raster:xr.DataArray, stations:gpd.GeoDataFrame):

    assert stations.crs==raster.rio.crs, "CRS of stations and raster must match. Raster CRS: {}, Stations CRS: {}".format(raster.rio.crs, stations.crs)

    var = list(raster.data_vars)[0] if len(raster.data_vars)==1 else None
    
    df = sample_values_2D(
        data_array=raster[var],
        point_geodataframe=stations,
        geometry_name = "geometry",
        var_name=var,
    )[var].rename('geo')

    # replace class number with name
    df_geol = df.replace({i:c for i,c in zip(geol_classes['Value_'],geol_classes['xx'])})

    return df_geol.to_frame()


def extract_depth_to_bedrock_catchments (raster:xr.DataArray, catchment_shapes:gpd.GeoDataFrame, raster_crs:str, target_crs:str):
    
    # prepare raster
    print('reproject raster')
    if not raster.rio.crs==target_crs: raster = raster.rio.reproject(target_crs)

    depth_to_bedrock = exact_extract(
        raster.squeeze(), 
        catchment_shapes, 
        ["mean"], 
        include_cols=basin_id_name, 
        output='pandas', 
        progress=True
    ).set_index(basin_id_name).rename(columns={'mean':'bedr_depth'})

    print('Calculate coverage')
    coverage = polygon_coverage_ratio(catchment_shapes, raster)
    coverage = pd.DataFrame({'coverage_ratio_pelletier': coverage}, index=catchment_shapes[basin_id_name])

    return depth_to_bedrock,coverage
    

def extract_depth_to_bedrock_stations (raster:xr.DataArray, stations:gpd.GeoDataFrame):
    
    assert stations.crs==raster.rio.crs, "CRS of stations and raster must match. Raster CRS: {}, Stations CRS: {}".format(raster.rio.crs, stations.crs)

    var = list(raster.data_vars)[0] if len(raster.data_vars)==1 else None
    depth_to_bedrock = sample_values_2D(
        data_array=raster[var],
        point_geodataframe=stations,
        geometry_name = "geometry",
        var_name=var,
    )[var].rename('bedr_depth')

    return depth_to_bedrock