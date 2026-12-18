import json
import os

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
	problems = tables.check(tables.read(p), COLS)
	assert any('no source' in x for x in problems)
	assert any('c_below is not a number' in x for x in problems)
	assert any('outside its range' in x for x in problems)
	p = write(tmp_path / 'd.csv', 'lucode,c_above,c_below,c_soil,c_dead,source,doi,scope\n'
	                              '10,1,1,1,1,a,,b\n10,1,1,1,1,a,,b\n')
	assert any('repeated lucode: 10' in x for x in tables.check(tables.read(p), COLS))
	p = write(tmp_path / 'u.csv', 'lucode,c_above\n10,1\n')
	assert any("missing column 'c_soil'" in x for x in tables.check(tables.read(p), COLS))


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
