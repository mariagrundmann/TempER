import numpy as np
import pandas as pd
import xarray as xr

import geopandas as gpd
import rasterio
from exactextract import exact_extract

from catchment_attributes.config import path_to_corine_lookup_table


def prep_dataset_for_cliping (ds, crs):
    
    ds.rio.write_crs(crs, inplace=True)
    ds = ds.compute()
    # Set the spatial dimensions
    ds = ds.rio.set_spatial_dims(x_dim="x", y_dim="y")

    return ds


def crop_dataset_to_shape_bbox (ds, gda:gpd.GeoSeries, lon_name='x', lat_name='y', buffer=7e3):
    
    # Determine the rough bounds of the GeoDataSeries
    minx, miny, maxx, maxy = gda.total_bounds
    # add buffer
    minx, miny, maxx, maxy = minx-buffer, miny-buffer, maxx+buffer, maxy+buffer
    
    # Crop the netCDF data to the bounding box
    #cropped_ds = ds.sel(y=slice(miny, maxy), x=slice(minx, maxx))

    mask_lon = (ds[lon_name] >= minx) & (ds[lon_name] <= maxx)
    mask_lat = (ds[lat_name] >= miny) & (ds[lat_name] <= maxy)

    cropped_ds = ds.where(mask_lon, drop=True) # for dask arrays it is better to have the masks applied separate
    cropped_ds = cropped_ds.where(mask_lat, drop=True) # for dask arrays it is better to have the masks applied separate
    
    return cropped_ds
    

def polygon_coverage_ratio(gdf: gpd.GeoDataFrame, raster: xr.Dataset, geom_col: str = "geometry") -> np.ndarray:
    """
    Return an array with one value per polygon: fraction of polygon area covered by valid raster data.
    Ratios are in [0,1]. Works even if polygons extend beyond the raster extent.

    Parameters
    ----------
    gdf : GeoDataFrame
        Polygons to evaluate.
    raster : rioxarray Dataset
        Raster with defined CRS.
    geom_col : str
        Name of the geometry column in gdf.

    Returns
    -------
    np.ndarray
        Coverage ratios (0..1) aligned with gdf.index.
    """
    # Ensure CRS compatibility
    if gdf.crs is None:
        raise ValueError("GeoDataFrame has no CRS.")
    if raster.rio.crs is None:
        raise ValueError("Raster has no CRS.")
    if gdf.crs != raster.rio.crs:
        gdf = gdf.to_crs(raster.rio.crs)

    # Create a "data mask" value array: 1 where data is valid, 0 where nodata
    data_mask = xr.where(raster.notnull(),1.,0.).astype(np.float32)

    out = exact_extract(
                data_mask,  # the mask raster (1 for data, 0 for nodata)
                gdf[[geom_col]],  # only geometry is needed
                ops=["mean"],
                output="pandas"
            )

    ratios = out["mean"].to_numpy()

    return ratios


def calculate_catchment_area (catchment_shapes:gpd.GeoDataFrame)->pd.Series:
    """Calculate catchment area in km2 from catchment shapefiles"""
    
    area_crs = 'EPSG:3035' # use this CRS to get areas in m2
    area = catchment_shapes.to_crs(area_crs).area.div(1e6) # from m2 to km2

    return area


def load_landcover_lut():
    """
    Parameters
    ----------
    name : name of the landcover product, should be in datacube params under landcover_files

    -------
    lut: look up table of the classes of the landcover product
    """
    lut = pd.read_csv(
        path_to_corine_lookup_table,
        header=None,
        names=["class", "red", "green", "blue", "vals", "name"],
        index_col=None,
    )
    lut = lut.reset_index()

    return lut


def sample_values_2D(
    data_array: xr.DataArray = None,
    point_geodataframe: gpd.GeoDataFrame = None,
    geometry_name: str = "geometry",
    var_name: str = None,
):
    """
    Parameters
    ----------
    data_array : Data array from which point values should be extracted
    point_geodataframe: geodataframe to which the values should be appended
    geometry_name: name of the geopandas geometry series which contains the points to extract values from, i. e. Points(X-coord, Y-coord)
    var_name: name of the variable which is extracted, i. e. variable name of data_array

    -------
    point_geodataframe : returns the input geodataframe with additonal column containing the values at the passed points
    """

    # reduce dimensions which are only one, e. g. height in CERRA
    if np.min(data_array.shape) == 1:
        data_array = data_array.squeeze()

    # use only valid geometries
    point_geodataframe = point_geodataframe[point_geodataframe[geometry_name].is_valid]

    # Get the indexers from the poiint geodataframe, and create the indexers for the DataArray:
    x_indexer = xr.DataArray(point_geodataframe[geometry_name].x, dims=["point"])
    y_indexer = xr.DataArray(point_geodataframe[geometry_name].y, dims=["point"])

    values = data_array.sel(x=x_indexer, y=y_indexer, method="nearest") # even points not covered by the raster get values due to method='nearest'

    # set Nan for points not covered by the raster
    xmin, xmax = sorted([float(data_array.x.min()), float(data_array.x.max())])
    ymin, ymax = sorted([float(data_array.y.min()), float(data_array.y.max())])
    inside = (
        (point_geodataframe[geometry_name].x >= xmin) &
        (point_geodataframe[geometry_name].x <= xmax) &
        (point_geodataframe[geometry_name].y >= ymin) &
        (point_geodataframe[geometry_name].y <= ymax)
        )
    # outside raster extent
    values = values.where(inside.values)
    # nodata values
    nodata = data_array.rio.nodata
    if nodata is not None:
        values = values.where(values != nodata)

    point_geodataframe[var_name] = values

    return point_geodataframe


def sample_values_3D(
    data_array: xr.DataArray = None,
    point_geodataframe: gpd.GeoDataFrame = None,
    geometry_name: str = "geometry",
    var_name: str = None,
):
    """
    Like sample_values_2D but for datasets with additional dimension, e.g. time.

    Parameters
    ----------
    data_array : Data array from which point values should be extracted
    point_geodataframe: geodataframe to which the values should be appended
    geometry_name: name of the geopandas geometry series which contains the points to extract values from, i. e. Points(X-coord, Y-coord)
    var_name: name of the variable which is extracted, i. e. variable name of data_array

    -------
    values : returns a new dataframe with dimensions (time,point), point is the index of the point_geodataframe
    """
    data_array = data_array.drop_vars(
        lambda x: [v for v, da in x.variables.items() if not da.ndim]
    )  # drop empty variables
    if len(data_array.data_vars) > 1:
        raise NotImplementedError(
            "Dataset contains several variables. Currently this function only supports single-variable data arrays. Consider looping over the variables separately."
        )

    # reduce dimensions which are only one, e. g. height in CERRA
    data_array = data_array.squeeze()

    # use only valid geometries
    point_geodataframe = point_geodataframe[point_geodataframe[geometry_name].is_valid]

    # Get the indexers from the poiint geodataframe, and create the indexers for the DataArray:
    x_indexer = xr.DataArray(point_geodataframe[geometry_name].x, dims=["point"])
    y_indexer = xr.DataArray(point_geodataframe[geometry_name].y, dims=["point"])

    values = data_array.sel(x=x_indexer, y=y_indexer, method="nearest")
    values = (
        values.reset_coords(drop=True).to_dataframe().unstack(level="point")[var_name]
    )

    # Determine raster bounds so we can mask out points that fall outside them
    x_min, x_max = float(data_array.x.min()), float(data_array.x.max())
    y_min, y_max = float(data_array.y.min()), float(data_array.y.max())
    # Reinstate NaN for points that are not actually covered by the raster
    out_of_bounds = (
        (x_indexer < x_min)
        | (x_indexer > x_max)
        | (y_indexer < y_min)
        | (y_indexer > y_max)
    )
    oob_points = point_geodataframe.index[out_of_bounds.values]
    if len(oob_points) > 0:
        values.loc[:, oob_points] = np.nan

    # nodata values
    # Try to determine the nodata value, e.g. from rioxarray or common attrs
    nodata = None
    try:
        nodata = data_array.rio.nodata
    except AttributeError:
        pass
    if nodata is None:
        nodata = data_array.attrs.get(
            "_FillValue", data_array.attrs.get("missing_value")
        )
    # Reinstate NaN for points sampled at a nodata pixel
    if nodata is not None and not (isinstance(nodata, float) and np.isnan(nodata)):
        values = values.mask(values == nodata)

    return values  # dataframe of (time,point)