import numpy as np
import xarray as xr
import geopandas as gpd
import rasterio

from catchment_attributes.config import dir_interim,path_to_eobs_pet,path_to_eobs_precip,path_to_eobs_temp
from catchment_attributes.preprocessing import crop_dataset_to_shape_bbox

eobs_crs = 'EPSG:4326'
eobs_lon_name = 'longitude'
eobs_lat_name = 'latitude'
clim_start = '1991-01-01'
clim_end   = '2020-12-31'

def save_climate_standard_normals(catchment_shapes=None):
    """
    Calculate and save climate standard normals (1991-2020) for precipitation, temperature, potential evapotranspiration, and snowfall.
    Optionally, crop the data to the bounding box of the provided catchment shapes to save memory.
    """
    # load EOBS raster and average over reference period
    print('PET')
    pet = _load_and_crop(path_to_eobs_pet, catchment_shapes)
    pet.sel(time=slice(clim_start,clim_end)).mean('time').to_netcdf(dir_interim / 'EOBS_pet_climnorm19912020.nc')
    del pet

    print('Precipitation')
    precip = _load_and_crop(path_to_eobs_precip, catchment_shapes)
    precip.sel(time=slice(clim_start,clim_end)).mean('time').to_netcdf(dir_interim / 'EOBS_rr_climnorm19912020.nc')

    print('Temperature')
    temp = _load_and_crop(path_to_eobs_temp, catchment_shapes)
    temp.sel(time=slice(clim_start,clim_end)).mean('time').to_netcdf(dir_interim / 'EOBS_tg_climnorm19912020.nc')

    # approximate snowfall by precipitation below 0°C
    print('Snowfall')
    snowfall = _calculate_snowfall(precip['rr'], temp['tg'])

    snowfall.sel(time=slice(clim_start,clim_end)).mean('time').to_netcdf(dir_interim / 'EOBS_snowfall_climnorm19912020_nan.nc')


def _load_and_crop (path_to_dataset:str, gdf:gpd.GeoDataFrame=None):
    data = xr.open_mfdataset(
                        path_to_dataset,
                        chunks={"time": "auto"},
                        parallel=True,
                    )
    # crop to bbox of catchments
    if gdf is not None:
        pixel_size = max(data.rio.resolution())
        data = crop_dataset_to_shape_bbox (data, gdf, lon_name=eobs_lon_name, lat_name=eobs_lat_name, buffer=2*pixel_size) 
    
    return data

# save mean over reference period to file
def _calculate_snowfall(precip:xr.DataArray, temp:xr.DataArray):
    """
    Calculate snowfall from precipitation and temperature.
    
    Parameters:
    precip (xarray.DataArray): Precipitation data.
    temp (xarray.DataArray): Temperature data.
    
    Returns:
    xarray.DataArray: Snowfall data.
    """
    # Align the coordinates of precip and temp (coordinates are not exactly the same)
    precip_aligned = precip.reindex_like(temp, method='nearest', tolerance=1e-5)
    
    # Calculate snowfall: if temperature < 0°C, snowfall = precipitation; else snowfall = 0
    snowfall = xr.where(temp < 0, precip_aligned, 0)
    
    # reinstantiate Nan
    snowfall = snowfall.where(~np.isnan(precip_aligned) & ~np.isnan(temp))
    
    return snowfall.to_dataset(name='sf')