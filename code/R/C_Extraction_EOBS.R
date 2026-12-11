###############################################################################
#
# Description: Script to extract catchment averages and station-scale time 
#              series of climatic data from EOBS
#
# Created by: Corentin Chartier-Rescan
# Mail: corentin.chartier@slf.ch
# Date: 15.12.2025
#
###############################################################################

### Code initialization
## Start timer
start_time <- Sys.time()

## Packages
suppressMessages(library(sf))
suppressMessages(library(raster))
suppressMessages(library(ncdf4))
suppressMessages(library(CFtime))
suppressMessages(library(exactextractr))
suppressMessages(library(terra))
suppressMessages(library(lfstat))

## Pathways
pwd_EOBS_epot <- "GIVE PATH HERE"
pwd_EOBS_rad <- "GIVE PATH HERE"
pwd_EOBS_precip <- "GIVE PATH HERE"
pwd_EOBS_rh <- "GIVE PATH HERE"
pwd_EOBS_maxT <- "GIVE PATH HERE"
pwd_EOBS_meanT <- "GIVE PATH HERE"
pwd_EOBS_minT <- "GIVE PATH HERE"
pwd_EOBS_windspeed <- "GIVE PATH HERE"

## Parameters (to fill by user)
filename_catch <- "GIVE PATH HERE"
filename_station <- "GIVE PATH HERE"
filename_EOBS <- c() # Out of c(pwd_EOBS_epot, pwd_EOBS_rad, pwd_EOBS_precip, pwd_EOBS_rh, pwd_EOBS_maxT, pwd_EOBS_meanT, pwd_EOBS_minT, pwd_EOBS_windspeed)
varnames <- c() # Out of c("EPot", "Rad", "Precip", "RH", "maxT", "meanT", "minT", "windspeed"), must correspond to filenames
pwd_output <- "GIVE PATH HERE"

### Geospatial
## Download catchment outlines & reproject to 3035
shp_catchments <- st_read(filename_catch, quiet = TRUE)
shp_catchments <- st_transform(shp_catchments, 3035)

## Download station locations & reproject to 3035
shp_stations <- st_read(filename_station, quiet = TRUE)
shp_stations <- st_transform(shp_stations, 3035)

## Subset stations to available catchment outlines & match order
shp_catchments <- shp_catchments[shp_catchments$temper_id %in% shp_stations$temper_id, ]
shp_stations <- shp_stations[shp_stations$temper_id %in% shp_catchments$temper_id, ]
shp_stations <- shp_stations[match(shp_catchments$temper_id, shp_stations$temper_id), ]

### Function definition
extraction_EOBS <- function(filename_EOBS,
                            shp_catchments,
                            shp_stations,
                            varname) {
    ## Data preparation
    print(paste0(varname, " - Start data preparation"))
    
    # Create output dataframes
    df_output_catch <- data.frame("date" = seq.Date(as.Date("1900-01-01"),
                                                    as.Date("2024-12-31"),
                                                    1))
    df_output_station <- data.frame("date" = seq.Date(as.Date("1900-01-01"),
                                                      as.Date("2024-12-31"),
                                                      1))
    
    # Download original files
    raster_data <- rast(filename_EOBS)
    nc_data <- nc_open(filename_EOBS)
    
    # Get timestamps of available data
    time_units <- ncatt_get(nc_data, "time", "units")
    time_convert <- CFtime(time_units$value, calendar = "proleptic_gregorian", ncvar_get(nc_data, "time"))
    timestamps <- as_timestamp(time_convert)
    nc_close(nc_data)
    
    # Reproject to 3035
    shp2crop <- st_buffer(st_transform(shp_catchments, crs(raster_data)), dist = 5000)
    raster_data <- crop(raster_data, shp2crop)
    #raster_data <- project(raster_data, "epsg:3035")
    print(paste0(varname, " - Data prepared"))
    print("---------------------------------------------------------------")
    
    ## Extract data
    print(paste0(varname, " - Start extraction of catchment averages"))
    
    # Define progress printing
    quantile <- 0.1
    
    # Loop over each catchment
    for (i in 1:nrow(shp_catchments)) {
      # Prepare general dataframe
      df_output_single_catch <- data.frame("date" = timestamps)
      df_output_single_station <- data.frame("date" = timestamps)
      
      # Extract daily catchment averages & station
      df_output_single_catch[, 2] <- t(exact_extract(raster_data, shp_catchments[i, ], fun = "mean"))
      df_output_single_station[, 2] <- t(unname(extract(raster_data, shp_stations[i, ])[-1]))
      colnames(df_output_single_catch)[2] <- shp_catchments[i, ]$temper_id
      colnames(df_output_single_station)[2] <- shp_stations[i, ]$temper_id
      
      ## Scale extracted time series (problem because reprojection for some variable)
      if (varname %in% c("maxT", "meanT", "minT")) {
        df_output_single_catch[, 2] <- df_output_single_catch[, 2] / 100
        df_output_single_station[, 2] <- df_output_single_station[, 2] / 100
      } else if (varname == "Precip") {
        df_output_single_catch[, 2] <- df_output_single_catch[, 2] / 10
        df_output_single_station[, 2] <- df_output_single_station[, 2] / 10
      } else if (varname == "windspeed") {
        df_output_single_catch[, 2] <- df_output_single_catch[, 2] / 100
        df_output_single_station[, 2] <- df_output_single_station[, 2] / 100
      }
      
      # Merge with general dataframes
      df_output_catch <- merge(df_output_catch, df_output_single_catch, by = "date", all.x = TRUE)
      df_output_station <- merge(df_output_station, df_output_single_station, by = "date", all.x = TRUE)
      
      # Progress
      test_progress <- (i/nrow(shp_catchments)) > quantile
      if (test_progress) {
        print(paste0("Progress: ", quantile*100, "% extracted"))
        quantile <- quantile + 0.1
      }
    }
    print(paste0(varname, " - Data extracted"))
    print("---------------------------------------------------------------")
  
  ## Return time series
  return(list("catch_averages" = df_output_catch,
              "station" = df_output_station))
  print(paste0(varname, " - Data extraction completed"))
  print("===============================================================")
}

### Data extraction and storage
for(i in 1:length(filename_EOBS)) {
  output_extraction <- extraction_EOBS(filename_EOBS[i], shp_catchments, shp_stations, varnames[i])
  clim_extract_catch_averages <- output_extraction$catch_averages
  clim_extract_station <- output_extraction$station
  write.csv(clim_extract_catch_averages, file = paste0(pwd_output, varnames[i], "_catchment_averages.csv"), row.names = F)
  write.csv(clim_extract_station, file = paste0(pwd_output, varnames[i], "_station.csv"), row.names = F)
}
print(paste0("Data extraction completed in ", round(as.numeric(difftime(Sys.time(), start_time, units = "hours")), 2), " hours"))