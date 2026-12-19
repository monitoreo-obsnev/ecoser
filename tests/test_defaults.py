"""The default recipes, that run without files: the tables and inputs that ecoser builds from maps of Earth Engine
(the pools of Carbon from maps of carbon, the PAWC of Annual Water Yield from SoilGrids), without Earth Engine."""

import numpy as np
import pytest

from ecoser import cli, fetch, models, prep, recipe, tables
from ecoser.models import annual_water_yield as awy, carbon

pytest.importorskip('osgeo')

GT = (500000.0, 100.0, 0.0, 4100000.0, 0.0, -100.0)


def _proj():
	from osgeo import osr
	s = osr.SpatialReference()
	s.ImportFromEPSG(25830)
	return s.ExportToWkt()


def raster(path, arr, nodata):
	return prep.write_raster(str(path), np.asarray(arr), GT, _proj(), nodata)


def test_the_carbon_pools_from_maps(tmp_path):
	lulc = np.array([[10] * 6 + [30] * 6] * 4, dtype=np.int16)  # 24 pixels of trees, 24 of grassland
	lulc[0, 0] = prep.NODATA_INT  # outside the area
	agb = np.where(lulc == 10, 50.0, 2.0).astype('float32')
	agb[1, 1] = np.nan  # a pixel without data does not count
	bgb = np.where(lulc == 10, 12.0, 4.0).astype('float32')
	soc = np.where(lulc == 10, 60, 40).astype(np.int16)
	paths = {'lulc_bas': raster(tmp_path / 'l.tif', lulc, prep.NODATA_INT),
	         'agb_carbon': raster(tmp_path / 'a.tif', agb, -9999.0),
	         'bgb_carbon': raster(tmp_path / 'b.tif', bgb, -9999.0),
	         'soil_carbon': raster(tmp_path / 's.tif', soc, -32768)}
	r = {'model': 'carbon', 'tables': {'carbon_pools': {'from': 'maps'}}}
	_, out = carbon.derive(r, paths, str(tmp_path / 'b'), log=lambda *a: None)
	rows = tables.read(out['carbon_pools'])
	assert [(r['lucode'], r['c_above'], r['c_below'], r['c_soil'], r['c_dead']) for r in rows] == [
		('10', '50.0', '12.0', '60.0', '0'), ('30', '2.0', '4.0', '40.0', '0')]
	assert 'Spawn et al. (2020)' in rows[0]['source'] and 'not estimated' in rows[0]['source']
	assert tables.check(rows, carbon.TABLES['carbon_pools']['columns'], strict=True) == []  # with its sources
	# a class with few pixels: its mean, with a warning; one without data in a map: an error
	lulc[3, 11] = 80
	paths['lulc_bas'] = raster(tmp_path / 'l2.tif', lulc, prep.NODATA_INT)
	said = []
	_, out = carbon.derive(r, paths, str(tmp_path / 'c'), log=said.append)
	assert tables.read(out['carbon_pools'])[-1]['scope'].endswith('1 pixels of the class (fewer than 10: an uncertain mean)')
	assert said[-1] == 'warning: carbon_pools: classes with fewer than 10 pixels with data, an uncertain mean: 80 (1)'
	agb[3, 11] = np.nan
	paths['agb_carbon'] = raster(tmp_path / 'a2.tif', agb, -9999.0)
	with pytest.raises(ValueError, match='class 80: no pixel with data in agb_carbon'):
		carbon.derive(r, paths, str(tmp_path / 'd'), log=lambda *a: None)


def test_the_default_recipe_of_carbon():
	r = recipe.load(str(models.__file__).replace('models/__init__.py', 'recipes/global_carbon.yaml'))
	assert recipe.check(r) == [] and cli.problems(r) == []
	assert [v['name'] for v in fetch.monitoreo_recipe(r)['variables']] == [
		'lulc_bas', 'agb_carbon', 'bgb_carbon', 'soil_carbon', 'mean_temperature', 'annual_precipitation', 'annual_pet']
	r4 = dict(r, inputs={k: v for k, v in r['inputs'].items() if k != 'annual_pet'})
	assert recipe.check(r4) == ["table carbon_pools: dead: ipcc2006 needs the input 'annual_pet'"]
	r2 = dict(r, inputs={k: v for k, v in r['inputs'].items() if k != 'soil_carbon'})
	assert recipe.check(r2) == ["table carbon_pools from maps: the input 'soil_carbon' is required"]
	r3 = dict(r, tables={'carbon_pools': {'from': 'ipcc'}})
	assert cli.problems(r3)[0].startswith('carbon_pools: table carbon_pools: ecoser builds it as {from: maps}')


@pytest.mark.parametrize('name, n', [('global_awy', 48), ('global_swy', 52)])
def test_the_default_recipes_of_water(name, n):
	r = recipe.load(str(models.__file__).replace('models/__init__.py', f'recipes/{name}.yaml'))
	assert recipe.check(r) == [] and cli.problems(r) == []
	v = fetch.monitoreo_recipe(r)['variables']
	assert len(v) == n  # the monthly inputs, twelve variables each; the layers of the soil, six
	if name == 'global_awy':
		assert 'categorical' not in next(x for x in v if x['name'] == 'biome')  # a layer of the catalog
	else:
		rain = next(x for x in v if x['name'] == 'rain_days_m01')
		assert rain['above'] == 1 and rain['metric'] == 'sum' and rain['season'] == ['01-01', '01-31']


def test_the_layers_of_soilgrids_are_a_variable_each():
	r = {'model': 'annual_water_yield', 'crs': 'EPSG:25830', 'resolution': 250,
	     'inputs': {'wv0033': {'image': 'ISRIC/SoilGrids250m/v2_0/wv0033', 'band': 'val_{top}_{bottom}cm_mean',
	                           'scale': 0.001}}}
	v = fetch.monitoreo_recipe(r)['variables']
	assert [x['name'] for x in v] == ['wv0033_d0_5', 'wv0033_d5_15', 'wv0033_d15_30', 'wv0033_d30_60',
	                                  'wv0033_d60_100', 'wv0033_d100_200']
	assert v[0]['band'] == 'val_0_5cm_mean' and v[-1]['band'] == 'val_100_200cm_mean' and v[0]['scale'] == 0.001
	assert models.base('wv0033_d100_200') == 'wv0033' and models.base('precipitation_m01') == 'precipitation'
	r['inputs']['wv0033']['band'] = 'val_0_5cm_mean'
	with pytest.raises(ValueError, match='names the depth of each layer'):
		fetch.monitoreo_recipe(r)


def test_the_pawc_from_soilgrids(tmp_path):
	shape = (2, 3)
	paths = {}
	for t, b in prep.SOILGRIDS_LAYERS_CM:
		paths[models.layer_name('wv0033', t, b)] = raster(tmp_path / f'w33_{t}.tif', np.full(shape, 0.30, 'float32'),
		                                                   -9999.0)
		paths[models.layer_name('wv1500', t, b)] = raster(tmp_path / f'w15_{t}.tif', np.full(shape, 0.10, 'float32'),
		                                                   -9999.0)
		cf = 0.5 if t >= 30 else 0.0  # stones below 30 cm
		paths[models.layer_name('cfvo', t, b)] = raster(tmp_path / f'cf_{t}.tif', np.full(shape, cf, 'float32'),
		                                                 -9999.0)
	depth = np.array([[300, 3000, -9999], [1000, 2000, 20000]], dtype='float32')  # mm
	paths['depth_to_root_rest_layer'] = raster(tmp_path / 'd.tif', depth, -9999.0)
	r = {'model': 'annual_water_yield', 'inputs': {}}
	out, _ = awy.derive(r, paths, str(tmp_path / 'p'), log=lambda *a: None)
	pawc = prep.read_raster(out['pawc'])[0]
	assert pawc[0, 0] == pytest.approx(0.20)  # 30 cm: all above the stones
	assert pawc[0, 1] == pytest.approx((30 * 0.2 + 170 * 0.1) / 200)  # 3 m of soil: the 200 cm of SoilGrids
	assert pawc[1, 2] == pytest.approx((30 * 0.2 + 170 * 0.1) / 200)  # 20 m of soil: the 200 cm of SoilGrids
	assert pawc[0, 2] == -1  # no depth: no data
	assert pawc[1, 0] == pytest.approx((30 * 0.2 + 70 * 0.1) / 100)


def test_awy_needs_the_pawc_or_its_layers():
	r = {'model': 'annual_water_yield', 'inputs': {'wv0033': {}, 'cfvo': {}}}
	assert awy.check(r) == ["input 'pawc' is required, or the layers of SoilGrids 2.0 for ecoser to compute it: "
	                        "'wv1500'"]
	assert awy.check({'inputs': {'pawc': {'file': 'p.tif'}}}) == []


def test_the_crop_data_folder(tmp_path):
	from ecoser.models import crop_production as cp
	d = tmp_path / 'CropProduction' / 'model_data'
	d.mkdir(parents=True)
	for f in cp.CROP_DATA.values():
		(d / f).write_text('crop_name,path\n')
	assert cp.crop_data_tables(str(d))['climate_bin'] == str(d / 'crop_to_climate_bin.csv')
	assert cp.crop_data_tables(str(d.parent)) == cp.crop_data_tables(str(d))  # the folder that holds model_data
	assert cp.crop_data_tables(str(tmp_path)) == {} and cp.crop_data_tables('') == {}


def test_the_depth_to_bedrock_covers_only_spain(tmp_path):
	from osgeo import ogr, osr

	def area(name, x0, y0, epsg=4326):
		s = osr.SpatialReference()
		s.ImportFromEPSG(epsg)
		s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
		ds = ogr.GetDriverByName('GPKG').CreateDataSource(str(tmp_path / name))
		lyr = ds.CreateLayer('a', s, ogr.wkbPolygon)
		f = ogr.Feature(lyr.GetLayerDefn())
		d = 0.1 if epsg == 4326 else 10000
		f.SetGeometry(ogr.CreateGeometryFromWkt(f'POLYGON(({x0} {y0},{x0 + d} {y0},{x0 + d} {y0 + d},{x0} {y0}))'))
		lyr.CreateFeature(f)
		ds = None
		return str(tmp_path / name)

	r = {'model': 'annual_water_yield', 'inputs': {'depth_to_root_rest_layer': {
		'image': fetch.BEDROCK, 'band': 'BDTICM', 'scale': 10, 'unit': 'mm'}}}
	assert fetch.coverage_warnings({**r, 'area': area('granada.gpkg', -3.5, 37.0)}) == []
	assert fetch.coverage_warnings({**r, 'area': area('utm.gpkg', 450000, 4100000, 25830)}) == []  # Granada, in UTM
	said = fetch.coverage_warnings({**r, 'area': area('paris.gpkg', 2.3, 48.8)})
	assert len(said) == 1 and said[0].startswith('input depth_to_root_rest_layer: the depth to bedrock of MonitorEO '
	                                             'covers only Spain')
	assert fetch.coverage_warnings({**r, 'area': area('tenerife.gpkg', -16.6, 28.2)}) == []
	assert fetch.coverage_warnings({**r, 'area': area('mallorca.gpkg', 2.8, 39.6)}) == []
	assert len(fetch.coverage_warnings({**r, 'area': area('madeira.gpkg', -17.0, 32.7)})) == 1
	assert 'monitoreo.bedrock clip' in said[0]
	assert fetch.coverage_warnings({**r, 'area': {'wdpa_id': 1}}) == []  # a region: its extent is not known here


# --- the values by default of the tables built from maps, each from its source (ecoser.defaults) ---

from ecoser import defaults  # noqa: E402
from ecoser.models import seasonal_water_yield as swy  # noqa: E402


def test_the_curve_numbers_of_tr55_for_worldcover():
	cn = defaults.curve_numbers()
	assert set(cn) == {10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}  # every class of WorldCover v200
	assert cn[10][0] == (36, 60, 73, 79) and 'Woods, fair' in cn[10][1]  # TR-55 Table 2-2c
	assert cn[30][0] == (49, 69, 79, 84) and cn[40][0] == (67, 78, 85, 89)
	assert cn[50][0] == (77, 85, 90, 92) and cn[80][0] == (98, 98, 98, 98)
	assert all(a <= b <= c <= d for (a, b, c, d), _ in cn.values())  # A drains best


def test_the_root_depth_of_schenk_and_jackson_by_biome():
	assert defaults.root_depth(10, 12) == (1, 1710.0, 'Mediterranean shrubland/woodland')
	assert defaults.root_depth(30, 12) == (1, 1200.0, 'Semi-arid steppe')
	assert defaults.root_depth(10, 6) == (1, 580.0, 'Boreal forest')
	assert defaults.root_depth(40, 4) == (1, 400.0, 'Meadows in the forest zone')
	assert defaults.root_depth(80, 12) == (0, 0.0, None)  # water, built-up, snow: no vegetation
	biomes, sj = defaults.root_types()
	assert set(biomes) == set(range(1, 15)) | {99}  # every biome of RESOLVE
	with pytest.raises(ValueError, match='biome 15'):
		defaults.root_depth(10, 15)


def test_the_climate_of_ipcc_and_its_litter():
	zone = defaults.climate_zone([15, 15, 20, 5, -3, np.nan], [400, 900, 1500, 600, 300, 500],
	                             [1200, 800, 1300, 500, 400, 600])
	assert zone.tolist() == ['warm_temperate_dry', 'warm_temperate_moist', 'tropical', 'cold_temperate_moist',
	                         'boreal_dry', None]
	lit = defaults.litter()
	assert lit['warm_temperate_dry'][0] == pytest.approx((28.2 + 20.3) / 2)
	assert lit['boreal_moist'][0] == pytest.approx((39 + 55) / 2)


def test_the_annual_kc_weighted_by_et0_and_its_range():
	kc = np.array([[0.2], [1.0]] + [[0.5]] * 10)
	eto = np.array([[100.0], [0.0]] + [[0.0]] * 10)
	assert defaults.annual_kc(kc, eto)[0] == pytest.approx(0.2)  # only the months with ET0 count
	assert defaults.annual_kc(np.full((12, 1), 0.7), np.full((12, 1), 50.0))[0] == pytest.approx(0.7)
	assert np.isnan(defaults.annual_kc(np.ones((12, 1)), np.zeros((12, 1)))[0])
	said = defaults.kc_out_of_range({1012: 0.1, 2012: 0.5, 3012: 1.3})
	assert len(said) == 2 and said[0].startswith('WorldCover 10 in biome 12: annual Kc 0.10 outside the range of FAO-56')


def test_the_dual_soil_groups_are_d(tmp_path):
	g = np.array([[1, 2, 3, 4], [14, 24, 34, -1]], dtype=np.int16)
	out = swy.soil_groups(raster(tmp_path / 'g.tif', g, -1), str(tmp_path), log=lambda *a: None)
	assert prep.read_raster(out)[0].tolist()[0] == [1, 2, 3, 4]
	assert prep.read_raster(out)[0].tolist()[1][:3] == [4, 4, 4]
	plain = raster(tmp_path / 'p.tif', np.array([[1, 2]], dtype=np.int16), -1)
	assert swy.soil_groups(plain, str(tmp_path)) == plain  # nothing to change
	with pytest.raises(ValueError, match=r'values \[7\]'):
		swy.soil_groups(raster(tmp_path / 'b.tif', np.array([[1, 7]], dtype=np.int16), -1), str(tmp_path))


def test_the_rain_events_from_maps(tmp_path):
	paths = {f'rain_days_m{m:02d}': raster(tmp_path / f'r{m}.tif', np.array([[m, m + 2], [np.nan, m]], 'float32'),
	                                       -9999.0) for m in range(1, 13)}
	rows = tables.read(swy.rain_events_table(paths, str(tmp_path)))
	assert [(r['month'], r['events']) for r in rows][:2] == [('1', '1.67'), ('2', '2.67')]
	assert tables.warnings(rows) == []
	r = {'model': 'seasonal_water_yield', 'inputs': {}, 'tables': {'rain_events': {'from': 'maps'}}}
	assert 'table rain_events from maps: the input rain_days (monthly) is required' in swy.check(r)


def test_the_swy_biophysical_of_tr55(tmp_path):
	kc = tmp_path / 'kc.csv'
	kc.write_text('lucode,' + ','.join(f'kc_{m}' for m in range(1, 13)) + ',source,doi,scope\n'
	              + '\n'.join(f'{c},' + ','.join(['0.5'] * 12) + ',s,,x' for c in (10, 80)) + '\n')
	rows = tables.read(swy.biophysical_tr55(str(kc), str(tmp_path / 'b.csv'), [10, 80]))
	assert [(r['lucode'], r['cn_a'], r['cn_d']) for r in rows] == [('10', '36', '79'), ('80', '98', '98')]
	assert rows[0]['source'].startswith('CN: USDA SCS (1986), TR-55 Table 2-2c: Woods, fair')
	with pytest.raises(ValueError, match='no CN or Kc for the classes'):
		swy.biophysical_tr55(str(kc), str(tmp_path / 'c.csv'), [10, 20])
	r = {'model': 'seasonal_water_yield', 'inputs': {}, 'tables': {'biophysical': {'cn': 'tr55', 'kc': 'fao56'}}}
	assert any('cn: tr55 is for the classes of ESA WorldCover' in p for p in swy.check(r))


def test_the_carbon_litter_of_ipcc(tmp_path):
	lulc = np.array([[10] * 4 + [30] * 4] * 2, dtype=np.int16)
	ones = np.ones(lulc.shape, 'float32')
	mat = np.where(np.arange(8) < 2, 15.0, 5.0)[None, :].repeat(2, 0).astype('float32')  # warm and cold temperate
	paths = {'lulc_bas': raster(tmp_path / 'l.tif', lulc, prep.NODATA_INT),
	         'agb_carbon': raster(tmp_path / 'a.tif', ones, -9999.0), 'bgb_carbon': raster(tmp_path / 'b.tif', ones,
	                                                                                       -9999.0),
	         'soil_carbon': raster(tmp_path / 's.tif', ones, -9999.0),
	         'mean_temperature': raster(tmp_path / 't.tif', mat, -9999.0),
	         'annual_precipitation': raster(tmp_path / 'p.tif', ones * 400, -9999.0),
	         'annual_pet': raster(tmp_path / 'e.tif', ones * 1000, -9999.0)}
	t = {'from': 'maps', 'dead': 'ipcc2006', 'forest': [10]}
	r = {'model': 'carbon', 'tables': {'carbon_pools': t}}
	_, out = carbon.derive(r, paths, str(tmp_path / 'o'), log=lambda *a: None)
	rows = {x['lucode']: x for x in tables.read(out['carbon_pools'])}
	# trees: half warm temperate dry (24.25), half cold temperate dry (27.5); grassland: 0
	assert float(rows['10']['c_dead']) == pytest.approx((24.25 + 27.5) / 2, abs=0.01)
	assert rows['30']['c_dead'] == '0' and 'not forest' in rows['30']['source']
	assert carbon.check_built({'from': 'maps', 'dead': 'ipcc2006'})[0].startswith('table carbon_pools: dead')
	assert carbon.check_built({'from': 'maps', 'dead': 'x', 'forest': [10]})[0].startswith('table carbon_pools: dead must')


def test_the_awy_biophysical_from_maps(tmp_path):
	lulc = np.array([[10, 10, 30, 30], [80, 50, 30, 10]], dtype=np.int16)
	biome = np.full(lulc.shape, 12, dtype=np.int16)
	biome[1, 3] = 4
	f = lambda name, a, nd=-9999.0: raster(tmp_path / f'{name}.tif', a, nd)
	paths = {'lulc': f('lulc', lulc, prep.NODATA_INT), 'biome': f('biome', biome, -1),
	         'canopy_height': f('h', np.where(lulc == 10, 8.0, 0.3).astype('float32'))}
	for m in range(1, 13):
		paths[f'ndvi_m{m:02d}'] = f(f'n{m}', np.where(lulc == 10, 0.8, 0.3).astype('float32'))
		paths[f'eto_monthly_m{m:02d}'] = f(f'e{m}', np.full(lulc.shape, 100.0, 'float32'))
	said = []
	out_paths, out = awy.biophysical_from_maps({'from': 'maps', 'ndvi_soil': 0.1, 'ndvi_veg': 0.9}, paths,
	                                           str(tmp_path / 'o'), said.append)
	rows = {int(r['lucode']): r for r in tables.read(out['biophysical'])}
	assert sorted(rows) == [1012, 1004, 3012, 5012, 8012] or sorted(rows) == [1004, 1012, 3012, 5012, 8012]
	assert rows[1012]['root_depth'] == '1710' and rows[1004]['root_depth'] == '1040'
	assert rows[3012]['root_depth'] == '1200' and rows[8012]['lulc_veg'] == '0' and rows[8012]['kc'] == '1.05'
	assert rows[5012]['lulc_veg'] == '0' and 0.15 <= float(rows[3012]['kc']) < float(rows[1012]['kc']) <= 1.3
	assert tables.warnings(list(rows.values())) == []
	codes = prep.read_raster(out_paths['lulc'])[0]
	assert codes.tolist() == [[1012, 1012, 3012, 3012], [8012, 5012, 3012, 1004]]
	r = {'model': 'annual_water_yield', 'inputs': {'pawc': {}}, 'tables': {'biophysical': {'from': 'maps'}}}
	p = awy.check(r)
	assert any('ndvi_soil is required' in x for x in p) and any("the input 'biome' is required" in x for x in p)


def test_the_source_of_the_rain_events():
	from ecoser.models import seasonal_water_yield as swy
	src, doi = swy.rain_source({'collection': 'ECMWF/ERA5_LAND/DAILY_AGGR', 'band': 'total_precipitation_sum',
	                            'unit': 'mm', 'above': 1.0})
	assert doi == '10.5194/essd-13-4349-2021' and 'the days with 1 mm or more' in src
	assert swy.rain_source({'file': 'rain.csv'}) == ('the input rain_days: rain.csv', '')


def test_the_layers_of_soilgrids_cannot_be_files():
	r = recipe.load(str(models.__file__).replace('models/__init__.py', 'recipes/global_awy.yaml'))
	r['inputs']['wv0033'] = {'file': 'wv.tif'}
	assert any("give the input 'pawc' instead" in p for p in recipe.check(r))
