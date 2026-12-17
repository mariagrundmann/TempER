# | Attribute            | Unit                                         | Source                                    |
# | -------------------- | -------------------------------------------- | ----------------------------------------- |
# | Number of lakes      | -                                            | HydroLakes                                |
# | Number of reservoirs | -                                            | Georeferenced global  Dams and Reservoirs |
# | Number of dams       | -                                            | Georeferenced global  Dams and Reservoirs |
# | Area of lakes        | km^2                                         | HydroLakes                                |
# | Area of reservoires  | km^2                                         | Georeferenced global  Dams and Reservoirs |
# | Volume reservoirs    | million cubic meters (1 mcm = 0.001 km^3)    | Georeferenced global  Dams and Reservoirs |
# | Volume lakes         | million cubic meters (1 mcm = 0.001 km^3)    | HydroLakes                                |

import numpy as np
import pandas as pd
from tqdm import tqdm
import geopandas as gpd

from catchment_attributes.config import dir_processed,path_to_hydrolakes,path_to_geodar_res,path_to_geodar_dam, basin_id_name
from catchment_attributes.utils import load_catchment_shapes, load_stations_as_geodataframe

path_out = dir_processed / "lake_attributes.csv"

# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()
stations = load_stations_as_geodataframe()

# load HydroLAKES
hydrolakes = gpd.read_file(path_to_hydrolakes)

# load GeoDAR
geodar_res = gpd.read_file(path_to_geodar_res)
geodar_dam = gpd.read_file(path_to_geodar_dam)

# make sure they are in same CRS
if not catchment_shapes.crs==hydrolakes.crs: hydrolakes = hydrolakes.to_crs(catchment_shapes.crs)
if not catchment_shapes.crs==geodar_res.crs: geodar_res = geodar_res.to_crs(catchment_shapes.crs)
if not catchment_shapes.crs==geodar_dam.crs: geodar_dam = geodar_dam.to_crs(catchment_shapes.crs)


# -------------- From HydroLAKES --------------

# From HydroLAKES documentation:

# Indicator for lake type:
# 1: Lake
# 2: Reservoir
# 3: Lake control (i.e. natural lake with regulation structure)
# Note that the default value for all water bodies is 1, and only those water bodies 
# explicitly identified as other types (mostly based on information from the GRanD 
# database) have other values; hence the type ‘Lake’ also includes all unidentified
# smaller human-made reservoirs and regulated lakes.


# loop over catchments
lakes = []
for temper_id in tqdm(catchment_shapes[basin_id_name].values):

    shape = catchment_shapes.loc[catchment_shapes[basin_id_name]==temper_id]

    # Intersect HydroLAKES with basin
    lakes_in_shape = gpd.sjoin(hydrolakes, shape, predicate='intersects')

    lakes_in_shape['Vol'] = lakes_in_shape[['Vol_total', 'Vol_res']].max(axis=1) # Relevant for regulated lakes. From documentation: "In cases of regulated lakes, the total volume represents the larger value between reported reservoir and modeled or reported lake volume."

    df = pd.DataFrame({'n_lakes':    lakes_in_shape.groupby('Lake_type').count().loc[1,'Hylak_id'] if 1 in lakes_in_shape.Lake_type.values else 0,
                       'n_rlakes':   lakes_in_shape.groupby('Lake_type').count().loc[3,'Hylak_id'] if 3 in lakes_in_shape.Lake_type.values else 0,
                       'a_lakes':    lakes_in_shape.groupby('Lake_type')['Lake_area'].sum().loc[1,] if 1 in lakes_in_shape.Lake_type.values else 0, # km2
                       'a_rlakes':   lakes_in_shape.groupby('Lake_type')['Lake_area'].sum().loc[3,] if 3 in lakes_in_shape.Lake_type.values else 0, # km2
                       'vol_lakes':  lakes_in_shape.groupby('Lake_type')['Vol'].sum().loc[1,] if 1 in lakes_in_shape.Lake_type.values else 0, # million cubic meters (1 mcm = 0.001 km3)
                       'vol_rlakes': lakes_in_shape.groupby('Lake_type')['Vol'].sum().loc[3,] if 3 in lakes_in_shape.Lake_type.values else 0, # million cubic meters (1 mcm = 0.001 km3)
                      }, index=[temper_id])

    lakes.append(df)

lakes = pd.concat(lakes,axis=0)


# -------------- From Georeferenced global  Dams and Reservoirs (GeoDAR) --------------
# ( https://doi.org/10.5281/zenodo.6163412 )

# loop over catchments
lakes_geodar = []
for temper_id in tqdm(catchment_shapes[basin_id_name].values):

    shape = catchment_shapes.loc[catchment_shapes[basin_id_name]==temper_id]

    # Intersect GeoDAR with basin
    dams_in_shape = gpd.sjoin(geodar_dam, shape, predicate='intersects')
    lakes_in_shape = gpd.sjoin(geodar_res, shape, predicate='intersects')

    lakes_in_shape = lakes_in_shape.replace(-999.,np.nan)

    df = pd.DataFrame({'n_dams':  len(dams_in_shape),
                       'n_res':   len(lakes_in_shape),
                       'a_res':   lakes_in_shape['plg_a_km2'].sum(), # km2
                       'vol_res': lakes_in_shape['rv_mcm_v11'].sum(), # million cubic meters (1 mcm = 0.001 km3)
                      }, index=[temper_id])

    lakes_geodar.append(df)

lakes_geodar = pd.concat(lakes_geodar,axis=0)



# --------------- Save to file -----------------

pd.concat([lakes,lakes_geodar], axis=1).astype('float32').to_csv(path_out, index=True, index_label=basin_id_name)

print('Saved lake attributes to:')
print(path_out)
