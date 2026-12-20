"""Crop Production, percentile (natcap.invest.crop_production_percentile): production of each crop as its area in the
land cover times observed yields (Monfreda et al. 2008, year 2000, 5 arc-minutes) or percentile yields per climate bin
(Mueller et al. 2012), and its nutrients. An accounting of area x tabulated yield, not a biophysical model: the crop
area comes from crop maps (10 m), the yields from the data of the Natural Capital Alliance (downloaded apart; their
licence must be checked before they are redistributed). Each crop takes one code of the land cover.

    Monfreda, C., Ramankutty, N., & Foley, J. A. (2008). Farming the planet: 2. Global Biogeochemical Cycles, 22,
      GB1022. https://doi.org/10.1029/2007GB002947
    Mueller, N. D., et al. (2012). Closing yield gaps through nutrient and water management. Nature, 490, 254-257.
      https://doi.org/10.1038/nature11420
"""

NAME = 'crop_production'
MODULE = 'natcap.invest.crop_production_percentile'

INPUTS = {
	'lulc': {'arg': 'landcover_raster_path', 'kind': 'raster', 'categorical': True, 'land_cover': True},
	'aggregate_polygons': {'arg': 'aggregate_polygon_path', 'kind': 'vector', 'optional': True},
}
# the tables of the crop data: crop -> raster or CSV (see the user's guide of InVEST)
# passthrough: tables of the crop data of the Natural Capital Alliance, given to InVEST as they are (their path column
# is relative to the table, and the nutrient table has every nutrient column of InVEST)
TABLES = {
	# partial: the codes of the land cover that it does not list grow no crop (InVEST only warns of them)
	'landcover_to_crop': {'arg': 'landcover_to_crop_table_path', 'columns': ['crop_name', 'lucode'], 'partial': True},
	'percentile_yield': {'arg': 'percentile_yield_csv_table', 'columns': ['crop_name', 'path'], 'passthrough': True},
	'climate_bin': {'arg': 'climate_bin_raster_table', 'columns': ['crop_name', 'path'], 'passthrough': True},
	'observed_yield': {'arg': 'observed_yield_raster_table', 'columns': ['crop_name', 'path'], 'passthrough': True},
	'crop_nutrient': {'arg': 'crop_nutrient_table', 'columns': ['crop_name', 'percentrefuse'], 'passthrough': True},
}
PARAMETERS = {}
# the tables of the crop data of InVEST (its sample data, CropProduction/model_data, as the user's guide of InVEST
# names them): table of the recipe -> file
CROP_DATA = {'percentile_yield': 'crop_to_percentile_yield.csv', 'climate_bin': 'crop_to_climate_bin.csv',
             'observed_yield': 'crop_to_observed_yield.csv', 'crop_nutrient': 'crop_nutrient.csv'}


def crop_data_tables(folder):
	"""The tables of the crop data of InVEST in FOLDER (the folder model_data, or one that holds it, e.g.
	CropProduction): {table: absolute path} of those found."""
	import os
	if not folder:
		return {}
	for d in (folder, os.path.join(folder, 'model_data')):
		found = {k: os.path.abspath(os.path.join(d, f)) for k, f in CROP_DATA.items()
		         if os.path.isfile(os.path.join(d, f))}
		if found:
			return found
	return {}


def required_inputs(parameters):
	return ['lulc']


def required_tables(parameters):
	return list(TABLES)


def args(recipe, paths, tables, workspace):
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'landcover_raster_path': paths['lulc']}
	if 'aggregate_polygons' in paths:
		a['aggregate_polygon_path'] = paths['aggregate_polygons']
	for name, spec in TABLES.items():
		a[spec['arg']] = tables[name]
	return a
