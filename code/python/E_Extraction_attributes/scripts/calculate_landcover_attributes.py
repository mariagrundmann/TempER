###===============================###===============================###
###  NOTE:
###  We had the Corine landcover raster already saved on our servers 
###  and thus performed the extraction locally. Alternative extraction: 
###  Instead of downloading CLC, we recommend working on GoogleEarthEngine
###  and perform the extraction as reported in EStreams
###  (https://github.com/thiagovmdon/EStreams/blob/main/code/gee/estreams_landscape_attributes_landcover_gee.txt).
###===============================###===============================###


import os
import pandas as pd
from tqdm import tqdm

from catchment_attributes.config import dir_processed, path_to_corine, dir_rgi7, basin_id_name
from catchment_attributes.utils import load_catchment_shapes, load_stations_as_geodataframe
from catchment_attributes.attributes.landcover import load_corine, get_level_lookup_table, get_level_lookup_table, calculate_landcover_attributes, calculate_single_landcover_attributes, extract_glacier_cover_fraction, extract_corine_on_stations


corine_crs = 'EPSG:3035'
target_crs = 'EPSG:3035' # aggregation will be done after reprojection to this CRS
path_out          = dir_processed / "landcover_attributes.csv"
path_out_stations = dir_processed / "landcover_attributes_station.csv"


# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()
stations = load_stations_as_geodataframe()

# load Corine Landcover map of 2018 as dask
corine = load_corine (path_to_corine, crs=corine_crs)

lookup_level1 = get_level_lookup_table (level=1) # from raster values to level 1 classes
lookup_level2 = get_level_lookup_table (level=2) # from raster values to level 2 classes


#----- Catchment-level -----

rename_dict = {
    'clc_2018_1': 'lc_artif', # artificial surfaces is class 1
    'clc_2018_2': 'lc_agri', # agricultural areas is class 2
    'clc_2018_3': 'lc_seminat', # forest and seminatural areas is class 3
    'clc_2018_4': 'lc_wetl', # wetlands is class 4
    'clc_2018_5': 'lc_water', # water bodies is class 5

    'clc_2018_9': 'lc_na', # not available is class 9
    
    'clc_2018_31':'lc_forest', # forest is class 3.1
}

# loop over catchments
print('Calculating landcover attributes for %d catchments'%len(catchment_shapes))
for count,temper_id in (pbar := tqdm(enumerate(catchment_shapes[basin_id_name].values), total=len(catchment_shapes))):
    pbar.set_description(temper_id)

    shape = catchment_shapes.loc[catchment_shapes[basin_id_name]==temper_id]

    # landcover attributes from level 1
    landcover_basin = calculate_landcover_attributes (shape, corine, corine_crs, lookup_level1, target_crs)

    # forest cover from level 2
    forest_basin = calculate_single_landcover_attributes (shape, corine, corine_crs, 
                                                      classes_to_keep=31, lookup=lookup_level2, target_crs=target_crs
                                                      )['clc_2018_31'] # forest is class 3.1
    
    landcover_basin = pd.concat([landcover_basin,forest_basin], axis=1)

    # rename columns
    landcover_basin = landcover_basin.rename(columns=rename_dict)

    # set ID as index
    landcover_basin = landcover_basin.set_index([[temper_id]])
    
    # save to csv (append new line if already exists)
    landcover_basin.to_csv(path_out, index=True, index_label=basin_id_name, 
                           mode='a' if count>0 else 'w', 
                           header=not os.path.exists(path_out) or count==0)


# add glacier covered fraction from RGI7
glacier_fraction = extract_glacier_cover_fraction (catchment_shapes, dir_rgi7=dir_rgi7)

landcover = pd.read_csv(path_out, index_col=0)
landcover.join(glacier_fraction).sort_index().to_csv(path_out, index=True, index_label=basin_id_name)


#----- Station-level -----

print('\nCalculating landcover attributes for %d stations'%len(stations))
landcover_stations = extract_corine_on_stations (raster=corine.band_data, stations=stations.to_crs(corine_crs), lookup=lookup_level1)

landcover_stations.sort_index().to_csv(path_out_stations, index=True, index_label=basin_id_name)


print('Saved landcover attributes to:')
print(path_out)
print(path_out_stations)