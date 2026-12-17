import os
import pandas as pd
import xarray as xr
from tqdm import tqdm
from pathlib import Path

import rasterio
import exactextract

from catchment_attributes.config import dir_interim,dir_processed,basin_id_name
from catchment_attributes.utils import load_catchment_shapes, load_stations_as_geodataframe
from catchment_attributes.preprocessing import sample_values_2D, crop_dataset_to_shape_bbox
from catchment_attributes.attributes.climate import save_climate_standard_normals


eobs_crs = 'EPSG:4326'
eobs_lon_name = 'longitude'
eobs_lat_name = 'latitude'
target_crs = 'EPSG:3035' # clipping will be done after reprojection to this CRS, e.g. 'EPSG:4326'
path_out          = dir_processed / "climate_attributes.csv"
path_out_stations = dir_processed / "climate_attributes_station.csv"


# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()
stations = load_stations_as_geodataframe()


# Calculate Climate Standard Normals (1991-2020)
if not os.path.exists(dir_interim / 'EOBS_rr_climnorm19912020.nc'):
    print('Calculating climate standard normals (1991-2020) for precipitation, temperature, potential evapotranspiration, and snowfall...')
    save_climate_standard_normals(catchment_shapes=catchment_shapes)

# load climate standard normals
precip   = xr.load_dataset(dir_interim / 'EOBS_rr_climnorm19912020.nc')
temp     = xr.load_dataset(dir_interim / 'EOBS_tg_climnorm19912020.nc')
pet      = xr.load_dataset(dir_interim / 'EOBS_pet_climnorm19912020.nc')
snowfall = xr.load_dataset(dir_interim / 'EOBS_snowfall_climnorm19912020_nan.nc')


# --------- Catchment mean ----------

# loop over variables
clim=[]
for ds,var in zip([precip,temp,pet,snowfall],['p','ta','pet','sf']):
    print('Calculate for %s'%var)
    
    # prepare raster
    ds = crop_dataset_to_shape_bbox (ds, catchment_shapes.to_crs(eobs_crs), lon_name=eobs_lon_name, lat_name=eobs_lat_name,buffer=0.3)
    
    ds = ds.rio.write_crs(eobs_crs)
    if not ds.rio.crs==target_crs: ds = ds.rio.reproject(target_crs)

    # prepare shape
    catchment_shapes = catchment_shapes.to_crs(target_crs)
    ds_clipped = exactextract.exact_extract(rast=ds.squeeze(), vec=catchment_shapes, ops=["mean"],
                                        include_cols=basin_id_name,
                                        output='pandas', progress=True,
    )
    print(ds_clipped)
    ds_clipped = ds_clipped.set_index(basin_id_name)["mean"]

    clim.append(ds_clipped.rename(f'{var}_mean'))

clim = pd.concat(clim, axis=1)

# calculate snowfall fraction and aridity index
clim['snow_frac'] = clim['sf_mean']/clim['p_mean']
clim['ai_mean'] = clim['p_mean']/clim['pet_mean']
assert (clim.snow_frac>1).values.sum()==0 # verify that snowfall fraction always <=1
clim = clim.drop(columns=['sf_mean'])

clim.sort_index().to_csv(path_out, index=True, index_label=basin_id_name)


# --------- Station ----------

# loop over variables
var_lookup = {'p':'rr','ta':'tg','pet':'pet'} # variable names in EOBS
clim_stations=[]
for ds,var in zip([precip,temp,pet],['p','ta','pet']):
            
    points = sample_values_2D(
        data_array = ds[var_lookup[var]].rename({'longitude':'x','latitude':'y'}),
        point_geodataframe = stations,
        geometry_name = "geometry",
        var_name = var,
    )
    
    clim_stations.append(points[var])

clim_stations = pd.concat(clim_stations,axis=1)

clim_stations.sort_index().to_csv(path_out_stations, index=True, index_label=basin_id_name)


print('Saved climate attributes to:')
print(path_out)
print(path_out_stations)