# TempER: A Catalogue and Dataset of Temperatures in European Rivers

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
│   │   └── timeseries/    
│   │       └── temperature_water/ # Water temperature and discharge time series still mixed at this point
│   │           ├── AT/
│   │           └── BE/ [...]
│   ├── interim/
│   │   ├── meta/
│   │   └── timeseries/
│   │       ├── discharge/
│   │       └── temperature_water/
│   │           ├── AT/
│   │           └── BE/ [...]
│   ├── processed/ # Processed data in the same format as in the initial dataset
│   │   ├── timeseries/
│   │   └── attributes/
│   ├── temper/ # Initial dataset
│   │   ├── attributes/
│   │   └── timeseries/
│   │       └── temperature_water/
│   └── templates/
├── output/                # Output figures
└── environments/          # Environment configuration files
```

Data are available from Zenodo (10.5281/zenodo.21647368) or directly from the providers listed in `data/temper/catalog/TempER_Catalog.xlsx`.

In the TempER dataset published on Zenodo (10.5281/zenodo.21647368), the `processed` directory is named `temper` to prevent newly processed data from overwriting the initially published dataset.



## Using TempER

1. Clone the repository locally.
2. Download the data and place it in the corresponding directory.
3. Set up the required environment.
4. Process new data or data whose providers do not permit redistribution, then merge it with the provided dataset.

Downloaded filenames are retained to simplify updating the dataset later.

## Citation

To use the data, cite both the dataset (10.5281/zenodo.21647368) and the associated publication (doi: ). Also cite the original source datasets used to compile TempER. 

Grundmann, M., Heubi, C., Chartier-Rescan, C., Frank, C., Bruno, G., van Hamel, A., Astagneau, P., Brunner, M. (2026). A Catalogue and Dataset of Temperatures in European Rivers: TempER (0.1). [Data set]. https://doi.org/10.5281/zenodo.21647368 (2026)

Further, to use the code, cite the code repository on Zenodo (10.5281/zenodo.21699517) and link to the github repository for updates in the code: https://github.com/mariagrundmann/TempER
