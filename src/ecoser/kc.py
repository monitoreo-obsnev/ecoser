"""Monthly crop coefficients (Kc) of Seasonal Water Yield from FAO-56 (Allen et al. 1998), without water stress, as
SWY asks (it limits the actual evapotranspiration with the water available itself).

Two methods, chosen for each class of CORINE Land Cover in tablas/clc_kc.csv:

crops   the segmented Kc curve of FAO-56 (Fig. 25): Kc ini during the initial stage, a line to Kc mid during the
        development stage, Kc mid, and a line to Kc end during the late season, with the lengths of the stages and
        the planting dates of Table 11 for Mediterranean climates (tablas/fao56_kc.csv), and the mean of each month.
        Outside the growing period, the Kc of bare dry soil or dead cover, 0.20, in the dry months (May to
        September), and 0.50, the lowest Kc of actively growing ground cover (weeds, wet soil), in the others (FAO-56
        Table 12, footnote 18; the split by months is ecoser's, for the climate of Andalucía). Olive groves take
        the monthly Kc measured in Spain (Pastor & Orgaz 1994, in FAO-56 Table 12,
        footnote 24); open water, a constant 1.05.
cover   natural vegetation and other classes of mixed cover: Kc of each pixel from its fraction of ground cover fc and
        its height h (FAO-56, chapter 9, Eq. 98-101):

            Kcb full = min(1.0 + 0.1 h, 1.20) + [0.04 (u2 - 2) - 0.004 (RHmin - 45)] (h / 3)^0.3        (100, 101)
            Kcb      = Kc min + (Fr Kcb full - Kc min) min(1, 2 fc, fc_eff^(1 / (1 + h)))                (98, 102)
            Kc       = Kcb + Ke

        with Kc min = 0.15 (bare soil, FAO-56: 0.15-0.20), fc_eff = fc (the sun overhead, as FAO-56 Table 12, footnote
        21), Fr = 1 (no reduction for stomatal control, Eq. 102: give it where the leaf resistance is known) and Ke =
        0.05 for the evaporation of the soil (FAO-56: Kc mid = Kcb mid + 0.05 to 0.10, depending on how often the soil
        is wet). fc comes from the NDVI of each month (fc_from_ndvi), so the Kc changes from month to month (green
        grasslands in spring, dry in summer; deciduous trees without leaves in winter); h is that of the year.
        FAO-56 asks for Fr < 1 for vegetation with strong stomatal control (Eq. 102: conifers, sclerophyllous shrubs,
        olive trees with a leaf resistance near 420 s/m): give rl and tmean to apply it. Without it (Fr = 1) the Kc of
        Mediterranean woody vegetation is too high, the potential ET too, and recharge and baseflow too low.

The Kc of Table 12 are for a subhumid climate (RHmin about 45 %, u2 about 2 m/s). In the dry summers of Andalucía
(RHmin often 20-35 %) Kc mid and Kc end are higher (Eq. 62): give u2 and rhmin (with their source) to adjust the
crop curves (not the monthly Kc measured in Spain) and Kcb full. Without them, Kc is biased low in dry summers.
"""

import csv
import datetime

import numpy as np

from . import tables

CROPS = 'fao56_kc.csv'
CLASSES = 'clc_kc.csv'
WORLDCOVER = 'worldcover_kc.csv'  # the method of each class of ESA WorldCover (lulc: worldcover)
KC_MIN = 0.15  # FAO-56 Eq. 97-98: Kc min of bare soil, 0.15-0.20
KE = 0.05  # FAO-56 chapter 9: Kc mid = Kcb mid + 0.05 ... 0.10
STEP = 0.05  # Kc of the cover method in classes of 0.05 (lucode = base * 100 + Kc / STEP)
CROP_BIN = 99  # the last two digits of the lucode of a class whose Kc comes from the table
MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
DRY_MONTHS = (5, 6, 7, 8, 9)  # off season: Kc of bare dry soil in these months, of wet soil and weeds in the others
MAX_GROUPS = 98  # sets of 12 monthly Kc per class (codes base * 100 + 0..97)
FAO56 = ('Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). Crop evapotranspiration: guidelines for '
         'computing crop water requirements. FAO Irrigation and Drainage Paper 56. FAO, Rome')


def doy(mmdd):
	"""The day of the year (1-365) of 'MM-DD' in a common year."""
	m, d = (int(x) for x in mmdd.split('-'))
	return datetime.date(2001, m, d).timetuple().tm_yday


def off_season_daily(dry, wet):
	"""The Kc outside the growing period for each day of a common year: DRY in DRY_MONTHS, WET in the others."""
	month = np.repeat(np.arange(1, 13), MONTH_DAYS)
	return np.where(np.isin(month, DRY_MONTHS), float(dry), float(wet))


def daily_curve(kc_ini, kc_mid, kc_end, stages, planting, off_season=None):
	"""The Kc of each day of a common year (365 values, 1 January first) for the segmented curve of FAO-56 (Fig. 25):
	STAGES the lengths (days) of the initial, development, mid-season and late season stages, PLANTING the first day
	('MM-DD'), OFF_SEASON the Kc outside the growing period: a number, 365 daily values (off_season_daily) or Kc ini
	(None)."""
	l_ini, l_dev, l_mid, l_late = (int(x) for x in stages)
	total = l_ini + l_dev + l_mid + l_late
	if total > 365:
		raise ValueError('the growing period is longer than a year')
	curve = np.concatenate([np.full(l_ini, kc_ini, dtype='float64'),
	                        kc_ini + (kc_mid - kc_ini) * (np.arange(1, l_dev + 1) / l_dev),
	                        np.full(l_mid, kc_mid, dtype='float64'),
	                        kc_mid + (kc_end - kc_mid) * (np.arange(1, l_late + 1) / l_late)])
	start = doy(planting) - 1
	days = (start + np.arange(total)) % 365  # day of the year of each day of the growing period
	if off_season is None:
		out = np.full(365, float(kc_ini))
	else:
		out = np.broadcast_to(np.asarray(off_season, dtype='float64'), (365,)).copy()
	out[days] = curve
	return out


def monthly_means(daily):
	"""The mean of each month of 365 daily values."""
	ends = np.cumsum(MONTH_DAYS)
	return [float(np.mean(daily[e - n:e])) for e, n in zip(ends, MONTH_DAYS)]


def adjust_climate(kc, u2, rhmin, h):
	"""Kc mid or Kc end (>= 0.45) of Table 12 for a climate other than the subhumid standard (FAO-56 Eq. 62 and 65):
	U2 the mean wind speed at 2 m (m/s, 1-6), RHMIN the mean minimum relative humidity (%, 20-80), H the height (m)."""
	return kc + (0.04 * (np.clip(u2, 1, 6) - 2) - 0.004 * (np.clip(rhmin, 20, 80) - 45)) * (h / 3) ** 0.3


def crops(path=None, u2=None, rhmin=None):
	"""The crops of tablas/fao56_kc.csv: {key: row}, with 'monthly', the 12 monthly Kc. With U2 and RHMIN, Kc mid and
	Kc end (when >= 0.45) of the curves adjusted to that climate (Eq. 62, 65); the monthly Kc measured are kept."""
	out = {}
	for r in tables.read(path or tables.path_of(CROPS)):
		if r['kc_months']:
			months = [float(x) for x in r['kc_months'].split(';')]
		else:
			mid, end, h = float(r['kc_mid']), float(r['kc_end']), float(r['h'])
			if u2 is not None and rhmin is not None:
				mid = float(adjust_climate(mid, u2, rhmin, h))
				end = float(adjust_climate(end, u2, rhmin, h)) if end >= 0.45 else end
			off = (off_season_daily(r['kc_off_dry'], r['kc_off_wet']) if r.get('kc_off_dry') else None)
			daily = daily_curve(float(r['kc_ini']), mid, end, [r[k] for k in ('l_ini', 'l_dev', 'l_mid', 'l_late')],
			                    r['planting'], off)
			months = monthly_means(daily)
		if len(months) != 12:
			raise ValueError(f"{r['key']}: 12 monthly Kc, not {len(months)}")
		out[r['key']] = dict(r, monthly=months)
	return out


def classes(path=None):
	"""tablas/clc_kc.csv: {clc: row} with method crops or cover."""
	out = {}
	for r in tables.read(path or tables.path_of(CLASSES)):
		if r['method'] not in ('crops', 'cover'):
			raise ValueError(f"{CLASSES}: method of {r['clc']} must be crops or cover, not {r['method']!r}")
		out[int(r['clc'])] = r
	return out


def class_table(out_path, crops_path=None, classes_path=None, cover_rows=False, u2=None, rhmin=None):
	"""Write to OUT_PATH the table of Kc by class of CORINE (lucode = CLC code, kc_1..kc_12, source, doi, scope) for
	the classes of method crops (the mean of their crops, month by month). The classes of method cover are left out:
	their Kc is that of each pixel (kc_cover), or, with COVER_ROWS, a row of Kc 0 that expand_cover replaces. Returns
	OUT_PATH. U2 and RHMIN: the climate of the mid-season, to adjust the curves (crops())."""
	cr, cl = crops(crops_path, u2, rhmin), classes(classes_path)
	cols = ['lucode'] + [f'kc_{m}' for m in range(1, 13)] + ['source', 'doi', 'scope']
	with open(out_path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		for clc, row in sorted(cl.items()):
			if row['method'] != 'crops':
				if cover_rows:
					w.writerow({'lucode': clc, **{f'kc_{m}': 0 for m in range(1, 13)}, 'source': 'cover method',
					            'doi': '', 'scope': 'replaced by the Kc of each pixel'})
				continue
			keys = row['crops'].split(';')
			missing = [k for k in keys if k not in cr]
			if missing:
				raise ValueError(f'{CLASSES}: CLC {clc} names unknown crops {missing}')
			months = np.mean([cr[k]['monthly'] for k in keys], axis=0)
			what = ', '.join(f"{cr[k]['crop']} ({cr[k]['stages_region'] or 'monthly values'})" for k in keys)
			olive = any('Pastor' in cr[k]['note'] for k in keys)
			w.writerow({'lucode': clc, **{f'kc_{m}': round(float(v), 3) for m, v in zip(range(1, 13), months)},
			            'source': f'{FAO56}, Tables 11 and 12: {what}' + (
			                '; olive groves: Pastor & Orgaz (1994) in FAO-56 Table 12, footnote 24' if olive else '')
			                      + (f"; {row['note']}" if row['note'] else ''),
			            'doi': '',
			            'scope': ('no water stress; ' + (f'Kc mid and end adjusted to u2 {u2:g} m/s, RHmin {rhmin:g} %'
			                                                     if u2 is not None else 'subhumid climate (RHmin about '
			                                                     '45 %, u2 about 2 m/s)'))
			                     + '; stages and planting dates for Mediterranean climates; off season 0.20 (May-Sep) '
			                       'and 0.50 (Oct-Apr), FAO-56 Table 12, footnote 18'})
	return out_path


def kcb_full(h, u2=2.0, rhmin=45.0):
	"""Kcb of full cover vegetation of height H (m) in a climate of U2 (m/s) and RHMIN (%) (FAO-56 Eq. 100-101)."""
	h = np.asarray(h, dtype='float64')
	return np.minimum(1.0 + 0.1 * h, 1.2) + (0.04 * (u2 - 2) - 0.004 * (rhmin - 45)) * (np.clip(h, 0, None) / 3) ** 0.3


def kc_cover(fc, h, kc_min=KC_MIN, ke=KE, u2=2.0, rhmin=45.0, fr=1.0):
	"""Kc from the fraction of ground cover FC (0-1) and the height H (m) (FAO-56 Eq. 98 with fc_eff = fc, Eq.
	100-101), with Kcb full times FR (Eq. 102, stomatal control: Kc min of bare soil is not reduced), plus KE
	(evaporation of the soil). NaN where fc or h are NaN."""
	fc = np.clip(np.asarray(fc, dtype='float64'), 0, 1)
	h = np.clip(np.asarray(h, dtype='float64'), 0, None)
	full = kcb_full(h, u2, rhmin)
	with np.errstate(invalid='ignore', divide='ignore'):
		dens = np.minimum(np.minimum(1.0, 2 * fc), np.where(fc > 0, fc ** (1 / (1 + h)), 0.0))
	kcb = kc_min + np.maximum(fr * full - kc_min, 0) * dens
	return kcb + ke


def stomatal_factor(rl, u2, tmean, z=0.0):
	"""Fr of FAO-56 Eq. 102 for a mean leaf resistance RL (s/m; 100 for the grass reference): the reduction of Kcb of
	vegetation with more stomatal control. U2 (m/s), TMEAN (degC) and the elevation Z (m) give the slope of the
	saturation vapour pressure curve (Eq. 13) and the psychrometric constant (Eq. 7-8)."""
	delta = 4098 * (0.6108 * np.exp(17.27 * tmean / (tmean + 237.3))) / (tmean + 237.3) ** 2
	p = 101.3 * ((293 - 0.0065 * z) / 293) ** 5.26
	gamma = 0.665e-3 * p
	return (delta + gamma * (1 + 0.34 * u2)) / (delta + gamma * (1 + 0.34 * u2 * rl / 100))


def fc_from_ndvi(ndvi, ndvi_soil, ndvi_veg):
	"""Fraction of vegetation cover from NDVI, scaled between bare soil (NDVI_SOIL) and full cover (NDVI_VEG) and
	squared (Carlson & Ripley 1997, https://doi.org/10.1016/S0034-4257(97)00104-1)."""
	if not ndvi_veg > ndvi_soil:
		raise ValueError('ndvi_veg must be larger than ndvi_soil')
	n = (np.asarray(ndvi, dtype='float64') - ndvi_soil) / (ndvi_veg - ndvi_soil)
	return np.clip(n, 0, 1) ** 2


def to_bin(kc):
	"""The class (0-98) of a Kc of the cover method, in steps of STEP."""
	b = np.round(np.asarray(kc, dtype='float64') / STEP)
	if (b >= CROP_BIN).any():
		raise ValueError('Kc too large for its code')
	return b.astype(np.int64)


def ndvi_level(level, ndvi=None):
	"""An NDVI of bare soil or of full cover: a number, or 'pNN', the NN-th percentile of the positive NDVI (all
	months, the pixels of the cover method) when NDVI is given. Raises ValueError."""
	if isinstance(level, str) and level.lower().startswith('p'):
		q = float(level[1:])
		if not 0 <= q <= 100:
			raise ValueError(f'percentile {level}?')
		if ndvi is None:
			return q
		v = np.asarray(ndvi, dtype='float64')
		v = v[~np.isnan(v) & (v > 0)]  # NDVI <= 0 is water or snow, not bare soil
		if not v.size:
			raise ValueError('no NDVI to take a percentile from')
		return float(np.percentile(v, q))
	x = float(level)
	if not -1 <= x <= 1:
		raise ValueError(f'NDVI {x} outside [-1, 1]')
	return x


def fill_missing(vectors, classes):
	"""VECTORS (n, 12) of Kc with NaN where a month had no data: each NaN takes the median of that month among the
	pixels of its class (CLASSES, n), or KC_MIN + KE if the class has none."""
	v = np.array(vectors, dtype='float64')
	for c in np.unique(classes):
		rows = classes == c
		med = np.nanmedian(np.where(np.isnan(v[rows]).all(axis=0), KC_MIN + KE, v[rows]), axis=0) \
			if rows.any() else np.full(12, KC_MIN + KE)
		block = v[rows]
		nan = np.isnan(block)
		block[nan] = np.broadcast_to(med, block.shape)[nan]
		v[rows] = block
	return np.nan_to_num(v, nan=KC_MIN + KE)


def group_vectors(base, vectors, k=MAX_GROUPS, step=STEP, seed=0):
	"""Group the twelve monthly Kc of each pixel (VECTORS, n x 12) within each code BASE (n), so that a class has at
	most K sets of 12 Kc in the biophysical table: the vectors rounded to STEP; where a class has more than K distinct
	ones, k-means (K centres, Lloyd's algorithm from K random vectors). Returns (index n, {(base, i): 12 Kc},
	RMSE of the Kc given against the Kc of the pixels)."""
	rng = np.random.default_rng(seed)
	index = np.zeros(len(base), dtype=np.int64)
	groups, sq = {}, 0.0
	v = np.asarray(vectors, dtype='float64')
	for b in np.unique(base):
		rows = np.flatnonzero(base == b)
		r = np.round(v[rows] / step) * step
		uniq, inv = np.unique(r, axis=0, return_inverse=True)
		inv = inv.ravel()
		if len(uniq) > k:
			centres = uniq[rng.choice(len(uniq), k, replace=False)]
			for _ in range(20):
				d = ((uniq[:, None, :] - centres[None]) ** 2).sum(-1)
				lab = d.argmin(1)
				w = np.bincount(inv, minlength=len(uniq)).astype(float)
				for j in range(k):
					sel = lab == j
					if sel.any():
						centres[j] = np.average(uniq[sel], axis=0, weights=w[sel])
			uniq, inv = np.round(centres, 3), lab[inv]
		index[rows] = inv
		for i, vec in enumerate(uniq):
			groups[(int(b), i)] = [float(x) for x in vec]
		sq += float(((np.asarray([groups[(int(b), i)] for i in inv]) - v[rows]) ** 2).sum())
	rmse = (sq / max(v.size, 1)) ** 0.5
	return index, groups, rmse


def cover_source(kc_min, ke, fr, soil, veg, bio=None, climate=None):
	bio, climate = bio or {}, climate or {}
	parts = [f'{FAO56}, chapter 9, Eq. 98-101: monthly Kc of the pixels of this class from their ground cover and '
	         f'height (Kc min {kc_min:g}, fc_eff = fc, Ke {ke:g}, Fr {fr:.2f}'
	         + (f" from rl {bio['rl']} s/m, Eq. 102" if 'rl' in bio else ' (no stomatal control)')
	         + (f", u2 {climate['u2']:g} m/s, RHmin {climate['rhmin']:g} %" if climate else ', subhumid climate')
	         + ')',
	         f"fc from NDVI scaled between {soil:.2f} ({bio.get('ndvi_soil', '')}) and {veg:.2f} "
	         f"({bio.get('ndvi_veg', '')}) and squared (Carlson & Ripley 1997, "
	         'https://doi.org/10.1016/S0034-4257(97)00104-1)']
	return '; '.join(parts)


def expand_cover(table_path, out_path, pairs, groups, source):
	"""Write to OUT_PATH the biophysical table at TABLE_PATH (lucode = base) for the codes base * 100 + i of PAIRS
	((base, i) present in the raster): i = CROP_BIN keeps the Kc of the row of base; any other i takes the twelve Kc of
	GROUPS[(base, i)], with SOURCE. Returns OUT_PATH."""
	rows = tables.read(table_path)
	by = {int(r['lucode']): r for r in rows}
	cols = list(rows[0].keys())
	with open(out_path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, cols)
		w.writeheader()
		for base, i in sorted(pairs):
			if base not in by:
				raise ValueError(f'no row for the lucode {base}')
			r = dict(by[base], lucode=base * 100 + i)
			if i != CROP_BIN:
				r.update({f'kc_{m}': round(v, 3) for m, v in zip(range(1, 13), groups[(base, i)])})
				head = r.get('source', '').split('; Kc: ')[0]
				r['source'] = f'{head}; Kc: {source}'
				r['scope'] = r.get('scope', '').split('; Kc: ')[0] + '; Kc: monthly NDVI and height of the pixels, no water stress'
			w.writerow(r)
	return out_path
