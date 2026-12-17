###===============================###===============================###
### Compute soil and geology attributes for TempER catchments   
### adapted from https://github.com/camels-ch/camels/blob/master/soil_attributes
### Giulia Bruno, SLF, giulia.bruno@slf.ch
### 22.12.2025
### Modified 23.01.2026 by Corinna Frank
###===============================###===============================###

import pandas as pd
import numpy as np

from catchment_attributes.config import dir_processed, basin_id_name
from catchment_attributes.utils import load_catchment_shapes,load_stations_as_geodataframe
from catchment_attributes.attributes.soil import extract_soilgrids_on_catchments,extract_soilgrids_on_stations


# Settings
raster_crs = 'EPSG:4326'
target_crs = 'EPSG:3035' # aggregation will be done after reprojection to this CRS
path_out          = dir_processed / "soil_attributes.csv"
path_out_stations = dir_processed / "soil_attributes_station.csv"


# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()
stations = load_stations_as_geodataframe()

# prepare shape
catchment_shapes = catchment_shapes.to_crs(target_crs)


print('Calculate for %d catchments'%len(catchment_shapes))

# loop over countries (to save memory)
countries=[i[:2] for i in catchment_shapes[basin_id_name].values]
soil=[]
soil_stations=[]
i=0
for chunk in np.unique_counts(countries).counts:
    
    print('Processing catchments %d to %d'%(i,i+chunk))
    catchment_shapes_subset = catchment_shapes.iloc[i:i+chunk,]
    stations_subset = stations.loc[catchment_shapes_subset[basin_id_name].values,]
    print(catchment_shapes_subset[basin_id_name].values)
    i+=chunk
    
    
    soil.append(
        extract_soilgrids_on_catchments (catchment_shapes_subset, raster_crs, target_crs)
        )

    soil_stations.append(
        extract_soilgrids_on_stations (stations_subset, catchment_shapes, raster_crs)
        )

soil = pd.concat(soil, axis=0)
soil_stations = pd.concat(soil_stations, axis=0)


# --------------- Save to file -----------------

soil.astype('float32').sort_index().to_csv(path_out, header=True, index=True)
soil_stations.astype('float32').sort_index().to_csv(path_out_stations, header=True, index=True)

print('Saved soil attributes to:')
print(path_out)
print(path_out_stations)