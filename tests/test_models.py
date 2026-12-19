import os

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
	args = [v['arg'] for v in m.INPUTS.values() if 'arg' in v] + [v['arg'] for v in m.TABLES.values()]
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
	assert [int(r['month']) for r in rows] == list(range(1, 13)) and rows[0]['path'] == os.path.abspath('/precipitation_1.tif')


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


def test_swy_check_of_the_built_biophysical_table():
	m = MODELS['seasonal_water_yield']
	ok = {'tables': {'biophysical': {'cn': '52ic', 'kc': 'kc.csv', 'practice': 'mean', 'formula': 'exact'}},
	      'inputs': {}}
	assert m.check(ok) == []
	bad = {'tables': {'biophysical': {'cn': '52ic', 'kc': 'kc.csv', 'other': 1}}, 'inputs': {'cn': {'file': 'x'}}}
	problems = ' '.join(m.check(bad))
	assert 'other' in problems and 'practice' in problems and 'formula' in problems and 'leave out' in problems
	assert m.check({'tables': {'biophysical': {'cn': 'raster', 'kc': 'k'}}, 'inputs': {'cn': {'file': 'x'}}}) == []
	assert 'formula' in ' '.join(m.check({'tables': {'biophysical': {'cn': 'raster', 'kc': 'k'}},
	                                     'inputs': {'p0': {'file': 'x'}}}))
	assert 'need the table' in ' '.join(m.check({'tables': {'biophysical': 'b.csv'}, 'inputs': {'cn': {'file': 'x'}}}))


def test_args_swy_with_monthly_alpha(tmp_path):
	m = MODELS['seasonal_water_yield']
	p = dict(swy_params(), alpha_m='precipitation')
	a = m.args({'parameters': p}, swy_paths(), {'biophysical': '/b.csv', 'rain_events': '/r.csv',
	                                            'monthly_alpha': '/a.csv'}, str(tmp_path))
	assert a['monthly_alpha'] is True and a['monthly_alpha_path'] == '/a.csv' and 'alpha_m' not in a
	with pytest.raises(ValueError, match='monthly alpha'):
		m.args({'parameters': p}, swy_paths(), {'biophysical': '/b.csv', 'rain_events': '/r.csv'}, str(tmp_path))


def _raster(path, arr):
	from osgeo import osr
	from ecoser import prep
	srs = osr.SpatialReference()
	srs.ImportFromEPSG(25830)
	return prep.write_raster(str(path), arr, (500000, 100, 0, 4100000, 0, -100), srs.ExportToWkt(), -9999)


def test_swy_derive_52ic_and_alpha(tmp_path):
	pytest.importorskip('osgeo')
	import numpy as np
	from ecoser import prep, tables
	from test_cn52ic import kc_table
	m = MODELS['seasonal_water_yield']
	lulc = np.full((10, 10), 311, dtype=np.int16)
	lulc[:, :5] = 211
	lulc[0, 0] = -9999
	dem = np.tile(np.arange(10, dtype='float32') * 100 * 0.10, (10, 1))  # 10 %: every pixel >= 3 %
	paths = {'lulc': _raster(tmp_path / 'lulc.tif', lulc), 'dem': _raster(tmp_path / 'dem.tif', dem)}
	for mo in range(1, 13):
		paths[f'precipitation_m{mo:02d}'] = _raster(tmp_path / f'p{mo}.tif', np.full((10, 10), mo, dtype='float32'))
	r = {'tables': {'biophysical': {'cn': '52ic', 'kc': kc_table(tmp_path / 'kc.csv', [211, 311]),
	                                'practice': 'mean', 'formula': 'exact'}},
	     'parameters': {'alpha_m': 'precipitation'}}
	out, built = m.derive(r, paths, str(tmp_path / 'ws'), log=lambda *a: None)
	codes = prep.read_raster(out['lulc'])[0]
	assert codes[0, 0] == -9999 and set(np.unique(codes)) == {-9999, 2111, 3111}
	assert [x['lucode'] for x in tables.read(built['biophysical'])] == ['2111', '3111']
	alpha = tables.read(built['monthly_alpha'])
	assert float(alpha[0]['alpha']) == pytest.approx(12 / 78, abs=1e-6)


def test_swy_derive_cn_raster_from_p0(tmp_path):
	pytest.importorskip('osgeo')
	import numpy as np
	from ecoser import prep, tables
	from test_cn52ic import kc_table
	m = MODELS['seasonal_water_yield']
	lulc = np.full((4, 4), 7, dtype=np.int16)
	p0 = np.full((4, 4), 50.8, dtype='float32')
	p0[0, 0] = -9999
	paths = {'lulc': _raster(tmp_path / 'lulc.tif', lulc), 'p0': _raster(tmp_path / 'p0.tif', p0)}
	r = {'tables': {'biophysical': {'cn': 'raster', 'kc': kc_table(tmp_path / 'kc.csv', [7]), 'formula': 'exact'}},
	     'parameters': {'alpha_m': '1/12'}}
	out, built = m.derive(r, paths, str(tmp_path / 'ws'), log=lambda *a: None)
	codes = prep.read_raster(out['lulc'])[0]
	assert set(np.unique(codes)) == {-9999, 7050}
	assert [(x['lucode'], x['cn_b']) for x in tables.read(built['biophysical'])] == [('7050', '50')]
	assert 'monthly_alpha' not in built


def test_swy_derive_raster_refuses_bad_grids_and_values(tmp_path):
	pytest.importorskip('osgeo')
	import numpy as np
	from test_cn52ic import kc_table
	m = MODELS['seasonal_water_yield']
	kc = kc_table(tmp_path / 'kc.csv', [7])
	lulc = _raster(tmp_path / 'lulc.tif', np.full((4, 4), 7, dtype=np.int16))
	r = {'tables': {'biophysical': {'cn': 'raster', 'kc': kc, 'formula': 'exact'}}, 'parameters': {'alpha_m': '1/12'}}
	small = _raster(tmp_path / 'p0s.tif', np.full((3, 3), 20, dtype='float32'))
	with pytest.raises(ValueError, match='same grid'):
		m.derive(r, {'lulc': lulc, 'p0': small}, str(tmp_path / 'ws'), log=lambda *a: None)
	neg = _raster(tmp_path / 'p0n.tif', np.full((4, 4), -5, dtype='float32'))
	with pytest.raises(ValueError, match='P0'):
		m.derive(r, {'lulc': lulc, 'p0': neg}, str(tmp_path / 'ws'), log=lambda *a: None)
	big = _raster(tmp_path / 'cn.tif', np.full((4, 4), 120, dtype='float32'))
	with pytest.raises(ValueError, match='outside'):
		m.derive(r, {'lulc': lulc, 'cn': big}, str(tmp_path / 'ws'), log=lambda *a: None)


def test_cli_check_of_a_built_table(tmp_path):
	from ecoser import cli
	from test_cn52ic import kc_table
	kc_table(tmp_path / 'kc.csv', [311])
	(tmp_path / 'r.csv').write_text('month,events\n', encoding='utf-8')
	(tmp_path / 'r.yaml').write_text(
		"model: seasonal_water_yield\narea: a.gpkg\ncrs: EPSG:25830\nresolution: 100\n"
		"inputs: {lulc: {file: l.tif}, dem: {file: d.tif}, soil_group: {file: s.tif}, precipitation: {file: p.csv}, "
		"eto: {file: e.csv}, aoi: {file: a.gpkg}}\n"
		"tables: {biophysical: {cn: 52ic, kc: kc.csv, practice: mean, formula: exact}, rain_events: r.csv}\n"
		"parameters: {threshold_flow_accumulation: 1000, alpha_m: precipitation, beta_i: 1, gamma: 1, "
		"flow_dir_algorithm: MFD}\n", encoding='utf-8')
	assert cli.main(['check', str(tmp_path / 'r.yaml')]) == 1  # no Kc for most classes, and rain_events empty
	from ecoser import recipe
	r = recipe.load(str(tmp_path / 'r.yaml'))
	assert r['tables']['biophysical']['kc'] == str(tmp_path / 'kc.csv')


def test_swy_derive_kc_fao56(tmp_path):
	pytest.importorskip('osgeo')
	import numpy as np
	from ecoser import prep, tables
	m = MODELS['seasonal_water_yield']
	lulc = np.full((10, 10), 323, dtype=np.int16)
	lulc[:, :5] = 223
	dem = np.tile(np.arange(10, dtype='float32') * 100 * 0.10, (10, 1))
	h = np.full((10, 10), 1.0, dtype='float32')
	h[9, 9] = -9999  # no height: takes the median Kc of its class, not NoData
	paths = {'lulc': _raster(tmp_path / 'lulc.tif', lulc), 'dem': _raster(tmp_path / 'dem.tif', dem),
	         'canopy_height': _raster(tmp_path / 'h.tif', h)}
	for mo in range(1, 13):  # NDVI 0.65 (fc 0.5 between 0.15 and 0.85... squared: 0.51) in winter, 0.15 in summer
		v = 0.15 if mo in (6, 7, 8) else 0.15 + 0.7 * 0.5 ** 0.5
		paths[f'ndvi_m{mo:02d}'] = _raster(tmp_path / f'n{mo}.tif', np.full((10, 10), v, dtype='float32'))
	r = {'tables': {'biophysical': {'cn': '52ic', 'kc': 'fao56', 'practice': 'mean', 'formula': 'exact',
	                                'ndvi_soil': 0.15, 'ndvi_veg': 0.85}},
	     'inputs': {'ndvi': {}, 'canopy_height': {}}, 'parameters': {'alpha_m': '1/12'}}
	assert m.check(r) == []
	out, built = m.derive(r, paths, str(tmp_path / 'ws'), log=lambda *a: None)
	codes = prep.read_raster(out['lulc'])[0]
	assert set(np.unique(codes)) == {223199, 323100}  # no NoData
	rows = {x['lucode']: x for x in tables.read(built['biophysical'])}
	# winter: Kc = 0.15 + 0.95 * min(1, 2 fc, fc^(1/2)) + 0.05 with fc 0.5 -> 0.87; summer: bare soil 0.20
	assert float(rows['323100']['kc_1']) == pytest.approx(0.87, abs=0.03)
	assert float(rows['323100']['kc_7']) == pytest.approx(0.20, abs=0.01)
	assert float(rows['223199']['kc_7']) == 0.45  # olive groves of FAO-56 footnote 24
	lulc[0, 0] = 999
	paths['lulc'] = _raster(tmp_path / 'lulc2.tif', lulc)
	with pytest.raises(ValueError, match='CORINE'):
		m.derive(r, paths, str(tmp_path / 'ws2'), log=lambda *a: None)


def test_swy_check_kc_fao56_messages():
	m = MODELS['seasonal_water_yield']
	bad = {'tables': {'biophysical': {'cn': '52ic', 'kc': 'fao56', 'practice': 'mean', 'formula': 'exact',
	                                  'ndvi_soil': 'x', 'u2': 9, 'rl': 400}}, 'inputs': {}}
	p = ' '.join(m.check(bad))
	assert 'canopy_height' in p and 'ndvi_soil' in p and 'ndvi_veg' in p and 'u2 must' in p and 'tmean' in p
