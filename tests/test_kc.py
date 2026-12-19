import numpy as np
import pytest

from ecoser import kc, tables


def test_daily_curve_stages_and_wrap():
	d = kc.daily_curve(0.3, 1.2, 0.35, [30, 40, 50, 30], '04-15')
	start = kc.doy('04-15') - 1
	assert len(d) == 365
	assert d[start] == pytest.approx(0.3) and d[start + 29] == pytest.approx(0.3)
	assert d[start + 70] == pytest.approx(1.2) and d[start + 119] == pytest.approx(1.2)  # mid-season
	assert d[start + 149] == pytest.approx(0.35)  # end of the late season
	assert d[0] == pytest.approx(0.3)  # January: off season, Kc ini by default
	off = kc.off_season_daily(0.2, 0.5)
	d2 = kc.daily_curve(0.3, 1.2, 0.35, [30, 40, 50, 30], '04-15', off)
	assert d2[0] == pytest.approx(0.5) and d2[kc.doy('09-30') - 1] == pytest.approx(0.2)
	w = kc.daily_curve(0.7, 1.15, 0.25, [30, 140, 40, 30], '11-15')  # winter wheat across the new year
	assert w[kc.doy('11-15') - 1] == pytest.approx(0.7) and len(w) == 365
	with pytest.raises(ValueError):
		kc.daily_curve(1, 1, 1, [200, 100, 50, 50], '01-01')


def test_crops_and_olive_months():
	c = kc.crops()
	assert c['olives_spain']['monthly'] == [0.50, 0.50, 0.65, 0.60, 0.55, 0.50, 0.45, 0.45, 0.55, 0.60, 0.65, 0.50]
	wheat = c['winter_wheat']['monthly']
	assert max(wheat) <= 1.15 and wheat[3] > wheat[7]  # April (mid-season) above August (off season)
	assert wheat[7] == pytest.approx(0.2) and wheat[8] == pytest.approx(0.2)  # stubble in a dry August, September
	w = c['winter_wheat']
	assert (w['kc_ini'], w['kc_mid'], w['kc_end']) == ('0.7', '1.15', '0.25')  # FAO-56 Table 12
	assert [w[k] for k in ('l_ini', 'l_dev', 'l_mid', 'l_late')] == ['30', '140', '40', '30']  # Table 11, Medit.
	dry = kc.crops(u2=2, rhmin=30)['winter_wheat']['monthly']
	assert max(dry) > max(wheat)  # a dry climate raises Kc mid (Eq. 62)
	assert kc.crops(u2=2, rhmin=30)['olives_spain']['monthly'] == c['olives_spain']['monthly']
	assert all(len(v['monthly']) == 12 for v in c.values())


def test_class_table_has_crop_classes_with_sources(tmp_path):
	rows = {int(r['lucode']): r for r in tables.read(kc.class_table(str(tmp_path / 'k.csv')))}
	assert 311 not in rows and 223 in rows and 523 in rows
	assert float(rows[523]['kc_7']) == 1.05
	assert 'Pastor' in rows[223]['source'] and 'FAO' in rows[211]['source']
	full = {int(r['lucode']) for r in tables.read(kc.class_table(str(tmp_path / 'f.csv'), cover_rows=True))}
	assert len(full) == 44
	cols = ['lucode'] + [f'kc_{m}' for m in range(1, 13)]
	assert tables.check(list(rows.values()), cols, strict=True) == []  # every row with its source


def test_kc_cover_fao56_example_41():
	# FAO-56 Example 41: fc 0.3, h 2 m, u2 1.5 m/s, RHmin 55 %: Kcb full 1.15, Kcb mid 0.75
	assert float(kc.kcb_full(2, 1.5, 55)) == pytest.approx(1.15, abs=0.005)
	assert float(kc.kc_cover(0.3, 2, ke=0, u2=1.5, rhmin=55)) == pytest.approx(0.75, abs=0.005)
	assert float(kc.kc_cover(0, 1)) == pytest.approx(kc.KC_MIN + kc.KE)  # bare soil
	assert float(kc.kc_cover(1, 10)) == pytest.approx(1.2 + kc.KE)  # full cover, tall


def test_stomatal_factor():
	assert float(kc.stomatal_factor(100, 2, 20)) == pytest.approx(1)
	assert float(kc.stomatal_factor(420, 2, 25)) < 0.8


def test_mixtures_are_equal_means(tmp_path):
	c = kc.crops()
	rows = {int(r['lucode']): r for r in tables.read(kc.class_table(str(tmp_path / 'k.csv')))}
	expected = (np.array(c['winter_wheat']['monthly']) + np.array(c['olives_spain']['monthly'])) / 2
	assert [float(rows[241][f'kc_{m}']) for m in range(1, 13)] == pytest.approx(expected, abs=1e-3)


def test_ndvi_level_and_fill_and_groups():
	assert kc.ndvi_level(0.2) == 0.2 and kc.ndvi_level('p50', [-0.1, 0.2, 0.4, 0.6]) == pytest.approx(0.4)
	with pytest.raises(ValueError):
		kc.ndvi_level(3)
	v = np.array([[0.5] * 12, [np.nan] * 12, [0.7] * 12])
	f = kc.fill_missing(v, np.array([1, 1, 1]))
	assert f[1].tolist() == pytest.approx([0.6] * 12)
	rng = np.random.default_rng(1)
	many = rng.uniform(0.2, 1.2, (500, 12))
	idx, groups, rmse = kc.group_vectors(np.full(500, 7), many, k=10)
	assert len(groups) == 10 and idx.max() < 10 and rmse < 0.25


def test_fc_from_ndvi_and_bins():
	assert kc.fc_from_ndvi(np.array([0.1, 0.5, 0.9]), 0.1, 0.9).tolist() == pytest.approx([0, 0.25, 1])
	assert kc.to_bin([0.2, 0.83]).tolist() == [4, 17]


def test_expand_cover(tmp_path):
	import csv
	p = tmp_path / 'b.csv'
	cols = ['lucode', 'cn_a', 'cn_b', 'cn_c', 'cn_d'] + [f'kc_{m}' for m in range(1, 13)] + ['source', 'doi', 'scope']
	with open(p, 'w', newline='') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		w.writerow({'lucode': 3231, 'cn_a': 60, 'cn_b': 70, 'cn_c': 80, 'cn_d': 85, **{f'kc_{m}': 0 for m in range(1, 13)},
		            'source': 'CN: x; Kc: cover method', 'doi': '', 'scope': 'CN: y; Kc: z'})
		w.writerow({'lucode': 2231, 'cn_a': 50, 'cn_b': 60, 'cn_c': 70, 'cn_d': 75, **{f'kc_{m}': 0.5 for m in range(1, 13)},
		            'source': 'CN: x; Kc: FAO', 'doi': '', 'scope': 'CN: y; Kc: z'})
	groups = {(3231, 0): [0.6] * 6 + [0.3] * 6}
	rows = tables.read(kc.expand_cover(str(p), str(tmp_path / 'o.csv'), {(3231, 0), (2231, kc.CROP_BIN)}, groups,
	                                   kc.cover_source(0.15, 0.05, 1.0, 0.1, 0.8)))
	r = {x['lucode']: x for x in rows}
	assert float(r['323100']['kc_6']) == 0.6 and float(r['323100']['kc_7']) == 0.3 and r['323100']['cn_b'] == '70'
	assert 'Eq. 98' in r['323100']['source'] and 'Carlson' in r['323100']['source']
	assert r['223199']['kc_1'] == '0.5' and r['223199']['source'] == 'CN: x; Kc: FAO'


def test_fr_reduces_kcb_full_not_bare_soil():
	from ecoser import kc
	import numpy as np
	bare = kc.kc_cover(np.array([0.0]), np.array([3.0]), fr=0.64)
	assert abs(bare[0] - (kc.KC_MIN + kc.KE)) < 1e-9  # FAO-56 Eq. 98 and 102: Fr scales Kcb full only
	full = kc.kc_cover(np.array([1.0]), np.array([3.0]), fr=0.64)
	assert abs(full[0] - (0.64 * kc.kcb_full(3.0) + kc.KE)) < 1e-9
