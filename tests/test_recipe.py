import os

import pytest

from ecoser import fetch, recipe

HERE = os.path.dirname(__file__)
AWY = os.path.join(HERE, '..', 'recipes', 'andalucia_awy.yaml')


def test_example_recipe_loads_with_absolute_paths():
	r = recipe.load(AWY)
	assert r['model'] == 'annual_water_yield'
	assert os.path.isabs(r['inputs']['watersheds']['file'])
	assert os.path.isabs(r['area'])


def base():
	return {'model': 'carbon', 'area': 'a.gpkg', 'crs': 'EPSG:25830', 'resolution': 100,
	        'inputs': {'lulc_bas': {'file': 'lulc.tif'}}, 'tables': {'carbon_pools': 'x.csv'}}


def test_valid_recipe_has_no_problems():
	assert recipe.check(base()) == []


@pytest.mark.parametrize('change, text', [
	({'model': 'nope'}, 'model must be one of'),
	({'crs': 'auto'}, 'crs must be a projected CRS'),
	({'inputs': {}}, "input 'lulc_bas' is required"),
	({'tables': {}}, "table 'carbon_pools' is required"),
	({'inputs': {'lulc_bas': {'image': 'ESA/WorldCover/v200', 'band': 'Map'}}}, 'categorical: true'),
	({'inputs': {'lulc_bas': {'file': 'l.tif'}, 'lulc_x': {'file': 'x.tif'}}}, "unknown input 'lulc_x'"),
	({'colour': 'red'}, "unknown key 'colour'"),
])
def test_problems(change, text):
	r = base()
	r.update(change)
	assert any(text in p for p in recipe.check(r)), recipe.check(r)


def test_collections_need_a_period():
	r = base()
	r['model'] = 'annual_water_yield'
	r['inputs'] = {'precipitation': {'collection': 'IDAHO_EPSCOR/TERRACLIMATE', 'band': 'pr', 'metric': 'sum'}}
	assert any('period is required' in p for p in recipe.check(r))


def test_vector_inputs_must_be_files():
	r = base()
	r['model'] = 'annual_water_yield'
	r['inputs'] = {'watersheds': {'image': 'x'}}
	assert any("'watersheds' is a vector" in p for p in recipe.check(r))


def test_monitoreo_recipe_keeps_order_and_makes_categorical_nearest():
	r = recipe.load(AWY)
	mr = fetch.monitoreo_recipe(r)
	assert [v['name'] for v in mr['variables']] == ['precipitation', 'eto', 'lulc']
	lulc = mr['variables'][2]
	assert lulc['resample'] == 'nearest' and lulc['aggregate'] == 'none' and 'categorical' not in lulc
	assert mr['crs'] == 'EPSG:25830' and mr['study']['resolution'] == 100
	assert mr['period'] == ['1991-01-01', '2020-12-31']


def test_unknown_earth_engine_key_is_refused():
	r = recipe.load(AWY)
	r['inputs']['eto']['colour'] = 'red'
	with pytest.raises(ValueError, match='unknown keys colour'):
		fetch.monitoreo_recipe(r)
