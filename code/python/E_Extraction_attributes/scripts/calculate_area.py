from catchment_attributes.config import dir_processed, basin_id_name
from catchment_attributes.utils import load_catchment_shapes
from catchment_attributes.preprocessing import calculate_catchment_area

path_out = dir_processed / "area.csv"

# load catchment shapes and stations
catchment_shapes = load_catchment_shapes()

area = calculate_catchment_area(catchment_shapes)
area = area.rename('area')
area.index = catchment_shapes[basin_id_name]


# --------------- Save to file -----------------

area.astype('float32').to_csv(path_out, index=True)

print('Saved catchment area to:')
print(path_out)
