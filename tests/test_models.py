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
