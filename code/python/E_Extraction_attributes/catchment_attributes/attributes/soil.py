import numpy as np
import pandas as pd
import xarray as xr
import geopandas as gpd

from exactextract import exact_extract 
from scipy.interpolate import griddata

from catchment_attributes.config import path_to_soilgrids_singlelayer,path_to_soilgrids_multilayer, basin_id_name
from catchment_attributes.preprocessing import crop_dataset_to_shape_bbox, polygon_coverage_ratio, sample_values_2D


layers = ('sl1', 'sl2', 'sl3', 'sl4', 'sl5', 'sl6', 'sl7')
depths = [0, 0.05, 0.15, 0.30, 0.60, 1, 2] # depths [m]
variables = ('SNDPPT', 'SLTPPT', 'CLYPPT', 'ORCDRC', 'AWCh1', 'BDRICM')  # percentage of sand, silt, clay, OC, total available water content, root depth
rename_dict = {'SNDPPT':'sand_frac', 'SLTPPT':'silt_frac', 'CLYPPT':'clay_frac', 'ORCDRC':'oc_frac', 'AWCh1':'awc', 'BDRICM':'root_depth'}  # percentage of sand, silt, clay, OC, total available water content, root depth


def extract_soilgrids_on_catchments (catchment_shapes:gpd.GeoDataFrame, raster_crs:str, target_crs:str):

    assert catchment_shapes.crs==target_crs, "CRS of catchments and target CRS must match. Catchments CRS: {}, Target CRS: {}".format(catchment_shapes.crs, target_crs)

    # initialize output dataframe for soil properties
    df = pd.DataFrame(columns=variables, index=catchment_shapes[basin_id_name]) 

    # loop over soil variables
    for vv in variables:
        
        print("working on " + vv)
    
        raster = _load_soilgrids_raster(vv)
        raster = _crop_and_reproject_raster (raster, catchment_shapes, raster_crs, target_crs)


        # only for variables with multiple layers
        if vv not in ['BDRICM']:
            raster = _calculate_weighted_average (raster)
                   
        # extract catchment average
        df[vv] = exact_extract(raster.squeeze(), catchment_shapes,
                                ops=["mean"], include_cols=basin_id_name, 
                                output='pandas', progress=True,
        ).set_index(basin_id_name)
    
    df = _convert_output_units (df)
    # rename variables
    df.rename(columns=rename_dict, inplace=True)

    print('Calculate coverage')
    raster = _load_singlelayer_raster(path_to_soilgrids_singlelayer.replace("VAR",vv))
    raster = _crop_and_reproject_raster (raster, catchment_shapes, raster_crs, target_crs)

    coverage = polygon_coverage_ratio(catchment_shapes, raster)
    coverage = pd.DataFrame({'soil_cov': coverage}, index=catchment_shapes[basin_id_name])

    df = df.join(coverage, how='outer')
    
    return df

def extract_soilgrids_on_stations (stations:gpd.GeoDataFrame, catchment_shapes:gpd.GeoDataFrame, raster_crs:str):
    
    assert stations.crs==raster_crs, "CRS of stations and raster must match. Raster CRS: {}, Stations CRS: {}".format(raster_crs, stations.crs)

    # initialize output dataframe for soil properties
    df = pd.DataFrame(columns=variables, index=stations.index) 

    # loop over soil variables
    for vv in variables:
        
        print("working on " + vv)

        raster = _load_soilgrids_raster(vv)
        raster = _crop_and_reproject_raster (raster, catchment_shapes, raster_crs)

        # only for variables with multiple layers
        if vv not in ['BDRICM']:
            raster = _calculate_weighted_average (raster)

        var=list(raster.data_vars)[0] if len(raster.data_vars)==1 else None
        
        # interpolate over lakes
        # raster = raster.compute() # chunking not needed anymore
        print('Interpolate over lakes')
        raster[var] = _interp2d_griddata(raster[var].squeeze(), method="linear")

        print('Sample points from raster')
        df[vv] = sample_values_2D(
            data_array=raster[var],
            point_geodataframe=stations,
            geometry_name = "geometry",
            var_name=var,
        )[var].rename(vv)

    df = _convert_output_units (df)
    # rename variables
    df.rename(columns=rename_dict, inplace=True)

    return df

def _load_soilgrids_raster (var:str):

    if var in ['BDRICM']:  # variables with single layer
        raster = _load_singlelayer_raster(path_to_soilgrids_singlelayer.replace("VAR",var))
        
    else: # variables with multiple layers
        filepaths_ml_all = [path_to_soilgrids_multilayer.replace("VAR",var).replace("LAYER",ll) for ll in layers]
        raster = _load_multilayer_raster(filepaths_ml_all)
    
    return raster

def _load_singlelayer_raster (path_to_raster:str):
    raster = xr.open_mfdataset(path_to_raster,
                            chunks={"x": "auto",'y':'auto'},
                            parallel=True,
                       )
    return raster

def _load_multilayer_raster (path_to_raster:str):

    raster = xr.open_mfdataset(path_to_raster, # open_mfdataset with combine nested
                chunks={"x": "auto",'y':'auto'},
                concat_dim="band",
                combine="nested",
                parallel=True,
            )
    return raster

def _crop_and_reproject_raster (raster:xr.DataArray, catchment_shapes:gpd.GeoDataFrame, raster_crs:str, target_crs:str=None):
    
    # crop to bbox of catchment
    pixel_size = max(raster.rio.resolution())
    raster = crop_dataset_to_shape_bbox (raster, catchment_shapes.to_crs(raster_crs), lon_name='x', lat_name='y', buffer=2*pixel_size)

    # optinally reproject raster
    if target_crs is not None:
        print('reproject raster')
        if raster.rio.crs is None: raster = raster.rio.write_crs(raster_crs)
        if not raster.rio.crs==target_crs: raster = raster.rio.reproject(target_crs)
    
    return raster

def _calculate_weighted_average (raster:xr.DataArray):
    
    mask = raster[list(raster.data_vars)[0]].isel(band=0).notnull() # used later to re-set NA values
    
    # make weighted average with trapezoidal integration
    raster = raster.fillna(0) # set all NA to 0 so that we can integrate over all layers
    raster = raster.assign_coords(band=np.asarray(depths))
    raster = 0.5*raster.integrate("band")
    # reinstantiate Nan
    raster = raster.where(mask)

    return raster

def _convert_output_units (df):
    # convert outputs to desired units
    df['ORCDRC'] = df['ORCDRC']/10 # permille to percentage
    df['AWCh1'] = df['AWCh1']/100*1000 # m^3/m^3 *100 to m
    df['BDRICM'] = df['BDRICM']/100 # cm to m

    # percentages to fractions [0,1]
    for vv in ['SNDPPT', 'SLTPPT', 'CLYPPT', 'ORCDRC']:
        df[vv] = df[vv] / 100
    
    return df

def _interp2d_griddata(da: xr.DataArray, method="linear"):
    """
    2D interpolation over (y, x) using scipy.interpolate.griddata.
    Only fills NaN/missing points -- known points are left untouched,
    which avoids re-solving the triangulation for cells that don't need it.
    """
    y = da["y"].values
    x = da["x"].values
    Y, X = np.meshgrid(y, x, indexing="ij")

    values = da.values
    mask = np.isfinite(values)
    missing = ~mask

    if not missing.any():
        return da.copy()  # nothing to fill

    points = np.column_stack((Y[mask], X[mask]))
    vals = values[mask]
    target_points = np.column_stack((Y[missing], X[missing]))

    filled_values = griddata(points, vals, target_points, method=method)

    out = values.copy()
    out[missing] = filled_values

    return xr.DataArray(
        out, coords=da.coords, dims=da.dims, attrs=da.attrs, name=da.name
    )