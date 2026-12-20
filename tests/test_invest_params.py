"""Import of the parameters of InVEST Workbench (invest_params), with parameter sets written by natcap.invest."""

import json
import os

import numpy as np
import pytest

from ecoser import cli, invest_params, prep, recipe

pytest.importorskip('osgeo')


def _lulc(path, epsg=25830, size=30.0):
	from osgeo import osr
	s = osr.SpatialReference()
	s.ImportFromEPSG(epsg)
	return prep.write_raster(str(path), np.ones((3, 3), dtype=np.int16), (500000.0, size, 0.0, 4100000.0, 0.0, -size),
	                         s.ExportToWkt(), -9999)


def _paramset(path, args, model_id, relative=False):
	from natcap.invest import datastack
	datastack.build_parameter_set(args, model_id, str(path), relative=relative)
	return str(path)


def test_annual_water_yield(tmp_path):
	files = {k: tmp_path / f for k, f in (('lulc', 'lulc.tif'), ('ws', 'ws.gpkg'), ('bio', 'bio.csv'),
	                                       ('p', 'p.tif'), ('demand', 'demand.csv'))}
	_lulc(files['lulc'])
	for k in ('ws', 'bio', 'p', 'demand'):
		files[k].write_text('x')
	args = {'workspace_dir': str(tmp_path / 'ws_out'), 'results_suffix': '', 'n_workers': -1,
	        'lulc_path': str(files['lulc']), 'precipitation_path': str(files['p']), 'eto_path': '',
	        'watersheds_path': str(files['ws']), 'biophysical_table_path': str(files['bio']),
	        'seasonality_constant': '5', 'demand_table_path': str(files['demand']), 'other_arg': 'x'}
	model, a = invest_params.read(_paramset(tmp_path / 'p.invest.json', args, 'annual_water_yield', relative=True))
	assert model == 'annual_water_yield' and a['lulc_path'] == str(files['lulc'])  # relative made absolute
	r, notes = invest_params.to_recipe(model, a, 'awy')
	assert r['inputs'] == {'lulc': {'file': str(files['lulc'])}, 'precipitation': {'file': str(files['p'])},
	                       'watersheds': {'file': str(files['ws'])}}  # eto empty: left out
	assert r['tables'] == {'biophysical': str(files['bio'])} and r['parameters'] == {'seasonality_constant': 5}
	assert (r['area'], r['crs'], r['resolution']) == (str(files['ws']), 'EPSG:25830', 30)
	assert 'left out: the water demand and its scarcity (ecoser does not compute it)' in notes
	assert 'args that ecoser does not know, left out: other_arg' in notes
	# what is missing is what recipe.check says
	assert recipe.check(r) == ["input 'eto' is required by annual_water_yield",
	                           "input 'depth_to_root_rest_layer' is required by annual_water_yield",
	                           "input 'pawc' is required, or the layers of SoilGrids 2.0 for ecoser to compute it: "
	                           "'wv0033', 'wv1500', 'cfvo'"]


def test_carbon_and_the_cli(tmp_path, capsys):
	_lulc(tmp_path / 'bas.tif', epsg=4326, size=0.001)  # geographic: no CRS for InVEST
	(tmp_path / 'pools.csv').write_text('x')
	args = {'workspace_dir': 'w', 'lulc_bas_path': str(tmp_path / 'bas.tif'), 'calc_sequestration': False,
	        'lulc_alt_path': str(tmp_path / 'bas.tif'), 'carbon_pools_path': str(tmp_path / 'pools.csv'),
	        'do_valuation': False, 'price_per_metric_ton_of_c': '43', 'missing_file': ''}
	p = _paramset(tmp_path / 'c.invest.json', args, 'carbon')
	model, a = invest_params.read(p)
	r, notes = invest_params.to_recipe(model, a)
	assert r['inputs'] == {'lulc_bas': {'file': str(tmp_path / 'bas.tif')}} and 'crs' not in r
	assert notes == ['the future land cover was left out: calc_sequestration is off in these parameters',
	                 'no study area in these parameters: set it in the step Study area and period',
	                 'the CRS and the pixel size could not be taken from the land cover (it needs a projected CRS in '
	                 'metres with an EPSG code): set them in the step Study area and period']  # no valuation note: it is off
	out = tmp_path / 'recipe.yaml'
	assert cli.main(['import', p, str(out)]) == 0
	text = out.read_text()
	assert text.startswith('# Recipe imported from the parameters of InVEST Workbench c.invest.json\n# - the future')
	assert 'model: carbon\nname: recipe\n' in text
	assert cli.main(['import', p, str(out)]) == 2  # it does not overwrite
	assert 'exists' in capsys.readouterr().err


def test_seasonal_water_yield_and_the_old_format(tmp_path):
	args = {'precip_raster_table': '/nowhere/precip.csv', 'alpha_m': '1/12', 'beta_i': '1', 'gamma': '1.0',
	        'threshold_flow_accumulation': '1000', 'flow_dir_algorithm': 'MFD', 'user_defined_climate_zones': True,
	        'monthly_alpha': False, 'aoi_path': 'aoi.shp'}
	p = tmp_path / 'old.invs.json'
	p.write_text(json.dumps({'args': args, 'model_name': 'natcap.invest.seasonal_water_yield.seasonal_water_yield',
	                         'invest_version': '3.9.0'}))
	model, a = invest_params.read(str(p))  # the pyname of InVEST 3.9: its last part is the id
	r, notes = invest_params.to_recipe(model, a)
	assert r['parameters'] == {'threshold_flow_accumulation': 1000, 'alpha_m': '1/12', 'beta_i': 1, 'gamma': 1.0,
	                           'flow_dir_algorithm': 'MFD'}
	aoi = str(tmp_path / 'aoi.shp')  # relative: to the folder of the parameters, even if it is not there
	# /nowhere/precip.csv is a path of macOS or Linux: on Windows, a path of another system, kept by its name
	precip = 'precip.csv' if os.name == 'nt' else '/nowhere/precip.csv'
	assert r['inputs']['precipitation'] == {'file': precip} and r['area'] == aoi
	assert 'ecoser does not run Seasonal Water Yield with climate zones of your own: it was left out' in notes
	assert notes[-1] == ('files not found on this computer (upload them in the step Recipe): '
	                     + ', '.join(sorted([precip, aoi])))


def test_not_a_parameter_set(tmp_path):
	for text, match in (('{"a": 1}', 'it has no args'), ('not json', 'not a parameter set'),
	                    ('{"model_id": "ndr", "args": {}}', "does not run the model 'ndr'")):
		with pytest.raises(ValueError, match=match):
			invest_params.read(text=text)


def test_a_project_from_the_parameters(tmp_path, monkeypatch):
	from ecoser.app import projects
	monkeypatch.setenv('ECOSER_DATA_DIR', str(tmp_path))
	data = json.dumps({'model_id': 'crop_production_percentile',
	                   'args': {'landcover_raster_path': 'lulc.tif', 'landcover_to_crop_table_path': 'l2c.csv'}})
	folder, notes = projects.create_from_invest('my run', data.encode(), 'x/c.invest.json')
	assert folder.name == 'my_run' and (folder / 'files').is_dir()
	text = (folder / 'recipe.yaml').read_text()
	assert 'model: crop_production\nname: my_run\n' in text and 'landcover_to_crop: l2c.csv' in text
	with pytest.raises(ValueError, match='already exists'):
		projects.create_from_invest('my run', data.encode(), 'c.invest.json')
	with pytest.raises(ValueError, match='not text'):
		projects.create_from_invest('other', b'\xff\xfe\x00', 'c.invest.json')
	folder, _ = projects.create_from_invest(None, data.encode(), 'c.invest.json')  # named by its model
	assert folder.name == 'crop_1'


def test_older_parameter_sets(tmp_path):
	(tmp_path / 'cur.tif').write_text('x')
	p = tmp_path / 'old.invs.json'
	p.write_text('\ufeff' + json.dumps({'model_name': 'natcap.invest.carbon', 'invest_version': '3.8.0',
	                                      'args': {'lulc_cur_path': 'cur.tif', 'lulc_fut_path': 'fut.tif',
	                                               'calc_sequestration': True, 'do_redd': False}}), encoding='utf-8')
	model, a = invest_params.read(str(p))  # with the BOM of Notepad
	r, notes = invest_params.to_recipe(model, a)
	assert r['inputs'] == {'lulc_bas': {'file': str(tmp_path / 'cur.tif')}, 'lulc_alt': {'file': str(tmp_path / 'fut.tif')}}
	assert notes[-1] == f"files not found on this computer (upload them in the step Recipe): {tmp_path / 'fut.tif'}"
	p.write_text(json.dumps({'model_name': 'natcap.invest.hydropower.hydropower_water_yield',
	                         'args': {'lulc_path': 'cur.tif'}}))
	assert invest_params.read(str(p))[0] == 'annual_water_yield'
	p.write_text(json.dumps({'model_name': 'natcap.invest.seasonal_water_yield.seasonal_water_yield',
	                         'args': {'precip_dir': '/p', 'aoi_path': 5}}))
	with pytest.raises(ValueError, match='aoi_path: 5 is not a path'):
		invest_params.read(str(p))
	p.write_text(json.dumps({'model_name': 'natcap.invest.seasonal_water_yield.seasonal_water_yield',
	                         'args': {'precip_dir': '/p'}}))
	r, notes = invest_params.to_recipe(*invest_params.read(str(p)))
	assert any(n.startswith('left out: precip_dir (a folder of monthly rasters)') for n in notes)
	assert not any('do not know' in n for n in notes)


def test_the_grid_needs_metres_and_an_epsg_code(tmp_path):
	from osgeo import osr
	s = osr.SpatialReference()
	s.SetFromUserInput('ESRI:102003')
	p = prep.write_raster(str(tmp_path / 'esri.tif'), np.ones((2, 2), dtype=np.int16),
	                      (0.0, 30.0, 0.0, 0.0, 0.0, -30.0), s.ExportToWkt(), -9999)
	assert invest_params._grid(p) is None
	assert invest_params._grid(_lulc(tmp_path / 'ft.tif', epsg=2236)) is None  # US survey feet
	assert invest_params._grid(_lulc(tmp_path / 'm.tif')) == ('EPSG:25830', 30)


def test_paths_of_another_system_and_decimal_commas(tmp_path):
	"""A parameter set of Windows on macOS or Linux (or the reverse): the files by their names, found next to the
	parameter set if they are there; a decimal comma of the Workbench in Spanish read as a point."""
	import json
	import os
	if os.name == 'nt':
		pytest.skip('the paths of Windows are those of this system')
	(tmp_path / 'lulc.tif').write_bytes(b'')
	p = tmp_path / 'awy.invest.json'
	p.write_text(json.dumps({'model_id': 'annual_water_yield', 'args': {
		'lulc_path': 'C:\\data\\lulc.tif', 'biophysical_table_path': 'D:/tablas/bio.csv', 'seasonality_constant': '5,5'}}),
		encoding='utf-8')
	model, args = invest_params.read(str(p))
	assert args['lulc_path'] == str(tmp_path / 'lulc.tif') and args['biophysical_table_path'] == 'bio.csv'
	r, notes = invest_params.to_recipe(model, args, 'awy')
	assert r['parameters']['seasonality_constant'] == 5.5
	assert any('files not found' in n and 'bio.csv' in n and 'D:' not in n for n in notes)
