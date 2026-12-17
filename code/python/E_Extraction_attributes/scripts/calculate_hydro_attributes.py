import numpy as np
import pandas as pd
from tqdm import tqdm

from catchment_attributes.config import dir_processed, path_to_precip_timeseries, path_to_streamflow,basin_id_name
from catchment_attributes.utils import load_catchment_shapes, m3s_to_mmday
from catchment_attributes.preprocessing import calculate_catchment_area
from catchment_attributes.attributes.hydro import calculate_signatures


path_out = dir_processed / "hydro_attributes_station.csv"

# load data

catchment_shapes = load_catchment_shapes().set_index(basin_id_name)

# find common stations
q_cols = pd.read_csv(path_to_streamflow, nrows=0).columns
p_cols = pd.read_csv(path_to_precip_timeseries, nrows=0).columns
q_stations, q_index = q_cols[1:], q_cols[0]
p_stations, p_index = p_cols[1:], p_cols[0]
common_stations = np.intersect1d(np.intersect1d(catchment_shapes.index, q_stations), p_stations)

# load only common stations to save memory
q = pd.read_csv(path_to_streamflow, index_col=q_index, parse_dates=True, usecols=np.union1d(q_index,common_stations)).dropna(axis=1,how='all')
common_stations = np.intersect1d(common_stations, q.columns) # remove stations that have all Nan in streamflow
precip = pd.read_csv(path_to_precip_timeseries, index_col=p_index, parse_dates=True, usecols=np.union1d(p_index,common_stations))

areas_km2 = calculate_catchment_area(catchment_shapes.loc[common_stations,])

# loop over stations
signatures=[]
for temper_id in tqdm(common_stations):
    
    # must at least have 1 year of streamflow data to calculate signatures
    if q[temper_id].notna().sum() > 365: 
        
        s = calculate_signatures(q[temper_id],
                                 signatures=['q_mean', 'baseflow_index'])
        
        # calculate precipitation dependent signatures on mm/d timeseries (to match unit of precip in mm/d)
        s_mmd = calculate_signatures(m3s_to_mmday(m3s=q[temper_id], area_km2=areas_km2[temper_id]),
                                 signatures=['stream_elas'],
                                 prcp=precip[temper_id])

        for k,v in s_mmd.items(): # replace these features
            s[k] = v
        
        signatures.append(pd.DataFrame(s, index=[temper_id]))
        
print('Calculated signatures for %d / %d stations'%(len(signatures), len(catchment_shapes)))

signatures = pd.concat(signatures,axis=0).reindex(
    catchment_shapes.index # return Nan for all stations without streamflow or precip observations
    ).rename(
        columns={'baseflow_index':'q_bfi','stream_elas':'q_elast'}
        )

# --------------- Save to file -----------------

signatures.astype('float32').sort_index().to_csv(path_out, index=True, index_label=basin_id_name)

print('Saved hydro attributes to:')
print(path_out)