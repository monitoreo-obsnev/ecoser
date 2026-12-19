"""Seasonal Water Yield (natcap.invest.seasonal_water_yield): monthly quickflow with the curve number method of the
SCS (USDA NRCS), local recharge as the rest of the monthly water balance (precipitation - quickflow - actual ET, with
AET limited by Kc * ET0 and by the water available), and baseflow as the recharge that reaches the streams along the
flow paths of the DEM. Like Annual Water Yield, a model of catchments: read its results aggregated over whole
watersheds (the AOI), and check them against gauged flows (baseflow index, monthly quickflow) before using them.

Inputs per month (precipitation, ET0): ecoser downloads with monitoreo the mean of each calendar month over the period
of the recipe (twelve variables, one per month: season MM-01 to the last day of the month, temporal annual, metric
sum, interannual mean), and writes the tables of month -> raster that InVEST reads. A local monthly input is a CSV
with the columns month and path, given as {file: table.csv}.

    Guswa, A. J., Brauman, K. A., Brown, C., Hamel, P., Keeler, B. L., & Sayre, S. S. (2014). Ecosystem services:
      challenges and opportunities for hydrologic modeling to support decision making. Water Resources Research, 50,
      4535-4544. https://doi.org/10.1002/2014WR015497
    Hamel, P., Valencia, J., Schmitt, R., Shrestha, M., Piman, T., Sharp, R. P., Francesconi, W., & Guswa, A. J.
      (2020). Modeling seasonal water yield for landscape management: applications in Peru and Myanmar. Journal of
      Environmental Management, 270, 110792. https://doi.org/10.1016/j.jenvman.2020.110792
"""

import csv
import os

NAME = 'seasonal_water_yield'
MODULE = 'natcap.invest.seasonal_water_yield'

# input of the recipe -> arg of InVEST, its kind and unit (UDUNITS); monthly: twelve rasters in a table month -> path
INPUTS = {
	'lulc': {'arg': 'lulc_raster_path', 'kind': 'raster', 'categorical': True},
	'dem': {'arg': 'dem_raster_path', 'kind': 'raster', 'unit': 'm'},
	'soil_group': {'arg': 'soil_group_path', 'kind': 'raster', 'categorical': True},  # 1-4: groups A-D
	'precipitation': {'arg': 'precip_raster_table', 'kind': 'raster', 'unit': 'mm', 'monthly': True},  # mm/month
	'eto': {'arg': 'et0_raster_table', 'kind': 'raster', 'unit': 'mm', 'monthly': True},  # mm/month
	'aoi': {'arg': 'aoi_path', 'kind': 'vector'},  # the watersheds over which the results are summed
}
TABLES = {
	'biophysical': {'arg': 'biophysical_table_path',
	                'columns': ['lucode', 'cn_a', 'cn_b', 'cn_c', 'cn_d'] + [f'kc_{m}' for m in range(1, 13)]},
	'rain_events': {'arg': 'rain_events_table_path', 'columns': ['month', 'events']},
}
# scalar parameters: each one has to be given in the recipe (no default without a source); the user guide of InVEST
# describes alpha_m = 1/12, beta_i = 1 and gamma = 1 as its starting values, to calibrate against gauged baseflow
PARAMETERS = {
	'threshold_flow_accumulation': {'arg': 'threshold_flow_accumulation', 'unit': '1', 'min': 1},  # pixels
	'alpha_m': {'arg': 'alpha_m', 'unit': '1'},  # share of the annual recharge available each month, e.g. '1/12'
	'beta_i': {'arg': 'beta_i', 'unit': '1', 'min': 0, 'max': 1},
	'gamma': {'arg': 'gamma', 'unit': '1', 'min': 0, 'max': 1},
	'flow_dir_algorithm': {'arg': 'flow_dir_algorithm', 'options': ['D8', 'MFD']},
}
MONTHS = range(1, 13)


def required_inputs(parameters):
	return list(INPUTS)


def required_tables(parameters):
	return list(TABLES)


def month_table(paths, name, folder):
	"""The CSV month,path of the monthly input NAME: written from PATHS ({NAME_m01: raster, ...}) in FOLDER, or the
	table given as a local file (PATHS[NAME])."""
	if name in paths:
		return paths[name]
	missing = [m for m in MONTHS if f'{name}_m{m:02d}' not in paths]
	if missing:
		raise ValueError(f'input {name!r}: no raster for the months {missing}')
	os.makedirs(folder, exist_ok=True)
	out = os.path.join(folder, f'{name}_months.csv')
	with open(out, 'w', newline='', encoding='utf-8') as f:
		w = csv.writer(f)
		w.writerow(['month', 'path'])
		for m in MONTHS:
			w.writerow([m, os.path.abspath(paths[f'{name}_m{m:02d}'])])
	return out


def args(recipe, paths, tables, workspace):
	"""The args of execute: PATHS of the prepared inputs (input -> file), TABLES (table -> file)."""
	params = recipe.get('parameters') or {}
	missing = [k for k in PARAMETERS if k not in params]
	if missing:
		raise ValueError(f"seasonal_water_yield needs parameters: {', '.join(missing)} (the user guide of InVEST "
		                 "starts from alpha_m: 1/12, beta_i: 1, gamma: 1, and threshold_flow_accumulation from the "
		                 "streams of the DEM; calibrate them against gauged baseflow)")
	for k, spec in PARAMETERS.items():
		v = params[k]
		if 'options' in spec and v not in spec['options']:
			raise ValueError(f"parameter {k} must be one of {', '.join(spec['options'])}, not {v!r}")
	inputs = os.path.join(workspace, 'inputs')
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'threshold_flow_accumulation': float(params['threshold_flow_accumulation']),
	     'alpha_m': str(params['alpha_m']), 'beta_i': float(params['beta_i']), 'gamma': float(params['gamma']),
	     'flow_dir_algorithm': params['flow_dir_algorithm'],
	     'user_defined_local_recharge': False, 'user_defined_climate_zones': False, 'monthly_alpha': False,
	     'lulc_raster_path': paths['lulc'], 'dem_raster_path': paths['dem'], 'soil_group_path': paths['soil_group'],
	     'aoi_path': paths['aoi'],
	     'precip_raster_table': month_table(paths, 'precipitation', inputs),
	     'et0_raster_table': month_table(paths, 'eto', inputs),
	     'biophysical_table_path': tables['biophysical'], 'rain_events_table_path': tables['rain_events']}
	return a
