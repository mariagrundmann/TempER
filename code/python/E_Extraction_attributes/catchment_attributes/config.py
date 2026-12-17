from pathlib import Path

data_dir = Path('../data')
dir_interim = data_dir / 'interim'
dir_processed = data_dir / 'processed'

path_to_catchments_shapes = Path("../data/raw/catchments.gpkg") # EPSG:4326
path_to_meta = Path("../data/raw/meta.csv")
lon_name = "lon" # column in meta file
lat_name = "lat" # column in meta file
basin_id_name = "temper_id" # column in meta file and ID name of catchment shapes

# for climate attributes
path_to_eobs_precip = '<...>/E_OBS/precip/rr_ens_mean_0.1deg_reg_v29.0e.nc' # in mm
path_to_eobs_temp = '<...>/E_OBS/temp/mean/tg_ens_mean_0.1deg_reg_v29.0e.nc' # in °C
path_to_eobs_pet = '<...>/E_OBS/e_pot/petpm_daily_0.1deg_reg_E-OBSv29.0e.nc'

# for streamflow signatures
path_to_streamflow = Path("<...>/temper/timeseries/discharge/dfQ.csv")
path_to_precip_timeseries = Path("<...>/temper/timeseries/meteo/eobs/p_catchment.csv")

# for landcover attributes
path_to_corine = '<...>/CLC2018/DATA/U2018_CLC2018_V2020_20u1.tif'
path_to_corine_lookup_table = "<...>/CLC2018/Legend/CLC2018_CLC2018_V2018_20_QGIS.txt"
dir_rgi7 = "<...>/RGI7/"

# for geology attributes
path_to_glim = "<...>/GLiM/hartmann-moosdorf_2012/glim_wgs84_0point5deg.txt.asc"
path_to_glim_classes = "../data/raw/glim_classnames.txt"
path_to_pelletier = "<...>/Pelletier_2016/Global_Soil_Regolith_Sediment_1304/Global_Soil_Regolith_Sediment_1304/data/average_soil_and_sedimentary-deposit_thickness.tif"

# for soil attributes
path_to_soilgrids_singlelayer = "<...>/SoilGrids250m/VAR_M_250m_ll.tif" # VAR is a placeholder
path_to_soilgrids_multilayer  = "<...>/SoilGrids250m/VAR_M_LAYER_250m_ll.tif" # VAR and LAYER are placeholders

# for lake attributes
path_to_hydrolakes = "<...>/HydroLAKES_polys_v10_shp/HydroLAKES_polys_v10_shp/HydroLAKES_polys_v10.shp" # in EPSG:4326
path_to_geodar_res = "<...>/GeoDAR_v10_v11/GeoDAR_v11_reservoirs.shp"
path_to_geodar_dam = "<...>/GeoDAR_v10_v11/GeoDAR_v11_dams.shp"