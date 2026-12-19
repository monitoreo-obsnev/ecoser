"""Tests of the study area and period of a project (ecoser.app.study), without Earth Engine: the area from a rectangle,
an uploaded file or a region of MonitorEO (with a fake monitoreo), the suggested grid, the recipe it writes, the
period and its warnings, and the page of the app (Streamlit AppTest)."""

import datetime as dt
import io
import os
import zipfile

import pytest
import yaml

from ecoser import recipe as recipes
from ecoser.app import projects, study

gdal = pytest.importorskip('osgeo.gdal')
from osgeo import ogr, osr  # noqa: E402

MAIN = os.path.join(os.path.dirname(__file__), '..', 'src', 'ecoser', 'app', 'main.py')
SQUARE = 'POLYGON((450000 4107000,454000 4107000,454000 4110000,450000 4110000,450000 4107000))'


@pytest.fixture
def project(tmp_path, monkeypatch):
	monkeypatch.setenv(projects.DATA_ENV, str(tmp_path / 'data'))
	return projects.create('demo', 'andalucia_awy')


def _vector(path, driver, wkts, epsg=25830, field='nombre'):
	s = None
	if epsg:
		s = osr.SpatialReference()
		s.ImportFromEPSG(epsg)
	ds = ogr.GetDriverByName(driver).CreateDataSource(str(path))
	lyr = ds.CreateLayer('zonas', s, ogr.wkbUnknown)
	lyr.CreateField(ogr.FieldDefn(field, ogr.OFTString))
	for i, w in enumerate(wkts):
		f = ogr.Feature(lyr.GetLayerDefn())
		f.SetField(field, f'zona {i + 1}')
		f.SetGeometry(ogr.CreateGeometryFromWkt(w))
		lyr.CreateFeature(f)
	ds = None


def _rows(path):
	ds = ogr.Open(str(path))
	lyr = ds.GetLayer(0)
	return [(f['name'], f['ws_id'], f['subws_id']) for f in lyr], lyr.GetSpatialRef().GetAuthorityCode(None)


def test_a_rectangle(project):
	s = study.save_bbox(project, [-3.6, 36.9, -2.6, 37.3])
	assert s['features'] == 1 and 3000 < s['area_km2'] < 4000  # 1 x 0.4 degrees at 37 N: about 3950 km²
	assert s['bounds'] == pytest.approx([-3.6, 36.9, -2.6, 37.3])
	rows, epsg = _rows(study.area_path(project))
	assert rows == [('rectangle', 1, 1)] and epsg == '4326'
	with pytest.raises(ValueError, match='west < east'):
		study.save_bbox(project, [-2, 36.9, -3, 37.3])


def test_a_zipped_shapefile_with_a_point_and_two_polygons(project, tmp_path):
	d = tmp_path / 'shp'
	d.mkdir()
	other = 'POLYGON((455000 4107000,456000 4107000,456000 4108000,455000 4107000))'
	_vector(d / 'zonas.shp', 'ESRI Shapefile', [SQUARE, other])
	buf = io.BytesIO()
	with zipfile.ZipFile(buf, 'w') as z:
		for p in d.iterdir():
			z.write(p, f'carpeta/{p.name}')
	s = study.save_upload(project, [('zonas.zip', buf.getvalue())])
	assert s['features'] == 2 and s['names'] == ['zona 1', 'zona 2']
	assert s['area_km2'] == pytest.approx(12.5, rel=0.01)  # 4 x 3 km + half of 1 x 1 km
	rows, epsg = _rows(study.area_path(project))
	assert rows == [('zona 1', 1, 1), ('zona 2', 2, 2)] and epsg == '25830'
	# the parts of a shapefile, without the .prj: refused
	parts = [(p.name, p.read_bytes()) for p in d.iterdir() if p.suffix != '.prj']
	with pytest.raises(ValueError, match=r'needs \.prj'):
		study.save_upload(project, parts)
	# a zip of the Finder of macOS: with the resource forks __MACOSX/._*
	buf = io.BytesIO()
	with zipfile.ZipFile(buf, 'w') as z:
		for p in d.iterdir():
			z.write(p, f'area/{p.name}')
			z.writestr(f'__MACOSX/area/._{p.name}', b'\x00\x05\x16\x07 resource fork')
	assert study.save_upload(project, [('zonas.zip', buf.getvalue())])['features'] == 2
	with pytest.raises(ValueError, match='upload a zipped shapefile'):
		study.save_upload(project, [('zonas.kml', b'x')])


def test_a_geopackage_and_a_geojson(project, tmp_path):
	_vector(tmp_path / 'a.gpkg', 'GPKG', [SQUARE])
	assert study.save_upload(project, [('a.gpkg', (tmp_path / 'a.gpkg').read_bytes())])['features'] == 1
	_vector(tmp_path / 'b.geojson', 'GeoJSON', ['POLYGON((-3.5 37,-3.4 37,-3.4 37.1,-3.5 37))'], epsg=4326,
	        field='name')
	s = study.save_upload(project, [('b.geojson', (tmp_path / 'b.geojson').read_bytes())])
	assert s['names'] == ['zona 1']
	_vector(tmp_path / 'p.gpkg', 'GPKG', ['POINT(450000 4107000)'])
	with pytest.raises(ValueError, match='has no polygons'):
		study.save_upload(project, [('p.gpkg', (tmp_path / 'p.gpkg').read_bytes())])


def test_a_region_of_monitoreo(project, monkeypatch):
	asked = {}

	class Areas:
		@staticmethod
		def save_region(spec, path):
			asked['spec'] = spec
			_vector(path, 'GPKG', ['POLYGON((-3.5 37,-3.4 37,-3.4 37.1,-3.5 37))'], epsg=4326, field='name')
			return path

		@staticmethod
		def basins_in(bbox, level):
			return {'type': 'FeatureCollection', 'features': []}

	monkeypatch.setattr(study, '_areas', lambda: Areas)
	region = study.basin_region(['2080703400', 2080703510.0])
	assert region == {'basin_id': [2080703400, 2080703510], 'upstream': True}
	assert study.basin_region([2080703400], upstream=False) == {'basin_id': [2080703400]}
	s = study.save_region(project, region)
	assert asked['spec'] == region and s['features'] == 1


def test_monitoreo_too_old(monkeypatch):
	import monitoreo.areas as areas
	monkeypatch.delattr(areas, 'save_region', raising=False)
	with pytest.raises(study.MonitoreoTooOld, match='update it'):
		study._areas()


def test_the_suggested_grid():
	assert study.suggest_crs([-3.6, 36.9, -2.6, 37.3]) == 'EPSG:25830'  # Granada: UTM 30N of ETRS89
	assert study.suggest_crs([-16.8, 28.0, -16.1, 28.6]) == 'EPSG:32628'  # Tenerife: outside ETRS89
	assert study.suggest_crs([-60.1, -3.2, -59.9, -3.0]) == 'EPSG:32721'  # Manaus: south
	assert study.suggest_crs([-122.5, 37.6, -122.3, 37.8]) == 'EPSG:32610'
	assert study.suggest_resolution(100) == 30 and study.suggest_resolution(4000) == 30
	assert study.suggest_resolution(20_000) == 50 and study.suggest_resolution(90_000) == 100
	assert study.suggest_resolution(1e9) == 5000


def test_the_recipe_gets_the_area_and_the_watersheds(project):
	assert study.is_area_file('files/study_area.gpkg') and study.is_area_file('./files/study_area.gpkg')
	assert not study.is_area_file('cuencas.gpkg') and not study.is_area_file({'wdpa_id': 1})
	assert not study.is_area_file('../files/study_area.gpkg')
	template = projects.recipe_text(project)
	study.save_bbox(project, [-3.6, 36.9, -2.6, 37.3])
	study.apply_area(project, {'bbox': [-3.6, 36.9, -2.6, 37.3]}, 'EPSG:25830', 100)
	r = yaml.safe_load(projects.recipe_text(project))
	assert r['area'] == study.AREA_FILE and r['area_source'] == {'bbox': [-3.6, 36.9, -2.6, 37.3]}
	assert r['crs'] == 'EPSG:25830' and r['resolution'] == 100
	assert r['inputs']['watersheds'] == {'file': study.AREA_FILE}
	assert list(r)[:5] == ['model', 'name', 'area', 'area_source', 'crs']
	assert not [p for p in recipes.check(r) if 'area_source' in p]  # a key the recipes know
	study.apply_period(project, '2001-01-01', '2020-12-31')
	study.apply_area(project, {'bbox': [-3.6, 36.9, -2.6, 37.3]}, 'EPSG:25830', 200, False)
	assert (project / 'recipe.yaml.bak').read_text(encoding='utf-8') == template  # its comments, after 3 writes
	r = yaml.safe_load(projects.recipe_text(project))
	assert r['period'] == ['2001-01-01', '2020-12-31'] and r['resolution'] == 200


def test_the_source_of_the_area():
	assert study.describe_source({'geojson': {'features': [1, 2]}}) == 'drawn on the map (2 polygons)'
	assert study.describe_source({'basin_id': [1], 'upstream': True}) == 'watersheds of HydroBASINS 1, with every basin upstream'
	assert study.describe_source({'wdpa_id': 389011}) == 'the region of MonitorEO wdpa_id 389011'
	assert study.describe_source(None) == 'from a file'


def test_the_grid_of_a_new_area():
	granada = {'bounds': [-3.6, 36.9, -2.6, 37.3], 'area_km2': 3950}
	assert study.grid_for(granada, {}) == ('EPSG:25830', 30)
	assert study.grid_for(granada, {'crs': 'EPSG:25830', 'resolution': 100}) == ('EPSG:25830', 100)  # kept
	chile = {'bounds': [-71.0, -34.0, -70.0, -33.0], 'area_km2': 10000}
	assert study.grid_for(chile, {'crs': 'EPSG:25830', 'resolution': 100}) == ('EPSG:32719', 50)


def test_the_period():
	assert study.check_period('2001-01-01', '2010-12-31') == ('2001-01-01', '2010-12-31')
	for start, end, message in (('2010-01-01', '2001-01-01', 'start before'), ('2001/01/01', '2010-01-01', 'YYYY'),
	                            ('2001-01-01', (dt.date.today() + dt.timedelta(days=2)).isoformat(), 'after today')):
		with pytest.raises(ValueError, match=message):
			study.check_period(start, end)
	p = study.presets(dt.date(2026, 12, 19))
	assert p['Last 10 full years (2016-2025)'] == ('2016-01-01', '2025-12-31')
	assert p['Climate normal 1991-2020'] == ('1991-01-01', '2020-12-31')


def test_the_warnings_of_the_period(monkeypatch):
	dates = {'precipitation': ('1981-01-01', None), 'eto': ('2000-02-24', '2025-06-30')}
	monkeypatch.setattr(study, 'data_dates', lambda spec: dates.get(spec.get('name')) if isinstance(spec, dict) else None)
	r = {'model': 'annual_water_yield', 'inputs': {'precipitation': {'name': 'precipitation'},
	                                               'eto': {'name': 'eto'}, 'lulc': {'file': 'x.tif'},
	                                               'cover': {'name': 'eto', 'categorical': True}}}
	w = study.period_warnings(r, '1991-01-01', '2025-12-31')
	assert len(w) == 2 and w[0].startswith('eto: its data begin on 2000-02-24') and 'end on 2025-06-30' in w[1]
	assert len(study.period_warnings(r, '2001-01-01', '2025-06-30')) == 0  # a monthly image dated the 1st
	w = study.period_warnings(r, '2020-01-01', '2024-12-31')
	assert len(w) == 1 and 'at least 10 years' in w[0]
	assert study.period_warnings({**r, 'model': 'carbon'}, '2020-01-01', '2024-12-31') == []


def test_the_data_dates_of_a_variable_of_the_catalog():
	pytest.importorskip('monitoreo')
	assert study.data_dates({'file': 'x.tif'}) is None
	d = study.data_dates({'index': 'NDVI', 'sensor': 'Sentinel-2'})
	assert d is None or d[0] <= '2017-12-31'


def test_the_page(project):
	st_testing = pytest.importorskip('streamlit.testing.v1')
	at = st_testing.AppTest.from_file(MAIN, default_timeout=120)
	at.session_state['page'] = 'Study area and period'
	at.session_state['project'] = 'demo'
	at.run()
	assert not at.exception
	assert any('Study area and period of demo' in t.value for t in at.title)
	study.save_bbox(project, [-3.6, 36.9, -2.6, 37.3])  # the map cannot be drawn on in AppTest
	study.apply_area(project, {'bbox': [-3.6, 36.9, -2.6, 37.3]}, 'EPSG:25830', 30)
	at.run()
	assert not at.exception
	assert any('Study area: 1 polygon (rectangle)' in s_.value for s_ in at.success)
	r = yaml.safe_load(projects.recipe_text(project))
	assert r['area'] == study.AREA_FILE and r['crs'] == 'EPSG:25830' and r['resolution'] == 30
	period = next(r for r in at.radio if r.label == 'Period')
	assert period.value == 'Climate normal 1991-2020'  # that of the example recipe
	last10 = next(o for o in period.options if o.startswith('Last 10 full years'))
	period.set_value(last10).run()
	next(b for b in at.button if b.label == 'Save period').click().run()
	assert not at.exception
	y = dt.date.today().year - 1
	assert yaml.safe_load(projects.recipe_text(project))['period'] == [f'{y - 9}-01-01', f'{y}-12-31']


def test_a_recipe_that_cannot_be_written_stays(project):
	before = projects.recipe_text(project)
	with pytest.raises(Exception):
		from ecoser.app import sources
		sources.write(project, {'model': 'carbon', 'area_source': object()})
	assert projects.recipe_text(project) == before
