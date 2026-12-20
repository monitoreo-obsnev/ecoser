"""Tests of the desktop app (ecoser.app), without Earth Engine: projects, the form, a run of Carbon with local files in
another process, the results, the updater and the interface (Streamlit AppTest)."""

import json
import os
import time

import numpy as np
import pytest
import yaml

from ecoser.app import projects, results, sources, updater

gdal = pytest.importorskip('osgeo.gdal')
from osgeo import ogr, osr  # noqa: E402

MAIN = os.path.join(os.path.dirname(__file__), '..', 'src', 'ecoser', 'app', 'main.py')


@pytest.fixture
def data(tmp_path, monkeypatch):
	monkeypatch.setenv(projects.DATA_ENV, str(tmp_path / 'data'))
	return tmp_path / 'data'


def _raster(path, a, nodata=-1, dtype=None):
	dt = gdal.GDT_Int16 if a.dtype.kind == 'i' else gdal.GDT_Float32
	ds = gdal.GetDriverByName('GTiff').Create(str(path), a.shape[1], a.shape[0], 1, dtype or dt)
	ds.SetGeoTransform((450000, 100, 0, 4110000, 0, -100))
	s = osr.SpatialReference()
	s.ImportFromEPSG(25830)
	ds.SetProjection(s.ExportToWkt())
	b = ds.GetRasterBand(1)
	b.WriteArray(a)
	if nodata is not None:
		b.SetNoDataValue(nodata)
	ds = None


def _area(path):
	s = osr.SpatialReference()
	s.ImportFromEPSG(25830)
	v = ogr.GetDriverByName('GPKG').CreateDataSource(str(path))
	layer = v.CreateLayer('area', s, ogr.wkbPolygon)
	layer.CreateField(ogr.FieldDefn('ws_id', ogr.OFTInteger))
	f = ogr.Feature(layer.GetLayerDefn())
	f.SetField('ws_id', 1)
	f.SetGeometry(ogr.CreateGeometryFromWkt('POLYGON((450000 4107000,454000 4107000,454000 4110000,450000 4110000,'
	                                        '450000 4107000))'))
	layer.CreateFeature(f)
	v = None


def _carbon_project(name='demo'):
	folder = projects.create(name, 'andalucia_awy')
	a = np.ones((30, 40), 'int16')
	a[:, 20:] = 2
	a[0, 0] = -1
	_raster(folder / 'files' / 'lulc.tif', a)
	_area(folder / 'files' / 'area.gpkg')
	(folder / 'files' / 'pools.csv').write_text('lucode,c_above,c_below,c_soil,c_dead,source,doi,scope\n'
	                                            '1,50,10,60,5,test values,,test\n2,5,2,40,0,test values,,test\n')
	projects.save_recipe(folder, 'model: carbon\nname: demo\narea: files/area.gpkg\ncrs: EPSG:25830\nresolution: 100\n'
	                     'inputs:\n  lulc_bas: {file: files/lulc.tif}\ntables:\n  carbon_pools: files/pools.csv\n')
	return folder


def test_projects(data):
	assert set(projects.templates()) >= {'andalucia_awy', 'andalucia_swy', 'andalucia_swy_52ic'}
	f = projects.create('my test!', 'andalucia_swy_52ic')
	assert f.name == 'my_test' and (f / 'recipe.yaml').exists() and (f / 'files').is_dir()
	assert list(projects.projects()) == ['my_test']
	with pytest.raises(ValueError):
		projects.create('my test', 'andalucia_awy')  # exists
	with pytest.raises(ValueError):
		projects.safe_name('  !! ')
	assert projects.save_upload(f, '../../evil name.GPKG', b'x') == 'files/evil_name.gpkg'
	assert (f / 'files' / 'evil_name.gpkg').read_bytes() == b'x'
	with pytest.raises(ValueError):
		projects.save_upload(f, 'script.py', b'x')
	r, problems = projects.check(f)
	assert any('no file' in p for p in problems)  # the local files of the example are not there
	with pytest.raises(ValueError):
		projects.save_recipe(f, 'model: [')


def test_settings(data):
	assert projects.ee_project() is None  # the shared account by default
	projects.save_settings({'account': 'own', 'project': ' my-ee '})
	assert projects.ee_project() == 'my-ee'
	projects.save_settings({'account': 'shared', 'project': 'my-ee'})
	assert projects.ee_project() is None


@pytest.mark.invest
def test_run_carbon_in_another_process(data):
	pytest.importorskip('natcap.invest')
	folder = _carbon_project()
	r, problems = projects.check(folder)
	assert problems == []
	run = projects.start(folder, None, update=False)
	with pytest.raises(RuntimeError):
		projects.start(folder, None, update=False)  # one run at a time
	end = time.time() + 300
	while projects.status(run)['state'] == 'running' and time.time() < end:
		time.sleep(0.5)
	projects.wait(run, timeout=60)
	s = projects.status(run)
	assert s['state'] == 'done', projects.log_tail(run)
	assert projects.active() is None
	assert s['earth_engine'] is False and s['project'] is None  # local files alone: no Earth Engine
	ran = yaml.safe_load((run / 'recipe.yaml').read_text(encoding='utf-8'))
	assert os.path.isabs(ran['inputs']['lulc_bas']['file']) and 'project' not in ran
	out = results.outputs(run / 'workspace')
	storage = [p for p in out['rasters'] if p.name.startswith('c_storage_bas')]
	assert storage
	sm = results.summary(storage[0])
	assert sm['pixels'] == 1199 and sm['nodata'] == 1 and sm['max'] == 125 and sm['min'] == 47  # 50+10+60+5 per ha
	assert sm['pixel_area_m2'] == 10000
	assert json.loads((run / 'workspace' / 'ecoser_run.json').read_text())['model'] == 'carbon'
	z = results.zip_run(run)
	assert z[:2] == b'PK'
	projects.delete_run(run)
	assert not run.exists()


def test_failed_run_says_why(data):
	folder = _carbon_project('bad')
	(folder / 'files' / 'lulc.tif').unlink()
	projects.save_recipe(folder, projects.recipe_text(folder))
	run = projects.start(folder, None, update=False)
	end = time.time() + 120
	while projects.status(run)['state'] == 'running' and time.time() < end:
		time.sleep(0.3)
	projects.wait(run, timeout=60)
	s = projects.status(run)
	assert s['state'] == 'failed' and s.get('error') and s.get('pid')
	assert projects.active() is None
	projects.delete_run(run)


def test_preview_and_summary(tmp_path):
	a = np.arange(12, dtype='float32').reshape(3, 4)
	_raster(tmp_path / 'a.tif', a, nodata=0)
	s = results.summary(tmp_path / 'a.tif')
	assert s['pixels'] == 11 and s['nodata'] == 1 and s['sum'] == 66 and s['max'] == 11
	img, (lo, hi) = results.preview(tmp_path / 'a.tif', max_size=8)
	assert img.dtype == np.uint8 and img.shape == (3, 4, 4)
	assert img[0, 0, 3] == 0 and img[2, 3, 3] == 255  # NoData transparent
	assert lo < hi
	big, _ = results.preview(tmp_path / 'a.tif', max_size=80)
	assert big.shape == (30, 40, 4)  # small rasters: bigger pixels
	assert results.colours(np.array([[np.nan, 0.0, 1.0]]), 0, 1)[0, 2, :3].tolist() == [253, 231, 37]


def test_vector_table(tmp_path):
	_area(tmp_path / 'a.gpkg')
	cols, rows = results.vector_table(tmp_path / 'a.gpkg')
	assert cols == ['ws_id'] and rows == [{'ws_id': 1}]


def test_sources_of_the_form(data):
	ex = sources.example_sources('seasonal_water_yield', 'precipitation')
	assert ex and all('file' not in s for s in ex)
	assert sources.example_sources('carbon', 'precipitation') == []
	opts = dict((lab, v) for lab, v in sources.table_options('seasonal_water_yield', 'biophysical'))
	assert any(isinstance(v, dict) and v.get('cn') == '52ic' for v in opts.values())  # built by ecoser
	assert any(v == 'swy_biophysical_plantilla.csv' for v in opts.values())
	assert all(v != 'carbon_pools_plantilla.csv' for v in opts.values())  # other columns
	var = {'index': 'PRECIP', 'sensor': 'CHIRPS', 'ref': 1}
	spec = sources.catalog_spec(var, example={'collection': 'X', 'metric': 'sum', 'temporal': 'annual',
	                                          'interannual': 'mean', 'season': ['01-01', '01-31']}, monthly=True)
	assert spec['metric'] == 'sum' and 'season' not in spec and spec['index'] == 'PRECIP'
	assert sources.file_exts({'kind': 'vector'})[0] == '.gpkg'
	f = projects.create('form', 'andalucia_awy')
	r = yaml.safe_load(projects.recipe_text(f))
	r['resolution'] = 250
	sources.write(f, r)
	assert yaml.safe_load(projects.recipe_text(f))['resolution'] == 250
	assert (f / 'recipe.yaml.bak').exists()


def test_updater_decisions():
	env = 'name: ecoser\ndependencies:\n  - python=3.12  # comment\n'
	dev = {'version': '0.0.1', 'commit': None, 'editable': True, 'ref': None}
	inst = {'version': '0.1.0', 'commit': None, 'editable': False, 'ref': 'v0.1.0'}
	assert updater.check(current=dev, newest=('v0.2.0', env))['state'] == 'development'
	assert updater.check(current=inst, newest=(None, None))['state'] == 'offline'
	assert updater.check(current=inst, newest=('v0.1.0', env))['state'] == 'current'
	assert updater.check(current=inst, newest=('v0.2.0', env), recorded=env.replace('  # comment', ''))[
		'state'] == 'available'  # comments do not count
	assert updater.check(current=inst, newest=('v0.2.0', env), recorded=env + '  - gdal\n')[
		'state'] == 'needs_installer'
	assert updater.check(current=inst, newest=('v0.2.0', env + '  - "monitoreo @ https://x/v1.zip"\n'),
	                     recorded=env)['state'] == 'available'  # the pin of monitoreo does not need the installer
	assert updater.message({'state': 'needs_installer', 'tag': 'v0.2.0'})
	assert updater.ARCHIVE.format(ref='v0.2.0').endswith('/archive/v0.2.0.zip')


def test_projects_without_a_name(data):
	assert list(projects.templates(pilots=False)) == ['global_awy', 'global_carbon', 'global_swy']
	assert 'pilot of Andalucía' in projects.template_label('andalucia_awy')
	assert 'anywhere' in projects.template_label('global_carbon')
	a = projects.create(None, 'global_carbon')
	b = projects.create('  ', 'global_carbon')
	c = projects.create(None, 'global_awy')
	assert (a.name, b.name, c.name) == ('carbon_1', 'carbon_2', 'awy_1')
	assert 'model: carbon' in projects.recipe_text(a)


def test_examples_run_as_they_are(data):
	"""An example of each model of EXAMPLES: its recipe has no problems that can be seen without Earth Engine, its area
	is the watershed of Sierra Nevada, and the water models take it as their watersheds."""
	for model, short in (('carbon', 'carbon'), ('annual_water_yield', 'awy'), ('seasonal_water_yield', 'swy')):
		folder = projects.create_example(model)
		assert folder.name == f'example_{short}_1'
		r, problems = projects.check(folder)
		assert problems == [], (model, problems)
		raw = yaml.safe_load(projects.recipe_text(folder))
		assert raw['area'] == 'files/study_area.gpkg' and raw['area_source'] == projects.EXAMPLE_SOURCE
		assert raw['crs'] == 'EPSG:25830' and raw['period'] == ['1991-01-01', '2020-12-31']
		name = {'annual_water_yield': 'watersheds', 'seasonal_water_yield': 'aoi'}.get(model)
		if name:
			assert raw['inputs'][name] == {'file': 'files/study_area.gpkg'}
	with pytest.raises(ValueError, match='no example'):
		projects.create_example('pollination')


def test_rename_and_delete(data):
	folder = _carbon_project('demo')
	run = folder / 'runs' / '20261220-120000'
	run.mkdir()
	(run / 'recipe.yaml').write_text(f"area: {folder / 'files' / 'area.gpkg'}\n", encoding='utf-8')
	(run / 'status.json').write_text('{"state": "done"}', encoding='utf-8')
	projects.create('other', 'global_carbon')
	with pytest.raises(ValueError, match='already exists'):
		projects.rename(folder, 'other')
	new = projects.rename(folder, 'sierra nevada')
	assert new.name == 'sierra_nevada' and not folder.exists()
	assert str(new / 'files' / 'area.gpkg') in (new / 'runs' / run.name / 'recipe.yaml').read_text(encoding='utf-8')
	assert projects.rename(new, 'sierra_nevada') == new
	(new / 'runs' / run.name / 'status.json').write_text(json.dumps({'state': 'running', 'pid': os.getpid()}),
	                                                     encoding='utf-8')
	with pytest.raises(RuntimeError, match='in progress'):
		projects.delete(new)
	with pytest.raises(RuntimeError, match='in progress'):
		projects.rename(new, 'x')
	(new / 'runs' / run.name / 'status.json').write_text('{"state": "done"}', encoding='utf-8')
	projects.delete(new)
	assert list(projects.projects()) == ['other']
	with pytest.raises(ValueError, match='not a project'):
		projects.delete(data)


def test_projects_page(data):
	st_testing = pytest.importorskip('streamlit.testing.v1')
	at = st_testing.AppTest.from_file(MAIN, default_timeout=120).run()
	assert not at.exception
	box = [s for s in at.selectbox if s.label == 'What to model'][0]
	assert not any('andalucia' in o for o in box.options)  # the pilots, only when asked for
	box.set_value('global_carbon')
	[b for b in at.button if b.label == 'Create project'][0].click().run()
	assert not at.exception
	assert list(projects.projects()) == ['carbon_1']
	at.radio(key='page').set_value('Projects').run()
	at.text_input(key='rename_carbon_1').set_value('my area').run()
	at.button(key='dorename_carbon_1').click().run()
	assert not at.exception
	assert list(projects.projects()) == ['my_area']
	assert at.button(key='delete_my_area').disabled
	at.checkbox(key='sure_my_area').check().run()
	at.button(key='delete_my_area').click().run()
	assert not at.exception
	assert projects.projects() == {}
	[b for b in at.button if b.label == 'Create a ready-to-run example'][0].click().run()  # of global_awy, the first
	assert not at.exception
	assert list(projects.projects()) == ['example_awy_1']
	assert at.radio(key='page').value == 'Run'
	at.radio(key='page').set_value('Projects').run()
	at.checkbox(key='new_pilots').check().run()
	assert any('andalucia_awy' in o for o in [s for s in at.selectbox if s.label == 'What to model'][0].options)


def test_launcher_pages():
	from ecoser.app import launcher
	assert 'Safari 16.4' in launcher.old_safari_page(8601)
	assert '&lt;b&gt;' in launcher.loading('<b>')  # escaped


def test_interface(data):
	st_testing = pytest.importorskip('streamlit.testing.v1')
	_carbon_project()
	at = st_testing.AppTest.from_file(MAIN, default_timeout=120).run()
	assert not at.exception
	assert at.title[0].value == 'Ecosystem services fed by MonitorEO'
	for page in ('Recipe', 'Run', 'Results', 'Parameter tables', 'About'):
		at.radio(key='page').set_value(page).run()
		assert not at.exception, page
	at.radio(key='page').set_value('Recipe').run()
	[r for r in at.radio if r.key and r.key.endswith('how_lulc_alt')][0].set_value('file').run()
	assert not at.exception
	[b for b in at.button if b.label == 'Save the recipe'][0].click().run()
	saved = yaml.safe_load(projects.recipe_text(projects.projects()['demo']))
	assert saved['inputs']['lulc_alt'] == {'file': 'files/lulc.tif'}


def test_updater_skips_a_release_that_failed(tmp_path, monkeypatch):
	monkeypatch.setattr(updater.sys, 'prefix', str(tmp_path))
	updater._remember_failed('v0.2.0', prefix=str(tmp_path))
	assert updater.failed_tags(prefix=str(tmp_path)) == {'v0.2.0'}
	inst = {'version': '0.1.0', 'commit': None, 'editable': False, 'ref': 'v0.1.0'}
	env = 'name: ecoser\n'
	monkeypatch.setattr(updater, 'failed_tags', lambda prefix=None: {'v0.2.0'})
	assert updater.check(current=inst, newest=('v0.2.0', env), recorded=env)['state'] == 'failed_before'


def test_form_keeps_the_keys_it_does_not_show(data):
	st_testing = pytest.importorskip('streamlit.testing.v1')
	folder = _carbon_project()
	text = ('model: carbon\nname: demo\narea: files/area.gpkg\ncrs: EPSG:25830\nresolution: 100\ninputs:\n'
	        '  lulc_bas: {image: ESA/WorldCover/v200, band: Map, categorical: true, resample: mode_x}\n'
	        'tables:\n  carbon_pools: files/pools.csv\n')
	projects.save_recipe(folder, text)
	at = st_testing.AppTest.from_file(MAIN, default_timeout=120)
	at.session_state['go_page'] = 'Recipe'
	at.session_state['go_project'] = 'demo'
	at.run()
	assert not at.exception
	assert not [i for i in at.info if 'not saved' in i.value]  # the form reads the recipe as it is
	radio = [r for r in at.radio if r.key and r.key.endswith('how_lulc_alt')][0]
	radio.set_value('file').run()
	[b for b in at.button if b.label == 'Save the recipe'][0].click().run()
	saved = yaml.safe_load(projects.recipe_text(folder))
	assert saved['inputs']['lulc_bas']['resample'] == 'mode_x'  # kept
	assert saved['inputs']['lulc_alt'] == {'file': 'files/lulc.tif'}
	# saved in the tab YAML: the form shows the new recipe, not its old widgets
	projects.save_recipe(folder, projects.recipe_text(folder).replace('resolution: 100', 'resolution: 250'))
	at.run()
	res = [n for n in at.number_input if n.label == 'Pixel size (m)'][0]
	assert res.value == 250


@pytest.mark.invest
def test_selftest():
	pytest.importorskip('natcap.invest')
	from ecoser.app import launcher
	assert launcher.selftest(window=False) == 0


def test_upload_where_it_goes(data):
	"""Each input with my file and each table has its own uploader: the file goes to files/ and is chosen."""
	st_testing = pytest.importorskip('streamlit.testing.v1')
	folder = _carbon_project()
	at = st_testing.AppTest.from_file(MAIN, default_timeout=120)
	at.session_state['go_page'] = 'Recipe'
	at.session_state['go_project'] = 'demo'
	at.run()
	[r for r in at.radio if r.key and r.key.endswith('how_lulc_alt')][0].set_value('file').run()
	tif = (folder / 'files' / 'lulc.tif').read_bytes()
	[u for u in at.get('file_uploader') if u.key == 'upl_demo_lulc_alt'][0].set_value(
		('Future cover.tif', tif, 'image/tiff')).run()
	assert not at.exception
	assert (folder / 'files' / 'Future_cover.tif').exists()
	[u for u in at.get('file_uploader') if u.key == 'upl_demo_carbon_pools'][0].set_value(
		('my pools.csv', b'lucode,c_above,c_below,c_soil,c_dead\n1,1,1,1,0\n', 'text/csv')).run()
	assert not at.exception
	[b for b in at.button if b.label == 'Save the recipe'][0].click().run()
	saved = yaml.safe_load(projects.recipe_text(folder))
	assert saved['inputs']['lulc_alt'] == {'file': 'files/Future_cover.tif'}
	assert saved['tables']['carbon_pools'] == 'files/my_pools.csv'


def test_upload_extensions():
	from ecoser.app import sources
	vec = {'kind': 'vector'}
	assert '.dbf' in sources.upload_exts(vec) and '.dbf' not in sources.file_exts(vec)
	assert sources.file_exts({'kind': 'raster', 'monthly': True}) == ('.csv',)
	assert sources.pick_upload(['files/a.dbf', 'files/a.shp', 'files/a.prj'], sources.file_exts(vec)) == 'files/a.shp'
	assert sources.pick_upload(['files/a.dbf'], sources.file_exts(vec)) is None


def test_upload_names(data):
	assert projects.upload_name('C:\\data\\Lulc 2020.TIF') == 'files/Lulc_2020.tif'
	with pytest.raises(ValueError, match='with letters'):
		projects.upload_name('数据.tif')
	with pytest.raises(ValueError, match='not a file the recipes use'):
		projects.upload_name('a.exe')


def test_a_local_monthly_table(tmp_path):
	from ecoser.models import seasonal_water_yield as swy
	t = tmp_path / 'files' / 'p.csv'
	t.parent.mkdir()
	for m in range(1, 13):
		(t.parent / f'p{m:02d}.tif').write_text('x')
	t.write_text('\ufeffMonth,Path\n' + ''.join(f'{m},p{m:02d}.tif\n' for m in range(1, 13)), encoding='utf-8')
	assert swy.month_paths(str(t))[1] == str(t.parent / 'p01.tif')  # relative to the table, as InVEST reads it
	assert swy.month_problems(str(t)) == []
	(t.parent / 'p12.tif').unlink()
	assert swy.month_problems(str(t)) == [f'{t}: rasters not found (relative paths are to the folder of the table): '
	                                      'p12.tif']
	t.write_text('month,path\n1,p01.tif\n')
	assert swy.month_problems(str(t)) == [f'{t}: it needs the months 1 to 12, once each']


def test_a_monthly_table_with_a_month_twice_or_of_the_excel_of_spain(tmp_path):
	from ecoser.models.seasonal_water_yield import month_paths, month_problems
	t = tmp_path / 'p.csv'
	t.write_text('month,path\n' + ''.join(f'{m},p{m}.tif\n' for m in range(1, 12)) + '11,again.tif\n', encoding='utf-8')
	assert any('month 11 again' in p for p in month_problems(str(t)))
	t.write_bytes(('Month;Path\n' + ''.join(f'{m};lluvia_{m}_año.tif\n' for m in range(1, 13))).encode('cp1252'))
	months = month_paths(str(t))
	assert sorted(months) == list(range(1, 13)) and months[3] == str(tmp_path / 'lluvia_3_año.tif')


def _crop_zip(path):
	"""A zip like the crop data of InVEST: model_data with its four tables, and the sample of Crop Production."""
	import zipfile
	d = path.parent / 'zipsrc' / 'CropProduction'
	(d / 'model_data').mkdir(parents=True)
	(d / 'sample_user_data').mkdir()
	for f in ('crop_to_percentile_yield.csv', 'crop_to_climate_bin.csv', 'crop_to_observed_yield.csv'):
		(d / 'model_data' / f).write_text('crop_name,path\nwheat,x.tif\n', encoding='utf-8')
	(d / 'model_data' / 'crop_nutrient.csv').write_text('crop_name,percentrefuse\nwheat,0\n', encoding='utf-8')
	a = np.array([[1, 20], [5, 20]], 'int16')
	_raster(d / 'sample_user_data' / 'landcover.tif', a)
	(d / 'sample_user_data' / 'landcover_to_crop_table.csv').write_text('crop_name,lucode\nwheat,20\n', encoding='utf-8')
	drv = ogr.GetDriverByName('ESRI Shapefile')
	s = osr.SpatialReference()
	s.ImportFromEPSG(25830)
	v = drv.CreateDataSource(str(d / 'sample_user_data' / 'aggregate_shape.shp'))
	lyr = v.CreateLayer('aggregate_shape', s, ogr.wkbPolygon)
	f = ogr.Feature(lyr.GetLayerDefn())
	f.SetGeometry(ogr.CreateGeometryFromWkt('POLYGON((450000 4109800,450200 4109800,450200 4110000,450000 4110000,'
	                                        '450000 4109800))'))
	lyr.CreateFeature(f)
	v = None
	with zipfile.ZipFile(path, 'w') as z:
		for p in d.rglob('*'):
			z.write(p, p.relative_to(d.parent).as_posix())
	return path


def test_crop_data_and_its_example(data, tmp_path):
	from ecoser.app import cropdata
	with pytest.raises(ValueError, match='download the crop data'):
		projects.create_example('crop_production')
	z = _crop_zip(tmp_path / 'CropProduction.zip')
	seen = []
	m = cropdata.download('3.21.0', url=z.as_uri(), progress=lambda done, total: seen.append(done))
	assert m == data / 'crop_data' / 'CropProduction-3.21.0' / 'model_data' and seen
	assert projects.settings()['crop_data'] == str(m)
	assert cropdata.model_data('3.21.0') == m and cropdata.sample_data('3.21.0') == m.parent / 'sample_user_data'
	folder = projects.create_example('crop_production')
	assert folder.name == 'example_crop_1'
	raw = yaml.safe_load(projects.recipe_text(folder))
	assert raw['inputs']['lulc'] == {'file': 'files/landcover.tif'} and raw['area'] == 'files/aggregate_shape.shp'
	assert raw['tables']['landcover_to_crop'] == 'files/landcover_to_crop_table.csv'
	assert raw['tables']['observed_yield'] == str(m / 'crop_to_observed_yield.csv')
	assert raw['crs'] == 'EPSG:25830'
	r, problems = projects.check(folder)
	assert problems == []  # the codes 1 and 5 grow no crop: landcover_to_crop lists only the crops


def test_crop_data_zip_outside_its_folder(tmp_path):
	import zipfile
	from ecoser.app import cropdata
	z = tmp_path / 'bad.zip'
	with zipfile.ZipFile(z, 'w') as f:
		f.writestr('../evil.txt', 'x')
	with zipfile.ZipFile(z) as f, pytest.raises(ValueError, match='outside'):
		cropdata._extract(f, tmp_path / 'out')


def test_units_of_the_outputs(tmp_path):
	"""The unit of each output comes from the MODEL_SPEC of InVEST (UDUNITS), with the results suffix; output/ and
	output/per_pixel/ of Annual Water Yield are outputs too."""
	pytest.importorskip('natcap.invest')
	ws = tmp_path / 'workspace'
	for f in ('output/per_pixel/wyield_awy.tif', 'output/per_pixel/fractp_awy.tif', 'intermediate/veg_awy.tif',
	          'output/watershed_results_wyield_awy.csv', 'inputs/lulc.tif', 'taskgraph_cache/x.tif'):
		(ws / f).parent.mkdir(parents=True, exist_ok=True)
		(ws / f).write_bytes(b'')
	out = results.outputs(ws)
	assert [p.relative_to(ws).as_posix() for p in out['rasters']] == [
		'output/per_pixel/fractp_awy.tif', 'output/per_pixel/wyield_awy.tif', 'intermediate/veg_awy.tif']
	spec = results.output_spec('annual_water_yield', ws, ws / 'output/per_pixel/wyield_awy.tif', 'awy')
	assert spec['units'] == 'mm' and 'water yield' in spec['about']
	assert results.output_spec('annual_water_yield', ws, ws / 'output/per_pixel/fractp_awy.tif', 'awy')['units'] == '1'
	assert results.output_spec('annual_water_yield', ws, ws / 'intermediate/veg_awy.tif', 'awy')['units'] is None
	table = results.output_spec('annual_water_yield', ws, ws / 'output/watershed_results_wyield_awy.csv', 'awy')
	assert table['fields']['wyield_mn'] == 'mm' and 'ws_id' not in table['fields']
	swy = results.output_spec('seasonal_water_yield', ws, ws / 'L_avail_swy.tif', 'swy')
	assert swy['units'] == 'mm year-1' and 'available' in swy['about']  # not L.tif with a suffix _avail_swy
	assert results.output_spec('carbon', ws, ws / 'c_storage_bas_c.tif', 'c')['units'] == 't ha-1'
	assert results.output_spec('crop_production', ws, ws / 'wheat_observed_production_x.tif', 'x')['units'] == 't ha-1'
	sm = {'sum': 10.0, 'pixel_area_m2': 900.0}
	assert results.total(sm, 't ha-1') == pytest.approx((0.9, 't'))
	assert results.total(sm, 'mm year-1') == pytest.approx((9.0, 'm3 year-1'))
	assert results.total(sm, '1') is None and results.total({'sum': 1.0, 'pixel_area_m2': None}, 'mm') is None
