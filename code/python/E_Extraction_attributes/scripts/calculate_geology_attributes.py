###===============================###===============================###
### Compute soil and geology attributes for TempER catchments   
### adapted from https://github.com/camels-ch/camels/blob/master/soil_attributes
### Giulia Bruno, SLF, giulia.bruno@slf.ch
### 22.12.2025
### Modified 23.01.2026 by Corinna Frank
###===============================###===============================###

import xarray as xr

from catchment_attributes.config import dir_processed,path_to_glim,path_to_pelletier
from catchment_attributes.utils import load_catchment_shapes,load_stations_as_geodataframe
from catchment_attributes.preprocessing import crop_dataset_to_shape_bbox
from catchment_attributes.attributes.geology import extract_depth_to_bedrock_catchments, extract_depth_to_bedrock_stations, extract_glim_on_catchments, extract_glim_on_stations


# Settings
glim_crs      = 'EPSG:4326'
pelletier_crs = 'EPSG:4326'
target_crs    = 'EPSG:3035' # aggregation will be done after reprojection to this CRS
path_out          = dir_processed / "geology_attributes.csv"
path_out_stations = dir_processed / "geology_attributes_station.csv"


# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()
stations = load_stations_as_geodataframe()

# prepare shape
catchment_shapes = catchment_shapes.to_crs(target_crs)


# -------------- Extract geology classes from GLIM -----------------

# Load GLIM raster
raster = xr.open_mfdataset(path_to_glim, # read raster
                        chunks={"x": "auto",'y':'auto'},
                        parallel=True,
                    )
# crop to bbox of catchment
raster = crop_dataset_to_shape_bbox (raster, catchment_shapes.to_crs(glim_crs), lon_name='x', lat_name='y', buffer=0.1)
if raster.rio.crs is None: raster = raster.rio.write_crs(glim_crs)

# Extract proportion of each lithological class
    
# catchment aggregates
geo, coverage = extract_glim_on_catchments (raster, catchment_shapes, raster_crs=glim_crs, target_crs=target_crs)
geo = geo.rename(columns={col:"geo_"+col for col in geo.columns})

# station
geo_stations = extract_glim_on_stations (raster, stations)


# -------------- Extract depth to bedrock -----------------

raster = xr.open_mfdataset(path_to_pelletier, # read raster
                        chunks={"x": "auto",'y':'auto'},
                        parallel=True,
                    )
# crop to bbox of catchment
raster = crop_dataset_to_shape_bbox (raster, catchment_shapes.to_crs(pelletier_crs), lon_name='x', lat_name='y', buffer=0.1)
if raster.rio.crs is None: raster = raster.rio.write_crs(pelletier_crs)

# catchment aggregates
depth_to_bedrock, coverage_pelletier = extract_depth_to_bedrock_catchments (raster, catchment_shapes, raster_crs=pelletier_crs, target_crs=target_crs)
geo = geo.join(depth_to_bedrock).astype('float32')
coverage = coverage.join(coverage_pelletier)

# station
depth_to_bedrock = extract_depth_to_bedrock_stations (raster, stations)
geo_stations = geo_stations.join(depth_to_bedrock.astype('float32'))


# --------------- Save to file -----------------

geo.sort_index().to_csv(path_out, header=True, index=True)
geo_stations.sort_index().to_csv(path_out_stations, header=True, index=True)

print('Saved geology attributes to:')
print(path_out)
print(path_out_stations)