import csv

import numpy as np
import pytest

from ecoser import cn52ic, prep, tables

TABLE_23_SHA256 = 'c981850ee0e965a911b890fcbb8b0baed5f2ac2ea0a14232de1f2e3dc0e8741d'  # rows of Table 2.3 as checked against the BOE on 2026-12-19


def kc_table(path, classes):
	cols = ['lucode'] + [f'kc_{m}' for m in range(1, 13)] + ['source', 'doi', 'scope']
	with open(path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		for c in classes:
			w.writerow({'lucode': c, **{f'kc_{m}': 0.5 for m in range(1, 13)}, 'source': 'test values', 'doi': '',
			            'scope': 'tests only'})
	return str(path)


def test_table_23_is_complete_and_ordered():
	rows = tables.read(tables.path_of(cn52ic.TABLE))
	assert len(rows) == 176
	for r in rows:
		p = [float(r[f'p0_{g}']) for g in cn52ic.GROUPS]
		assert p == sorted(p, reverse=True), r  # A >= B >= C >= D: more runoff on heavier soils
		assert r['source'] and r['scope']


def test_crosswalk_covers_the_44_classes_of_corine():
	x = tables.read(tables.path_of(cn52ic.CROSSWALK))
	assert len(x) == 44 and len({r['clc'] for r in x}) == 44
	p0, used = cn52ic.p0('mean')
	assert len(p0) == 88  # 44 classes x 2 slope classes


def test_p0_values_from_the_boe():
	p0, used = cn52ic.p0('mean')
	assert p0[(311, 1)] == p0[(311, 0)] == (90, 47, 31, 23)  # broad-leaved forest, no slope classes
	assert p0[(211, 1)] == (30.5, 18, 11, 9)  # dryland cereals >= 3 %: mean of R (29 17 10 8) and N (32 19 12 10)
	assert p0[(211, 0)] == (34, 21, 14, 12)  # < 3 %: R/N
	assert 'mean of R and N' in used[(211, 1)]
	assert cn52ic.p0('R')[0][(211, 1)] == (29, 17, 10, 8)
	assert cn52ic.p0('N')[0][(211, 1)] == (32, 19, 12, 10)
	assert p0[(223, 1)] == (62, 28, 15, 10) and p0[(223, 0)] == (75, 34, 19, 14)  # olive groves
	with pytest.raises(ValueError, match='practice'):
		cn52ic.p0('other')


def test_biophysical_rows_have_sources(tmp_path):
	kc = kc_table(tmp_path / 'kc.csv', [211, 311, 512])
	out = cn52ic.biophysical(kc, str(tmp_path / 'b.csv'), 'mean', 'exact', codes=[2111, 2110, 3110, 5121])
	rows = tables.read(out)
	assert [r['lucode'] for r in rows] == ['2110', '2111', '3110', '5121']
	r = {r['lucode']: r for r in rows}
	assert float(r['3110']['cn_a']) == pytest.approx(round(5080 / (50.8 + 90), 2))
	assert float(r['5121']['cn_d']) == 100  # water: P0 = 0
	assert all('Tabla 2.3' in x['source'] and 'test values' in x['source'] for x in rows)
	cols = ['lucode'] + [f'cn_{g}' for g in cn52ic.GROUPS] + [f'kc_{m}' for m in range(1, 13)]
	assert tables.check(rows, cols, strict=True) == []


def test_biophysical_needs_kc_of_every_class(tmp_path):
	kc = kc_table(tmp_path / 'kc.csv', [311])
	with pytest.raises(ValueError, match=r'no Kc .*\[211\]'):
		cn52ic.biophysical(kc, str(tmp_path / 'b.csv'), 'mean', 'exact', codes=[2111, 3110])
	with pytest.raises(ValueError, match='CORINE x slope'):
		cn52ic.biophysical(kc, str(tmp_path / 'b.csv'), 'mean', 'exact', codes=[9990])


def test_biophysical_from_cn(tmp_path):
	kc = kc_table(tmp_path / 'kc.csv', [10, 20])
	codes = prep.composite_codes(np.array([10, 20, 10]), np.array([75, 60, 80]))
	rows = tables.read(cn52ic.biophysical_from_cn(kc, str(tmp_path / 'b.csv'), codes.tolist()))
	assert [(r['lucode'], r['cn_a'], r['cn_d']) for r in rows] == [('10075', '75', '75'), ('10080', '80', '80'),
	                                                               ('20060', '60', '60')]
	with pytest.raises(ValueError, match='outside'):
		cn52ic.biophysical_from_cn(kc, str(tmp_path / 'b.csv'), [10000])


def test_beta_raises_p0_and_lowers_cn(tmp_path):
	kc = kc_table(tmp_path / 'kc.csv', [311])
	r1 = tables.read(cn52ic.biophysical(kc, str(tmp_path / 'a.csv'), 'mean', 'exact', codes=[3110]))[0]
	r2 = tables.read(cn52ic.biophysical(kc, str(tmp_path / 'b.csv'), 'mean', 'exact', codes=[3110], beta=2))[0]
	assert float(r2['cn_a']) == pytest.approx(round(5080 / (50.8 + 180), 2)) and float(r2['cn_a']) < float(r1['cn_a'])
	assert 'beta 2' in r2['source'] and 'beta 1' in r1['source']


def test_crosswalk_label_not_in_table(tmp_path):
	bad = tmp_path / 'x.csv'
	bad.write_text('clc,clc_name,code_52ic,land_use_52ic,note\n311,forest,31100,Bosque inventado,\n', encoding='utf-8')
	with pytest.raises(ValueError, match='is not in'):
		cn52ic.p0('mean', crosswalk=str(bad))


def test_table_23_unchanged():
	# a change of the transcription must be deliberate: update this hash with a new check against the BOE
	import hashlib
	cols = ('code', 'land_use', 'practice', 'slope', 'p0_a', 'p0_b', 'p0_c', 'p0_d')
	rows = tables.read(tables.path_of(cn52ic.TABLE))
	h = hashlib.sha256('\n'.join('|'.join(r[c] for c in cols) for r in rows).encode()).hexdigest()
	assert h == TABLE_23_SHA256
