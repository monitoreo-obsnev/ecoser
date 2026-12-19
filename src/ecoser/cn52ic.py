"""Curve numbers of Seasonal Water Yield from Table 2.3 of the Spanish Instrucción 5.2-IC (Orden FOM/298/2016): the
initial runoff threshold P0i (mm) by land use of CORINE Land Cover, slope and hydrologic soil group A-D, turned into a
curve number with prep.cn_from_p0.

Two tables of tablas/ make it:

    norma_52ic_tabla23.csv   Table 2.3 transcribed from the BOE (176 rows; codes of CLC2000 for Spain, level 5)
    clc_52ic.csv             the 44 classes of CORINE Land Cover (level 3, as in Earth Engine) -> one land use of
                             Table 2.3 (code_52ic and land_use_52ic), with a note where the choice loses detail

What this choice means, and has to be said with the results:

- The P0 of the 5.2-IC was made for flood peaks with the rational method. The norm multiplies the initial P0i of
  Table 2.3 by a regional factor beta (P0 = P0i * beta; beta = beta_m * F_T, Table 2.5 and Fig. 2.9), most often
  above 1, calibrated on flood peaks of each region and return period. By default ecoser uses P0i (BETA = 1): that
  is not neutral, as a lower P0 means a higher CN, so it overestimates quickflow and underestimates recharge and
  baseflow. Give BETA (the beta_m of the region, without F_T, with its source) to correct it; either way, check the
  results against gauged baseflow.
- Level 3 of CORINE does not tell irrigated from dryland crops, nor cereals from vegetables: clc_52ic.csv picks one
  land use for each class (its note says which, and what the others would give).
- Table 2.3 splits some uses by slope (>= 3 % or < 3 %) and, for tilled land at >= 3 %, by practice: R (tilled along
  the slope) or N (along the contour). ecoser splits each class by slope (lucode = CLC code * 10 + 1 for >= 3 %, + 0
  for < 3 %, from the DEM of the recipe) and takes PRACTICE: R, N or mean (the mean of R and N, when the practice is
  not known).
- The slope comes from the DEM at the pixel of the recipe, lower than on the ground: some land at >= 3 % falls into
  < 3 %, with a higher P0 (less runoff).
- The soil groups A-D are those of the 5.2-IC (Table 2.4, Fig. 2.7). Other groups (e.g. the USDA groups of
  HYSOGs250m, with its dual groups A/D...) are close but not the same: say which ones the soil raster holds.
- CLC 331 (beaches, dunes, sands) takes the coastal beaches (P0 152): give a crosswalk of your own (CROSSWALK, same
  columns as clc_52ic.csv) where it is mostly ramblas.
"""

import csv
import os

import numpy as np

from . import prep, tables

TABLE = 'norma_52ic_tabla23.csv'
CROSSWALK = 'clc_52ic.csv'
PRACTICES = ('mean', 'R', 'N')
SLOPES = {1: '≥3', 0: '<3'}  # slope class of the lucode -> slope of Table 2.3
GROUPS = ('a', 'b', 'c', 'd')
SOURCE_DOI = ''  # the BOE has no DOI


def lucode(clc, slope):
	"""The code of a class of CORINE split by slope: CLC * 10 + SLOPE (1: >= 3 %, 0: < 3 %)."""
	return int(clc) * 10 + int(slope)


def p0(practice='mean', table=TABLE, crosswalk=CROSSWALK):
	"""P0i (mm) of each class of CORINE and slope class: {(clc, slope): (p0_a, p0_b, p0_c, p0_d)}, and the rows of
	Table 2.3 behind each one: {(clc, slope): text}. PRACTICE: R, N or mean, for the tilled land at >= 3 %."""
	if practice not in PRACTICES:
		raise ValueError(f"practice must be one of {', '.join(PRACTICES)}, not {practice!r}")
	rows = tables.read(tables.path_of(table))
	out, used = {}, {}
	for c in tables.read(tables.path_of(crosswalk)):
		match = [r for r in rows if r['code'] == c['code_52ic'] and r['land_use'] == c['land_use_52ic']]
		if not match:
			raise ValueError(f"{crosswalk}: CLC {c['clc']} -> {c['code_52ic']} {c['land_use_52ic']!r} is not in {table}")
		for s, slope in SLOPES.items():
			here = [r for r in match if r['slope'] in ('', slope)]
			if not here:
				raise ValueError(f"{table}: no row of {c['code_52ic']} {c['land_use_52ic']!r} for slope {slope} %")
			practices = {r['practice'] for r in here}
			if practices <= {'', 'R/N'}:
				if len(here) > 1:
					raise ValueError(f"{table}: {len(here)} rows of {c['code_52ic']} {c['land_use_52ic']!r} for slope "
					                 f"{slope} %")
				pick = here
			elif practices == {'R', 'N'}:
				pick = here if practice == 'mean' else [r for r in here if r['practice'] == practice]
			else:
				raise ValueError(f"{table}: unexpected practices {sorted(practices)} of {c['code_52ic']}")
			key = (int(c['clc']), s)
			out[key] = tuple(float(np.mean([float(r[f'p0_{g}']) for r in pick])) for g in GROUPS)
			used[key] = (f"{c['code_52ic']} {c['land_use_52ic']}, slope {slope} %"
			             + (f", practice {'mean of R and N' if len(pick) > 1 else pick[0]['practice']}"
			                if practices == {'R', 'N'} else ''))
	return out, used


def biophysical(kc_path, out_path, practice, formula, codes=None, table=TABLE, crosswalk=CROSSWALK, beta=1.0):
	"""Write to OUT_PATH the biophysical table of Seasonal Water Yield for the classes of CORINE split by slope:
	lucode (lucode()), cn_a..cn_d from P0i of Table 2.3 (prep.cn_from_p0 with FORMULA, exact or temez) and kc_1..kc_12
	from the table KC_PATH (lucode = code of CORINE, kc_1..kc_12, source, doi, scope; its rows checked with
	tables.check). CODES: the lucodes to write (those of the raster), or all. BETA: the regional factor of the 5.2-IC
	(P0 = P0i * BETA; 1 keeps P0i). Every row says where its CN and its Kc come from. Returns OUT_PATH; raises
	ValueError if a class has no Kc."""
	beta = float(beta)
	if not beta > 0:
		raise ValueError(f'beta must be > 0, not {beta}')
	kc_cols = [f'kc_{m}' for m in range(1, 13)]
	kc_rows = tables.read(kc_path)
	problems = tables.check(kc_rows, ['lucode'] + kc_cols)
	if problems:
		raise ValueError(f'{os.path.basename(kc_path)}: ' + '; '.join(problems))
	kc = {int(r['lucode']): r for r in kc_rows}
	p0s, used = p0(practice, table, crosswalk)
	ref = tables.read(tables.path_of(table))[0]
	keys = sorted(p0s) if codes is None else sorted({divmod(int(c), 10) for c in codes})
	unknown = [lucode(*k) for k in keys if k not in p0s]
	if unknown:
		raise ValueError(f'lucodes not of CORINE x slope (code * 10 + 0 or 1): {unknown[:10]}')
	missing = sorted({k[0] for k in keys if k[0] not in kc})
	if missing:
		raise ValueError(f'{os.path.basename(kc_path)}: no Kc for the classes of CORINE {missing}')
	cols = ['lucode'] + [f'cn_{g}' for g in GROUPS] + kc_cols + ['source', 'doi', 'scope']
	with open(out_path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		for k in keys:
			cn = prep.cn_from_p0(np.asarray(p0s[k]) * beta, formula)
			k_row = kc[k[0]]
			w.writerow({'lucode': lucode(*k), **{f'cn_{g}': round(float(v), 2) for g, v in zip(GROUPS, cn)},
			            **{c: k_row[c] for c in kc_cols},
			            'source': f"CN: {ref['source']}, P0i of {used[k]}, "
			                      f"{'P0 = P0i (beta 1)' if beta == 1 else f'P0 = P0i * beta {beta:g}'}, "
			                      f"CN = {_formula_text(formula)}; "
			                      f"Kc: {k_row.get('source', '')}",
			            'doi': '; '.join(d for d in (SOURCE_DOI, k_row.get('doi', '').strip()) if d),
			            'scope': f"CN: {ref['scope']}, crosswalk {crosswalk} to CORINE level 3; Kc: {k_row.get('scope', '')}"})
	return out_path


def _formula_text(formula):
	return {'exact': '5080 / (50.8 + P0)', 'temez': '5000 / (50 + P0) (Témez 1987)'}[formula]


def biophysical_from_cn(kc_path, out_path, codes, factor=1000, origin='the raster cn of the recipe'):
	"""Write to OUT_PATH the biophysical table of Seasonal Water Yield for a raster of curve numbers: lucode = class *
	FACTOR + CN (prep.composite_codes), cn_a..cn_d = that CN (the raster already holds the soil) and kc_1..kc_12 of
	the class from KC_PATH (as in biophysical). CODES: the lucodes of the raster. ORIGIN: where the CN come from, for
	the column source. Returns OUT_PATH."""
	kc_cols = [f'kc_{m}' for m in range(1, 13)]
	kc_rows = tables.read(kc_path)
	problems = tables.check(kc_rows, ['lucode'] + kc_cols)
	if problems:
		raise ValueError(f'{os.path.basename(kc_path)}: ' + '; '.join(problems))
	kc = {int(r['lucode']): r for r in kc_rows}
	pairs = sorted({divmod(int(c), factor) for c in codes})
	missing = sorted({c for c, _ in pairs if c not in kc})
	if missing:
		raise ValueError(f'{os.path.basename(kc_path)}: no Kc for the classes {missing}')
	bad = sorted({cn for _, cn in pairs if not 0 < cn <= 100})
	if bad:
		raise ValueError(f'curve numbers outside (0, 100]: {bad[:10]}')
	cols = ['lucode'] + [f'cn_{g}' for g in GROUPS] + kc_cols + ['source', 'doi', 'scope']
	with open(out_path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		for c, cn in pairs:
			r = kc[c]
			w.writerow({'lucode': c * factor + cn, **{f'cn_{g}': cn for g in GROUPS}, **{k: r[k] for k in kc_cols},
			            'source': f"CN: {origin} (rounded to whole numbers); Kc: {r.get('source', '')}",
			            'doi': r.get('doi', ''), 'scope': f"Kc: {r.get('scope', '')}"})
	return out_path
