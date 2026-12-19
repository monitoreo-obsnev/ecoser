import os

import pytest

from ecoser import fetch, recipe

HERE = os.path.dirname(__file__)
AWY = os.path.join(HERE, '..', 'src', 'ecoser', 'recipes', 'andalucia_awy.yaml')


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


def test_monitoreo_recipe_keeps_order_and_passes_categorical():
	r = recipe.load(AWY)
	mr = fetch.monitoreo_recipe(r)
	assert [v['name'] for v in mr['variables']] == ['precipitation', 'eto', 'lulc']
	lulc = mr['variables'][2]
	assert lulc['categorical'] is True and 'resample' not in lulc and 'aggregate' not in lulc  # monitoreo: the mode
	assert mr['crs'] == 'EPSG:25830' and mr['study']['resolution'] == 100
	assert mr['period'] == ['1991-01-01', '2020-12-31']


def test_unknown_earth_engine_key_is_refused():
	r = recipe.load(AWY)
	r['inputs']['eto']['colour'] = 'red'
	with pytest.raises(ValueError, match='unknown keys colour'):
		fetch.monitoreo_recipe(r)


class FakeServices:
	def __init__(self, apps):
		self.APPS, self.app, self.project = apps, None, 'unset'

	def set_app(self, name):
		self.app = name

	def init(self, project=None):
		self.project = project
		return project or ('shared' if self.app else None)


def test_connect_as_ecoser_with_the_shared_account_without_a_project():
	s = FakeServices(('python', 'ecoser'))
	assert fetch.connect(s) == 'shared' and s.app == 'ecoser' and s.project is None
	s = FakeServices(('python', 'ecoser'))
	assert fetch.connect(s, 'mine') == 'mine' and s.app == 'ecoser'


def test_connect_with_a_monitoreo_that_does_not_know_ecoser():
	s = FakeServices(('python',))
	assert fetch.connect(s) is None and s.app is None


SWY = os.path.join(HERE, '..', 'src', 'ecoser', 'recipes', 'andalucia_swy.yaml')


def test_swy_recipe_has_twelve_variables_per_monthly_input():
	r = recipe.load(SWY)
	assert recipe.check(r) == []
	names = [v['name'] for v in fetch.monitoreo_recipe(r)['variables']]
	assert names[:12] == [f'precipitation_m{m:02d}' for m in range(1, 13)]
	assert names[12:24] == [f'eto_m{m:02d}' for m in range(1, 13)] and names[24:] == ['lulc', 'dem']
	jul = fetch.monitoreo_recipe(r)['variables'][6]
	assert jul['season'] == ['07-01', '07-31'] and jul['temporal'] == 'annual' and jul['metric'] == 'sum'


@pytest.mark.parametrize('change, text', [
	({'season': ['01-01', '03-31']}, 'leave season out'),
	({'temporal': 'monthly'}, 'metric: sum, temporal: annual'),
])
def test_monthly_input_problems(change, text):
	r = recipe.load(SWY)
	r['inputs']['precipitation'].update(change)
	assert any(text in p for p in recipe.check(r)), recipe.check(r)
