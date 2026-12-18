"""Annual Water Yield (natcap.invest.annual_water_yield): mean annual water yield P - AET, with AET from the Budyko
curve of Fu as in Zhang et al. (2004), w = Z * AWC / P + 1.25 capped at 5, AWC = min(root depth, depth to the root
restricting layer) * PAWC, and AET/P <= Kc * ET0 / P on vegetation. A law of catchments: only the results aggregated
by watershed can be interpreted, and only over a multi-year period (no change of storage).

    Zhang, L., et al. (2004). A rational function approach for estimating mean annual evapotranspiration. Water
      Resources Research, 40, W02502. https://doi.org/10.1029/2003WR002710
    Donohue, R. J., Roderick, M. L., & McVicar, T. R. (2012). Roots, storms and soil pores. Journal of Hydrology,
      436-437, 35-50. https://doi.org/10.1016/j.jhydrol.2012.02.033 (Z ~ 0.2 N, N the rain events per year)
"""

NAME = 'annual_water_yield'
MODULE = 'natcap.invest.annual_water_yield'

# input of the recipe -> arg of InVEST, its kind and unit (UDUNITS)
INPUTS = {
	'lulc': {'arg': 'lulc_path', 'kind': 'raster', 'categorical': True},
	'precipitation': {'arg': 'precipitation_path', 'kind': 'raster', 'unit': 'mm'},  # mean annual total
	'eto': {'arg': 'eto_path', 'kind': 'raster', 'unit': 'mm'},  # mean annual reference ET
	'depth_to_root_rest_layer': {'arg': 'depth_to_root_rest_layer_path', 'kind': 'raster', 'unit': 'mm'},
	'pawc': {'arg': 'pawc_path', 'kind': 'raster', 'unit': '1'},  # fraction 0-1
	'watersheds': {'arg': 'watersheds_path', 'kind': 'vector'},  # with an integer field ws_id
	'sub_watersheds': {'arg': 'sub_watersheds_path', 'kind': 'vector', 'optional': True},  # field subws_id
}
TABLES = {'biophysical': {'arg': 'biophysical_table_path', 'columns': ['lucode', 'lulc_veg', 'root_depth', 'kc']}}
PARAMETERS = {'seasonality_constant': {'arg': 'seasonality_constant', 'unit': '1', 'min': 0}}


def required_inputs(parameters):
	return [k for k, v in INPUTS.items() if not v.get('optional')]


def required_tables(parameters):
	return list(TABLES)


def args(recipe, paths, tables, workspace):
	"""The args of execute: PATHS of the prepared inputs (input -> file), TABLES (table -> file)."""
	params = recipe.get('parameters') or {}
	if 'seasonality_constant' not in params:
		raise ValueError('annual_water_yield needs parameters: {seasonality_constant: Z} (Z ~ 0.2 N, Donohue et al. '
		                 '2012; calibrate it against gauged watersheds)')
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'seasonality_constant': float(params['seasonality_constant'])}
	for name, spec in INPUTS.items():
		if name in paths:
			a[spec['arg']] = paths[name]
	a['biophysical_table_path'] = tables['biophysical']
	return a
