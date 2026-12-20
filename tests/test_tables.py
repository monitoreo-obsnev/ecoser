import json
import os

import pytest

from ecoser import tables
from ecoser.models import MODELS


def write(path, text):
	path.write_text(text, encoding='utf-8')
	return str(path)


COLS = MODELS['carbon'].TABLES['carbon_pools']['columns']


def test_good_table(tmp_path):
	p = write(tmp_path / 't.csv', 'lucode,c_above,c_above_min,c_above_max,c_below,c_soil,c_dead,source,doi,scope\n'
	                              '10,50,30,70,12,60,0,Test 2026,,Andalucía\n')
	assert tables.check(tables.read(p), COLS) == []
	out = tables.for_invest(p, COLS, str(tmp_path / 'o.csv'))
	assert open(out, encoding='utf-8').read().splitlines() == ['lucode,c_above,c_below,c_soil,c_dead',
	                                                          '10,50,12,60,0']


def test_bad_tables(tmp_path):
	p = write(tmp_path / 't.csv', 'lucode,c_above,c_above_min,c_above_max,c_below,c_soil,c_dead,source,doi,scope\n'
	                              '10,80,30,70,x,60,0,,,\n')
	problems = tables.check(tables.read(p), COLS, strict=True)
	assert any('no source' in x for x in problems)
	assert not any('no source' in x for x in tables.check(tables.read(p), COLS))  # a table of the user: a warning
	assert tables.warnings(tables.read(p)) == ['no source on line 2']
	assert any('c_below is not a number' in x for x in problems)
	assert any('outside its range' in x for x in problems)
	p = write(tmp_path / 'd.csv', 'lucode,c_above,c_below,c_soil,c_dead,source,doi,scope\n'
	                              '10,1,1,1,1,a,,b\n10,1,1,1,1,a,,b\n')
	assert any('repeated lucode: 10' in x for x in tables.check(tables.read(p), COLS))
	p = write(tmp_path / 'u.csv', 'lucode,c_above\n10,1\n')
	assert any("missing column 'c_soil'" in x for x in tables.check(tables.read(p), COLS))


def test_a_table_of_invest_without_sources(tmp_path):
	"""A table as InVEST reads it (e.g. of a project of the Workbench): columns in any case, semicolons, the BOM of
	Excel, no source: it runs, with a warning."""
	cols = MODELS['annual_water_yield'].TABLES['biophysical']['columns']
	p = tmp_path / 'bio.csv'
	p.write_bytes('\ufeffLucode;Description;LULC_veg;root_depth;Kc\n1;Forest;1;7000;1.0\n2;Urban;0;500;0.3\n'
	              .encode('utf-8'))
	rows = tables.read(str(p))
	assert rows[0] == {'lucode': '1', 'description': 'Forest', 'lulc_veg': '1', 'root_depth': '7000', 'kc': '1.0'}
	assert tables.check(rows, cols) == []
	assert tables.check(rows, cols, strict=True) == ["missing column 'source' (where the values come from)",
	                                                 "missing column 'scope' (where the values come from)"]
	assert tables.warnings(rows) == ['no column source nor scope: its values have no source (add the columns source, '
	                                 'doi and scope: where each row comes from and where it holds)']
	said = []
	out = tables.for_invest(str(p), cols, str(tmp_path / 'o.csv'), log=said.append)
	assert open(out, encoding='utf-8').read().splitlines() == ['lucode,lulc_veg,root_depth,kc', '1,1,7000,1.0',
	                                                         '2,0,500,0.3']
	assert said and said[0].startswith('warning: bio.csv: no column source nor scope')
	# the empty rows of Excel (;;;) are dropped, as InVEST drops them; a description may hold a separator
	p.write_text('lucode;description;lulc_veg;root_depth;kc\n1;"Forest; dense";1;7000;1.0\n;;;;\n', encoding='utf-8')
	assert [r['description'] for r in tables.read(str(p))] == ['Forest; dense']
	assert tables.check(tables.read(str(p)), cols) == []
	p.write_text('lucode\tlulc_veg\troot_depth\tkc\n1\t1\t7000\t1.0\n', encoding='utf-8')
	assert tables.check(tables.read(str(p)), cols) == []  # tabs
	rows[1]['source'] = ''
	assert tables.warnings([{**r, 'source': 'x', 'scope': 'y'} for r in rows]) == []


CROSSWALKS = ('clc_52ic.csv', 'clc_kc.csv', 'worldcover_kc.csv', 'worldcover_tr55.csv', 'resolve_sj2002.csv')


def test_the_shipped_tables_have_sources():
	"""Every table of values of ecoser (not the templates, nor the crosswalks of classes, documented in the README of
	tablas/) has source and scope on every row."""
	for name in sorted(os.listdir(tables.ROOT)):
		if name.endswith('.csv') and 'plantilla' not in name and name not in CROSSWALKS:
			rows = tables.read(tables.path_of(name))
			assert rows and tables.warnings(rows) == [], name


def test_templates_have_the_model_columns():
	for model, table, name in [('annual_water_yield', 'biophysical', 'awy_biophysical_plantilla.csv'),
	                           ('carbon', 'carbon_pools', 'carbon_pools_plantilla.csv')]:
		header = open(tables.path_of(name), encoding='utf-8').readline().strip().split(',')
		assert set(MODELS[model].TABLES[table]['columns']) <= set(header)
		assert {'source', 'doi', 'scope'} <= set(header)


def test_registry(tmp_path):
	write(tmp_path / 'a.csv', 'x\n1\n')
	reg = {'formato': 1, 'tablas': [{'archivo': 'a.csv', 'sha256': tables.sha256(str(tmp_path / 'a.csv'))},
	                                {'archivo': 'b.csv', 'sha256': '0'}]}
	(tmp_path / 'tablas.json').write_text(json.dumps(reg))
	assert tables.verify(str(tmp_path)) == ['b.csv: missing']
	assert tables.verify() == []  # the published tables of the repository


def test_the_warnings_of_a_recipe(tmp_path):
	from ecoser import cli
	p = write(tmp_path / 'pools.csv', 'LUCODE,C_ABOVE,C_BELOW,C_SOIL,C_DEAD\n1,10,2,30,1\n')
	r = {'model': 'carbon', 'tables': {'carbon_pools': p}}
	assert cli.problems(r) == []
	assert cli.warnings(r) == ['carbon_pools: no column source nor scope: its values have no source (add the columns '
	                           'source, doi and scope: where each row comes from and where it holds)']


def test_a_table_of_ecoser_is_checked_strictly(tmp_path, monkeypatch):
	from ecoser import cli
	root = tmp_path / 'tablas'
	root.mkdir()
	monkeypatch.setattr(tables, 'ROOT', str(root))
	(root / 'pools.csv').write_text('lucode,c_above,c_below,c_soil,c_dead\n1,10,2,30,1\n', encoding='utf-8')
	assert tables.is_ecoser(str(root / 'pools.csv')) and not tables.is_ecoser(str(tmp_path / 'pools.csv'))
	r = {'model': 'carbon', 'tables': {'carbon_pools': 'pools.csv'}}
	assert cli.problems(r) == ["carbon_pools: missing column 'source' (where the values come from)",
	                           "carbon_pools: missing column 'scope' (where the values come from)"]
	with pytest.raises(ValueError, match='source'):
		tables.for_invest(str(root / 'pools.csv'), ['lucode', 'c_above'], str(tmp_path / 'o.csv'))


def test_the_kc_of_the_user_behind_a_built_table(tmp_path):
	from ecoser import cli, cn52ic
	kc = tmp_path / 'kc.csv'
	kc.write_text('LUCODE;' + ';'.join(f'Kc_{m}' for m in range(1, 13)) + '\n311;' + ';'.join(['0.8'] * 12) + '\n',
	              encoding='utf-8')
	r = {'model': 'seasonal_water_yield', 'tables': {'biophysical': {'cn': '52ic', 'kc': str(kc)}}}
	assert cli.warnings(r) == cli.warnings(r, built_only=True) != []
	assert cli.warnings(r)[0].startswith('biophysical: kc: no column source nor scope')
	out = tables.read(cn52ic.biophysical(str(kc), str(tmp_path / 'b.csv'), 'mean', 'exact', codes=[3110]))
	assert out and out[0]['source'].endswith('Kc: ')  # runs (no KeyError), and says the Kc has no source


def test_a_table_of_the_excel_of_spain(tmp_path):
	"""cp1252, semicolons and decimal commas: read, with notes, instead of an error."""
	p = tmp_path / 'carbono.csv'
	p.write_bytes('lucode;c_above;c_below;c_soil;c_dead;nombre\n1;10,5;2;30;0;montaña\n2;5;1,25;20;0;pasto\n'
	              .encode('cp1252'))
	info = {}
	rows = tables.read(str(p), info)
	assert rows[0]['c_above'] == '10.5' and rows[1]['c_below'] == '1.25' and rows[0]['nombre'] == 'montaña'
	assert info == {'encoding': 'cp1252', 'delimiter': ';', 'decimal_comma': True}
	assert tables.check(rows, ['lucode', 'c_above', 'c_below', 'c_soil', 'c_dead']) == []
	notes = tables.read_notes(info)
	assert any('cp1252' in n for n in notes) and any('decimal commas' in n for n in notes)


def test_commas_inside_quotes_do_not_change_the_separator(tmp_path):
	p = tmp_path / 't.csv'
	p.write_text('lucode,"name, long",kc\n1,"a, b",0.5\n2,"c, d",0.7\n', encoding='utf-8')
	info = {}
	rows = tables.read(str(p), info)
	assert info['delimiter'] == ',' and rows[1]['kc'] == '0.7' and rows[0]['name, long'] == 'a, b'


def test_codes_of_the_land_cover_without_a_row():
	rows = [{'lucode': '1'}, {'lucode': '2.0'}, {'lucode': 'x'}]
	assert tables.missing_codes(rows, [1, 2, 3, 7]) == [3, 7]
	assert tables.missing_codes(rows, [1, 2]) == []


def test_the_run_refuses_codes_without_a_row(tmp_path):
	np = pytest.importorskip('numpy')
	gdal = pytest.importorskip('osgeo.gdal')
	from ecoser import run
	from ecoser.models import MODELS
	tif = str(tmp_path / 'lulc.tif')
	ds = gdal.GetDriverByName('GTiff').Create(tif, 2, 2, 1, gdal.GDT_Int16)
	ds.GetRasterBand(1).WriteArray(np.array([[1, 2], [3, 255]], dtype='int16'))
	ds.GetRasterBand(1).SetNoDataValue(255)
	ds = None
	table = tmp_path / 'pools.csv'
	table.write_text('lucode,c_above,c_below,c_soil,c_dead\n1,1,1,1,0\n2,1,1,1,0\n', encoding='utf-8')
	with pytest.raises(ValueError, match='codes 3 without a row lucode'):
		run.check_codes(MODELS['carbon'], {'lulc_bas': tif}, {'carbon_pools': str(table)})
	# the other categorical rasters (the biome of RESOLVE, the hydrologic soil group) are not land covers
	bio = tmp_path / 'bio.csv'
	bio.write_text('lucode,root_depth,Kc,LULC_veg\n1,1000,1,1\n2,1000,1,1\n3,1000,1,1\n', encoding='utf-8')
	biome = str(tmp_path / 'biome.tif')
	ds = gdal.GetDriverByName('GTiff').Create(biome, 2, 2, 1, gdal.GDT_Int16)
	ds.GetRasterBand(1).WriteArray(np.array([[12, 12], [12, 12]], dtype='int16'))
	ds = None
	run.check_codes(MODELS['annual_water_yield'], {'lulc': tif, 'biome': biome}, {'biophysical': str(bio)})
	run.check_codes(MODELS['seasonal_water_yield'], {'lulc': tif, 'soil_group': biome}, {'biophysical': str(bio)})
	table.write_text('lucode,c_above,c_below,c_soil,c_dead\n1,1,1,1,0\n2,1,1,1,0\n3,1,1,1,0\n', encoding='utf-8')
	run.check_codes(MODELS['carbon'], {'lulc_bas': tif}, {'carbon_pools': str(table)})
