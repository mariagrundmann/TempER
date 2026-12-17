import sys
import os
import numpy as np
import pandas as pd
import xarray as xr

import geopandas as gpd
import pyproj
import rasterio
import datetime as dt
from fnmatch import fnmatch
import re
import logging
import datetime


# load from passed variable
print(sys.argv)
if len(sys.argv) != 10:
    raise ValueError("Usage: python aggregate_cerra_per_year.py <path_to_stations> <variable> <start_year> <end_year> <station_crs> <id_name> <lon_name> <lat_name> <out_dir> <path_to_cerra>")

path_to_stations = sys.argv[1]
var = sys.argv[2] # implemented either tp, 2t, ssrd, sd(=swe), 10si, snow (=snow melt)
start_year,end_year = int(sys.argv[3]),int(sys.argv[4])
station_crs = sys.argv[5]
id_name = sys.argv[6]
lon_name = sys.argv[7]
lat_name = sys.argv[8]
out_dir = sys.argv[9]
path_to_cerra = sys.argv[10]


# Settings
overwrite = False # overwrites file if it already exists
years = np.arange(start_year,end_year+1)


# Definitions

# CERRA - Lambert Conformal Conic
ex = xr.open_dataset(r"./data/raw/cerra_orog.nc")
lcc_proj = pyproj.CRS.from_string(
    "+proj=lcc +lon_0={lon_0} +lat_0={lat_0} +lat_1={lat_1} +lat_2={lat_2} +x_0={x_0} +y_0={y_0} +R={R} +datum={datum} +units={units} +no_defs".format(
        lon_0=ex["Lambert_Conformal"].attrs["longitude_of_central_meridian"],
        lat_0=ex["Lambert_Conformal"].attrs["latitude_of_projection_origin"],
        lat_1=ex["Lambert_Conformal"].attrs["standard_parallel"],
        lat_2=ex["Lambert_Conformal"].attrs["standard_parallel"],
        x_0=ex["Lambert_Conformal"].attrs["false_easting"],
        y_0=ex["Lambert_Conformal"].attrs["false_northing"],
        R=ex["Lambert_Conformal"].attrs["earth_radius"],
        datum="WGS84",
        units="m",
    )
)

cerra_model_dict = {'2t':     'cerra',
                    '2t_mean':'cerra',
                    '2t_min': 'cerra',
                    '2t_max': 'cerra',
                    'ssrd':   'cerra',
                    '10si':   'cerra', # windspeed at 10m
                    '2r':     'cerra', # relative humidity at 2m
                    'tp':     'cerra-land',
                    'sd':     'cerra-land',
                    'snom':   'cerra-land',
                    'eva':    'cerra-land',
                   }

def prep_dataset_for_cliping (ds, crs):
    
    ds.rio.write_crs(crs, inplace=True)
    ds = ds.compute()
    # Set the spatial dimensions
    ds = ds.rio.set_spatial_dims(x_dim="x", y_dim="y")

    return ds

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

def load_cerra(
    path_to_cerra: str,
    variable: str = "2t",
    stat_level: str = "day",
    start_date: str = "2001-01-01",
    end_date: str = "2020-12-31",
    open_multifile: bool = True,
):
    """
    Parameters
    ----------
    path_to_cerra: path to CERRA data folder
    variable : variable to open from Cerra dataset
    stat_level: aggregation level of the Cerra dataset, it is available on daily and monthly basis
    start_date: start date of the period of interest
    end_date: end date of the period of interest
    open_multifile: uses xarray.open_mfdataset() which is much faster than xarray.open_dataset

    Returns
    -------
    stacked_ds: xarray dataset for variable over the selected period (start & end date) on the stat_level
    """

    ### open files
    # get filelist
    paths = [
        rf"{path_to_cerra}",
        rf"{path_to_cerra}/{variable}/"
        rf"{path_to_cerra}/{variable}/{stat_level}/native/",
        rf"{path_to_cerra}/cerra/original/{variable}/",
        rf"{path_to_cerra}/cerra-land/original/{variable}/",
    ]

    # choose path for variable based on the order of the previous list (i. e. paths)
    path = next((p for p in paths if os.path.isdir(p)), None)

    file, fullfile = open_files_for_time_period(
        directory=path,
        pattern=f'{variable}*.nc',
        start_date=start_date,
        end_date=end_date,
    )

    # open files according to input parameters
    # use multifile opener if passed True, it is much faster (default)
    if open_multifile == True:
        stacked_ds = xr.open_mfdataset(
            fullfile,
            chunks={"time": "auto"},
            data_vars="minimal",
            concat_dim="time",
            combine="nested",
            parallel=True,
        )

    # use classic opener if open-multifile is passed False
    else:
        # Initialize an empty list to store the datasets
        stacked_ds = []

        # Iterate over the file list
        for f in fullfile:
            # Open the file and load only the required variables
            ds = xr.open_dataset(f)
            ds = ds[
                [f'{variable}', "Lambert_Conformal"]
            ]  # Add other variables as needed

            # Append the dataset to the list
            stacked_ds.append(ds)

        # Concatenate the datasets along the time dimension
        stacked_ds = xr.concat(stacked_ds, dim="time")

    # drop the dimensions where index is only 1, e. g. height parameter
    stacked_ds = stacked_ds.squeeze()

    return stacked_ds

def open_files_for_time_period(
    directory: str, pattern: str = "*.nc", start_date: str = None, end_date: str = None
):
    """
    Open all files from a directory for a given time period, where a substring of the filename contains a date,
    including files in subdirectories of the given directory.

    Args:
        directory (str): The directory path to search for files.
        pattern (str): Filepattern to search for. The default is '*.nc' [str].
        start_date (str): The start date of the time period in 'YYYY-MM-DD' format.
        end_date (str): The end date of the time period in 'YYYY-MM-DD' format.

    Returns:
        file_paths (list): A list of full file paths within the specified time period.
        file_names (list): A list of file names within the specified time period,
    """

    file_paths = []
    file_names = []

    start_datetime = dt.datetime.strptime(start_date, "%Y-%m-%d")
    end_datetime = dt.datetime.strptime(end_date, "%Y-%m-%d")

    for root, _, files in os.walk(directory):
        for file in files:
            if fnmatch(file, pattern):
                file_path = os.path.join(root, file)
                file_date, date_pattern = extract_date_from_filename(file)
                if file_date is not None:
                    file_datetime = dt.datetime.strptime(file_date, date_pattern)
                    if start_datetime <= file_datetime <= end_datetime:
                        file_paths.append(file_path)
                        file_names.append(file)

    return file_names, file_paths

def extract_date_from_filename(filename):
    """
    Extracts a date string from a filename based on a flexible substring pattern.

    Args:
        filename (str): The filename to extract the date string from.

    Returns:
        file_date (str): The date in the filename substring
        date_style (str): The style of the date in the filename substring, e. g. '%Y' or '%Y-%m-%d'
    """
    date_patterns = [
        r"\d{4}",
        r"\d{4}\d{2}",
        r"\d{4}-\d{2}",
        r"\d{4}\d{2}\d{2}",
        r"\d{4}-\d{2}-\d{2}",
    ]  # Regular expression pattern for date string

    date_format_dict = {
        r"\d{4}": "%Y",
        r"\d{4}\d{2}": "%Y%m",
        r"\d{4}-\d{2}": "%Y-%m",
        r"\d{4}\d{2}\d{2}": "%Y%m%d",
        r"\d{4}-\d{2}-\d{2}": "%Y-%m-%d",
    }

    for date_pattern in date_patterns:
        match = re.search(date_pattern, filename)
        file_date = match.group(0)
        date_style = date_format_dict[date_pattern]
        if match is not None:
            return file_date, date_style

    return None


target_crs = lcc_proj # Cerra native CRS
original_crs = lcc_proj # CERRA

original_crs = lcc_proj # CERRA
if len(target_crs) == 0: target_crs = lcc_proj # Cerra native CRS

if not os.path.exists(out_dir): os.mkdir(out_dir)

# create logger file
logging.basicConfig(filename=os.path.join(out_dir,'log_point.txt'), level=logging.INFO)

print('Extracting for all Countries')
print('Years: %d-%d' % (min(years),max(years)))
print('Variable:',var)
print('Aggregating in',target_crs)

if var not in cerra_model_dict.keys(): raise ValueError(f"var must be one of {list(cerra_model_dict.keys())} but is '{var}'")
model = cerra_model_dict[var].replace("-", "")


# load station locations
meta = pd.read_csv(path_to_stations,usecols=[id_name,lon_name,lat_name]).set_index(id_name)
stations = gpd.GeoDataFrame(
    meta, geometry=gpd.points_from_xy(meta[lon_name], meta[lat_name]), crs=station_crs
)

    
print('Extract for %d catchments'%len(stations))
for i,year in enumerate(reversed(years)):
    
    print('Year:',year)
    
    start_time = datetime.datetime.now()
    logging.info(f"Loop {i} started at {start_time}")

    
    if target_crs==lcc_proj: crs_label='lcc'
    else: crs_label=str(target_crs).replace(':', '')
        
    path_to_output = os.path.join(out_dir, f'{model}_{var}_{year}_pointextract_{crs_label}.csv')
    print(path_to_output)
    if os.path.exists(path_to_output) and not overwrite: print('File already exists. Skip.'); continue

    # load Cerra from atmos
    cerra_data = load_cerra (path_to_cerra, var=var, year=year)
    if cerra_data is None: print('CERRA file not available. Skip.'); continue

    # pre-process
    print('Prepare raster for clipping')
    if 'Lambert_Conformal' in cerra_data.data_vars: cerra_data = cerra_data.drop_vars('Lambert_Conformal')
    cerra_data = prep_dataset_for_cliping (cerra_data.squeeze(), crs=original_crs)
    if not target_crs==original_crs: cerra_data = cerra_data.rio.reproject(target_crs)

    print('Extract point values')
    # print(cerra_data)
    df=[]
    for i in np.arange(0,len(stations)+1,1000):
        print(i,'-',i+1000)
        
        ts=sample_values_3D(
            data_array=cerra_data,
            point_geodataframe=stations.iloc[i:i+1000,].to_crs(target_crs),
            geometry_name = "geometry",
            var_name=var,
        )
        df.append(ts)
    df = pd.concat(df,axis=1)
    
    # save to file
    df.to_csv(path_to_output, index=True, index_label='date')
        
    end_time = datetime.datetime.now()
    logging.info(f"Loop {i} ended at {end_time}")
    logging.info(f"Duration {year}: {end_time - start_time}\n")

current_time = datetime.datetime.now()
logging.info(f"Combine all years. Started at {current_time}")

# combine all years
filenames=os.listdir(out_dir)
filenames=[f for f in filenames if f.endswith(f'_pointextract_{crs_label}.csv') and f.startswith(f'{model}_{var}')]
if len(filenames)>1:
    print('Found %d single files. Concatenate and Save.'%len(filenames))
    
    all_files = [pd.read_csv(os.path.join(out_dir,f),index_col=0, parse_dates=True) for f in filenames]
    df = pd.concat(all_files,axis=0).drop_duplicates().sort_index()
    df = df.loc[~df.index.duplicated(keep='first'), ]
    
    # save to file
    path_to_output = os.path.join(out_dir,f"{model}_{var}_{df.index[0].year}_{df.index[-1].year}_pointextract_{crs_label}.csv")
    df.to_csv(path_to_output, index=True, index_label='time')
    print('Saved as',path_to_output)
    
    # delete single files
    for f in filenames:
        os.remove(os.path.join(out_dir,f))
        
    current_time = datetime.datetime.now()
    logging.info(f"Combine all years. Ended at {current_time}")