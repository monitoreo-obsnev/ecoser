import pytest

from ecoser.models import MODELS


def test_args_awy():
	m = MODELS['annual_water_yield']
	r = {'parameters': {'seasonality_constant': 5}, 'name': 'x'}
	paths = {k: f'/{k}' for k in m.required_inputs({})}
	a = m.args(r, paths, {'biophysical': '/b.csv'}, '/ws')
	assert a['seasonality_constant'] == 5.0 and a['lulc_path'] == '/lulc' and a['biophysical_table_path'] == '/b.csv'
	assert 'sub_watersheds_path' not in a
	with pytest.raises(ValueError, match='seasonality_constant'):
		m.args({}, paths, {'biophysical': '/b.csv'}, '/ws')


def test_args_carbon_sequestration_only_with_two_maps():
	m = MODELS['carbon']
	a = m.args({}, {'lulc_bas': '/a'}, {'carbon_pools': '/p'}, '/ws')
	assert a['calc_sequestration'] is False and 'lulc_alt_path' not in a
	a = m.args({}, {'lulc_bas': '/a', 'lulc_alt': '/b'}, {'carbon_pools': '/p'}, '/ws')
	assert a['calc_sequestration'] is True and a['lulc_alt_path'] == '/b'


@pytest.mark.invest
@pytest.mark.parametrize('name', list(MODELS))
def test_input_ids_exist_in_invest(name):
	"""The args that ecoser writes are inputs of the MODEL_SPEC of natcap.invest."""
	import importlib
	m = MODELS[name]
	try:
		spec = importlib.import_module(m.MODULE).MODEL_SPEC
	except ImportError:
		pytest.skip('natcap.invest is not installed')
	ids = {i.id for i in spec.inputs}
	args = [v['arg'] for v in m.INPUTS.values()] + [v['arg'] for v in m.TABLES.values()]
	args += [v['arg'] for v in m.PARAMETERS.values()]
	assert set(args) <= ids, set(args) - ids


def swy_params():
	return {'threshold_flow_accumulation': 1000, 'alpha_m': '1/12', 'beta_i': 1, 'gamma': 1,
	        'flow_dir_algorithm': 'MFD'}


def swy_paths():
	p = {k: f'/{k}.tif' for k in ('lulc', 'dem', 'soil_group')}
	p['aoi'] = '/aoi.gpkg'
	for name in ('precipitation', 'eto'):
		p.update({f'{name}_m{m:02d}': f'/{name}_{m}.tif' for m in range(1, 13)})
	return p


def test_args_swy_writes_the_month_tables(tmp_path):
	import csv
	m = MODELS['seasonal_water_yield']
	a = m.args({'parameters': swy_params(), 'name': 'x'}, swy_paths(), {'biophysical': '/b.csv', 'rain_events': '/r.csv'},
	           str(tmp_path))
	assert a['alpha_m'] == '1/12' and a['beta_i'] == 1.0 and a['flow_dir_algorithm'] == 'MFD'
	assert a['user_defined_local_recharge'] is False and a['monthly_alpha'] is False
	with open(a['precip_raster_table'], newline='') as f:
		rows = list(csv.DictReader(f))
	assert [int(r['month']) for r in rows] == list(range(1, 13)) and rows[0]['path'] == '/precipitation_1.tif'


def test_args_swy_takes_a_local_month_table(tmp_path):
	m = MODELS['seasonal_water_yield']
	paths = {k: v for k, v in swy_paths().items() if not k.startswith('eto_')}
	paths['eto'] = '/eto_months.csv'
	a = m.args({'parameters': swy_params()}, paths, {'biophysical': '/b', 'rain_events': '/r'}, str(tmp_path))
	assert a['et0_raster_table'] == '/eto_months.csv'


def test_args_swy_needs_every_parameter_and_month(tmp_path):
	m = MODELS['seasonal_water_yield']
	tabs = {'biophysical': '/b', 'rain_events': '/r'}
	p = swy_params()
	del p['gamma']
	with pytest.raises(ValueError, match='gamma'):
		m.args({'parameters': p}, swy_paths(), tabs, str(tmp_path))
	with pytest.raises(ValueError, match='one of D8, MFD'):
		m.args({'parameters': {**swy_params(), 'flow_dir_algorithm': 'X'}}, swy_paths(), tabs, str(tmp_path))
	paths = swy_paths()
	del paths['precipitation_m07']
	with pytest.raises(ValueError, match=r'\[7\]'):
		m.args({'parameters': swy_params()}, paths, tabs, str(tmp_path))


def test_month_names_and_seasons():
	from ecoser import models
	assert models.base('precipitation_m01') == 'precipitation' and models.base('lulc') == 'lulc'
	assert models.base('x_m13') == 'x_m13'
	assert models.month_season(2) == ['02-01', '02-29'] and models.month_season(4) == ['04-01', '04-30']
