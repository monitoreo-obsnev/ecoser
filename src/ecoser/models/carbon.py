"""Carbon (natcap.invest.carbon): carbon stored as the sum of four pools per class of land cover (t/ha: above and
below ground, soil, dead matter) and, with a second land cover, its change. The pools of each class come from
tables.py (with their sources); ecoser builds them per stratum (class x ecoregion) from biomass and soil maps.
InVEST applies the change of the soil and dead pools at once (the IPCC assumes 20 years): say so with the results.
"""

NAME = 'carbon'
MODULE = 'natcap.invest.carbon'

INPUTS = {
	'lulc_bas': {'arg': 'lulc_bas_path', 'kind': 'raster', 'categorical': True},
	'lulc_alt': {'arg': 'lulc_alt_path', 'kind': 'raster', 'categorical': True, 'optional': True},
}
TABLES = {'carbon_pools': {'arg': 'carbon_pools_path', 'columns': ['lucode', 'c_above', 'c_below', 'c_soil',
                                                                   'c_dead']}}
PARAMETERS = {}


def required_inputs(parameters):
	return ['lulc_bas']


def required_tables(parameters):
	return list(TABLES)


def args(recipe, paths, tables, workspace):
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'lulc_bas_path': paths['lulc_bas'], 'carbon_pools_path': tables['carbon_pools'],
	     'calc_sequestration': 'lulc_alt' in paths, 'do_valuation': False}
	if 'lulc_alt' in paths:
		a['lulc_alt_path'] = paths['lulc_alt']
	return a
