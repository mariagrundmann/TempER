#!/bin/bash

# Activate your environment
conda activate venv # for this to work need to run script with "source extract_cerra_catchment.sh"


# What to extract
PATH_TO_CATCHMENTS="../data/raw/catchments.gpkg"
PATH_TO_CERRA="../../meteo/CERRA/"
VAR="tp" # implemented either tp, 2t, ssrd, sd(=swe), 10si, snom (=snow melt), 2r (=rh), eva
START_YEAR=1985
END_YEAR=2025
PREFIX_LIST="" # optionally filter for stations with starting with prefixes. Pass as comma-separated list, e.g. "AT,DE,CH" or "" for all catchments

TARGET_CRS="EPSG:3035" # clipping will be done in this CRS, e.g. "EPSG:4326", "EPSG:3035", ... or "" for no reprojection (keep original CERRA CRS)
OUT_DIR="../data/processed/cerra/"
BASIN_ID_NAME="temper_id" # column in meta file and ID name of catchment shapes


ionice -c 3 python extract_catchment_cerra_per_year.py $PATH_TO_CATCHMENTS "$PREFIX_LIST" $VAR $START_YEAR $END_YEAR "$TARGET_CRS" $OUT_DIR $PATH_TO_CERRA $BASIN_ID_NAME