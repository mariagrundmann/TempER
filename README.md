# TempER

This repository contains the code used to derive the TempER dataset. It covers processing raw water temperature and discharge data and extracting catchment and station attributes.

## Overview

TempER can be found on Zenodo and is described in the associated publication.

The repository contains the following directories:

```text
.
├── code/                  # Code organized by programming language
├── data/
│   ├── raw/
│   │   ├── meteorology/
│   │   └── timeseries/    # Water temperature and discharge time series
│   │       └── temperature_water/
│   │           ├── AT/
│   │           └── BE/
│   ├── interim/
│   │   ├── meta/
│   │   └── timeseries/
│   │       ├── discharge/
│   │       └── temperature_water/
│   │           ├── AT/
│   │           └── BE/
│   ├── processed/
│   │   ├── timeseries/
│   │   └── attributes/
│   ├── temper/
│   │   ├── attributes/
│   │   └── timeseries/
│   │       └── temperature_water/
│   └── templates/
├── output/                # Output figures
└── environments/          # Environment configuration files
```

Data are available from Zenodo or directly from the providers listed in `data/temper/catalog/TempER_Catalog.xlsx`.

In the TempER dataset published on Zenodo, the `processed` directory is named `temper` to prevent newly processed data from overwriting the initially published dataset.

## Using TempER

1. Clone the repository locally.
2. Download the data and place it in the corresponding directory.
3. Set up the required environment.
4. Process new data or data whose providers do not permit redistribution, then merge it with the provided dataset.

Downloaded filenames are retained to simplify updating the dataset later.

## Citation

To use the data, cite both the dataset and the associated publication. Also cite the original source datasets used to compile TempER. 

