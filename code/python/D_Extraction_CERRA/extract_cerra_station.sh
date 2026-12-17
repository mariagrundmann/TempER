#!/bin/bash

# Activate your environment
conda activate venv # for this to work need to run script with "source extract_cerra_station.sh"

# What to extract
PATH_TO_CERRA="../../meteo/CERRA/"
VAR="10si" # implemented either tp, 2t, ssrd, sd(=swe), 10si, snom (=snow melt), 2r (=rh)
START_YEAR=1983
END_YEAR=2025

# Meta file with station coordinates
STATION_CSV="/net/rain/hyclimm/data/projects/riheat/temper/data/temper/attributes/meta.csv"
STATION_CRS="EPSG:4326" # station coordinates are in this CRS
ID_NAME="temper_id"
LON_NAME="lon"
LAT_NAME="lat"

OUT_DIR="../data/processed/cerra/"

# Extract at station location (1 pixel)
ionice -c 3 python extract_point_cerra_per_year.py $STATION_CSV $VAR $START_YEAR $END_YEAR $STATION_CRS $ID_NAME $LON_NAME $LAT_NAME $OUT_DIR $PATH_TO_CERRA