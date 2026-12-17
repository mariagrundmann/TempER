# catchment-attributes


## Description
This is a compilation of scripts to extract catchment and station attributes of TempER. Catchment-attributes is a Python package containing all necessary functions for the extraction.

## Installation
Create a conda environment `venv` and install all necessary packages:
```
conda create --name venv --file requirements.txt
```
Install the catchment-attributes package in editable mode from the main folder.
```
conda activate venv
cd E_Extraction_attributes
pip install -e .
```

## Usage

### (A) Extract topographic attributes
For topographic attributes we use Google Earth Engine (GEE). Python scripts are provided in [scripts/gee/](scripts/gee/) that need to be copied into a Google Drive and launched in Colab with your GEE account.

### (B) Extract other attributes
For all other attributes (hydro, climate, lakes, landcover, soil, geology, area) we use python scripts. 
1. Modify the paths in [catchment_attributes/config.py](catchment_attributes/config.py) to match your file system. Paths must be relative to the `/scripts` directory or absolute Paths.
2. Run the extraction of a specific attribute class by launching the respective python script from [scripts/](scripts/). Example:
```
cd scripts
conda activate venv
python calculate_climate_attributes.py
```
3. The attributes will be saved as .csv files in your `dir_processed` folder that you defined in `catchment_attributes/config.py`.


## Support
We provide basic support about the usage in the comments section. Alternatively, you can reach out by mail to corinna.frank@slf.ch.