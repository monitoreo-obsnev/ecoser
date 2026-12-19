"""Seasonal Water Yield (natcap.invest.seasonal_water_yield): monthly quickflow with the curve number method of the
SCS (USDA NRCS), local recharge as the rest of the monthly water balance (precipitation - quickflow - actual ET, with
AET limited by Kc * ET0 and by the water available), and baseflow as the recharge that reaches the streams along the
flow paths of the DEM. Like Annual Water Yield, a model of catchments: read its results aggregated over whole
watersheds (the AOI), and check them against gauged flows (baseflow index, monthly quickflow) before using them.

Inputs per month (precipitation, ET0): ecoser downloads with monitoreo the mean of each calendar month over the period
of the recipe (twelve variables, one per month: season MM-01 to the last day of the month, temporal annual, metric
sum, interannual mean), and writes the tables of month -> raster that InVEST reads. A local monthly input is a CSV
with the columns month and path, given as {file: table.csv}.

    Guswa, A. J., Brauman, K. A., Brown, C., Hamel, P., Keeler, B. L., & Sayre, S. S. (2014). Ecosystem services:
      challenges and opportunities for hydrologic modeling to support decision making. Water Resources Research, 50,
      4535-4544. https://doi.org/10.1002/2014WR015497
    Hamel, P., Valencia, J., Schmitt, R., Shrestha, M., Piman, T., Sharp, R. P., Francesconi, W., & Guswa, A. J.
      (2020). Modeling seasonal water yield for landscape management: applications in Peru and Myanmar. Journal of
      Environmental Management, 270, 110792. https://doi.org/10.1016/j.jenvman.2020.110792
"""

import csv
import os

NAME = 'seasonal_water_yield'
MODULE = 'natcap.invest.seasonal_water_yield'

# input of the recipe -> arg of InVEST, its kind and unit (UDUNITS); monthly: twelve rasters in a table month -> path
INPUTS = {
	'lulc': {'arg': 'lulc_raster_path', 'kind': 'raster', 'categorical': True},
	'dem': {'arg': 'dem_raster_path', 'kind': 'raster', 'unit': 'm'},
	'soil_group': {'arg': 'soil_group_path', 'kind': 'raster', 'categorical': True},  # 1-4: groups A-D
	'precipitation': {'arg': 'precip_raster_table', 'kind': 'raster', 'unit': 'mm', 'monthly': True},  # mm/month
	'eto': {'arg': 'et0_raster_table', 'kind': 'raster', 'unit': 'mm', 'monthly': True},  # mm/month
	'aoi': {'arg': 'aoi_path', 'kind': 'vector'},  # the watersheds over which the results are summed
	# optional, instead of the CN of the table: a raster of curve numbers (AMC II) or of the runoff threshold P0 (mm);
	# ecoser codes each pixel as class * 1000 + CN and writes the rows of the biophysical table (see derive)
	'cn': {'kind': 'raster', 'unit': '1', 'optional': True},
	'p0': {'kind': 'raster', 'unit': 'mm', 'optional': True},
	# optional, for kc: fao56 (the Kc of natural vegetation of each pixel, month by month): the NDVI of each month (its
	# fraction of ground cover) and the height of the vegetation
	'ndvi': {'kind': 'raster', 'unit': '1', 'optional': True, 'monthly': True},
	'canopy_height': {'kind': 'raster', 'unit': 'm', 'optional': True},
}
# the biophysical table built by ecoser instead of a file: {cn: 52ic | raster, kc: table of Kc by class, ...}
BIOPHYSICAL_KEYS = {'cn', 'kc', 'practice', 'formula', 'beta', 'crosswalk', 'kc_min', 'ke', 'ndvi_soil', 'ndvi_veg',
                    'u2', 'rhmin', 'rl', 'tmean'}
KC_NUMBERS = {'kc_min': (0, 0.3), 'ke': (0, 0.2), 'u2': (1, 6), 'rhmin': (20, 80), 'rl': (50, 2000), 'tmean': (-10, 40)}
CN_SOURCES = ('52ic', 'raster')
TABLES = {
	'biophysical': {'arg': 'biophysical_table_path',
	                'columns': ['lucode', 'cn_a', 'cn_b', 'cn_c', 'cn_d'] + [f'kc_{m}' for m in range(1, 13)]},
	'rain_events': {'arg': 'rain_events_table_path', 'columns': ['month', 'events']},
}
# scalar parameters: each one has to be given in the recipe (no default without a source); the user guide of InVEST
# describes alpha_m = 1/12, beta_i = 1 and gamma = 1 as its starting values, to calibrate against gauged baseflow
PARAMETERS = {
	'threshold_flow_accumulation': {'arg': 'threshold_flow_accumulation', 'unit': '1', 'min': 1},  # pixels
	# share of the annual recharge available each month: a number (e.g. '1/12') or precipitation, for alpha_m =
	# P(m-1) / P(year) from the monthly precipitation of the recipe (user guide of InVEST, seasonal climates; not
	# where snow delays the recharge: SWY has no snow)
	'alpha_m': {'arg': 'alpha_m', 'unit': '1'},
	'beta_i': {'arg': 'beta_i', 'unit': '1', 'min': 0, 'max': 1},
	'gamma': {'arg': 'gamma', 'unit': '1', 'min': 0, 'max': 1},
	'flow_dir_algorithm': {'arg': 'flow_dir_algorithm', 'options': ['D8', 'MFD']},
}
MONTHS = range(1, 13)


def required_inputs(parameters):
	return [k for k, v in INPUTS.items() if not v.get('optional')]


def required_tables(parameters):
	return list(TABLES)


def check(r):
	"""The problems of the recipe R that are particular to this model (a list of texts)."""
	out = []
	inputs = r.get('inputs') or {}
	bio = (r.get('tables') or {}).get('biophysical')
	if 'cn' in inputs and 'p0' in inputs:
		out.append('give either the input cn or the input p0, not both')
	if isinstance(bio, dict):
		out += [f'table biophysical: unknown key {k!r}' for k in sorted(set(bio) - BIOPHYSICAL_KEYS)]
		cn = bio.get('cn')
		if cn not in CN_SOURCES:
			out.append(f"table biophysical: cn must be one of {', '.join(CN_SOURCES)}, not {cn!r}")
		if not bio.get('kc'):
			out.append('table biophysical: kc is required (fao56, or a table of Kc by class with its sources)')
		if bio.get('kc') == 'fao56':
			if 'canopy_height' not in inputs or 'ndvi' not in inputs:
				out.append('kc: fao56 needs the inputs ndvi (monthly) and canopy_height for the Kc of natural '
				           'vegetation')
			from .. import kc as kcs
			for k in ('ndvi_soil', 'ndvi_veg'):
				try:
					kcs.ndvi_level(bio.get(k))
				except (TypeError, ValueError):
					out.append(f'kc: fao56 needs {k}: an NDVI with its source, or a percentile of the NDVI of the area '
					           '(e.g. p2 for bare soil, p98 for full cover)')
			for k, (lo, hi) in KC_NUMBERS.items():
				if k in bio:
					try:
						if not lo <= float(bio[k]) <= hi:
							raise ValueError
					except (TypeError, ValueError):
						out.append(f'table biophysical: {k} must be a number in [{lo}, {hi}]')
			if ('rl' in bio) != ('tmean' in bio):
				out.append('table biophysical: rl (leaf resistance, s/m) needs tmean (mean temperature, degC) for Fr')
			if ('u2' in bio) != ('rhmin' in bio):
				out.append('table biophysical: give u2 and rhmin together (climate of the mid-season, FAO-56 Eq. 62)')
		elif any(k in bio for k in ('kc_min', 'ke', 'ndvi_soil', 'ndvi_veg', 'u2', 'rhmin', 'rl', 'tmean')):
			out.append('table biophysical: kc_min, ke, ndvi_soil, ndvi_veg, u2, rhmin, rl and tmean are for kc: fao56')
		if cn == '52ic':
			from .. import cn52ic
			if bio.get('practice') not in cn52ic.PRACTICES:
				out.append(f"table biophysical: practice must be one of {', '.join(cn52ic.PRACTICES)} (tillage along "
				           "the slope, along the contour, or their mean when it is not known)")
			if 'cn' in inputs or 'p0' in inputs:
				out.append('table biophysical: cn: 52ic takes the CN from Table 2.3, so leave out the inputs cn and p0')
			try:
				if 'beta' in bio and not float(bio['beta']) > 0:
					raise ValueError
			except (TypeError, ValueError):
				out.append('table biophysical: beta must be a number > 0 (the regional factor of the 5.2-IC)')
		elif 'beta' in bio or 'crosswalk' in bio:
			out.append('table biophysical: beta and crosswalk are for cn: 52ic')
		if cn == 'raster' and not ('cn' in inputs or 'p0' in inputs):
			out.append('table biophysical: cn: raster needs the input cn or p0')
		if (cn == '52ic' or 'p0' in inputs) and bio.get('formula') not in ('exact', 'temez'):
			out.append('table biophysical: formula must be exact (CN = 5080 / (50.8 + P0)) or temez '
			           '(CN = 5000 / (50 + P0))')
	elif 'cn' in inputs or 'p0' in inputs:
		out.append('the inputs cn and p0 need the table biophysical as {cn: raster, kc: ...}')
	return out


def derive(recipe, paths, folder, log=print):
	"""The inputs and tables that ecoser derives for this model from the prepared PATHS, written in FOLDER: (paths,
	tables). With the table biophysical as {cn: 52ic, ...}, the LULC (classes of CORINE) is split by the slope of the
	DEM and the table is built from Table 2.3 of the 5.2-IC (cn52ic.biophysical); with {cn: raster, ...}, the LULC
	is coded class * 1000 + CN of the input cn (or p0, converted) and the table is built from those codes; with
	alpha_m: precipitation, the table of monthly alpha is written from the precipitation of the recipe."""
	import numpy as np
	from .. import cn52ic, prep, tables as tabs
	paths, out = dict(paths), {}
	os.makedirs(folder, exist_ok=True)
	bio = (recipe.get('tables') or {}).get('biophysical')
	if isinstance(bio, dict):
		from .. import kc as kcs
		fao56 = bio['kc'] == 'fao56'
		climate = {k: float(bio[k]) for k in ('u2', 'rhmin') if k in bio}
		kc = (kcs.class_table(os.path.join(folder, 'kc_fao56.csv'), cover_rows=True, **climate) if fao56
		      else tabs.path_of(bio['kc']))
		lulc, gt, proj, lulc_nd = prep.read_raster(paths['lulc'])
		lulc = lulc.astype(np.int64)
		if lulc_nd is not None and lulc_nd != prep.NODATA_INT:
			lulc = np.where(lulc == lulc_nd, prep.NODATA_INT, lulc)
		if bio['cn'] == '52ic':
			slope = prep.slope_percent(paths['dem'])
			if slope.shape != lulc.shape:
				raise ValueError('the DEM and the LULC are not on the same grid')
			s = prep.slope_class(slope)
			codes = np.where((lulc == prep.NODATA_INT) | (s == prep.NODATA_INT), prep.NODATA_INT,
			                 lulc * 10 + s).astype(np.int32)
			steep = float((s[codes != prep.NODATA_INT] == 1).mean()) if (codes != prep.NODATA_INT).any() else 0.0
			log(f'LULC split by slope (>= 3 % in {steep:.1%} of the pixels, slope of the DEM at the pixel of the recipe)')
			present = sorted(int(c) for c in np.unique(codes) if c != prep.NODATA_INT)
			crosswalk = tabs.path_of(bio['crosswalk']) if bio.get('crosswalk') else cn52ic.CROSSWALK
			out['biophysical'] = cn52ic.biophysical(kc, os.path.join(folder, 'biophysical_52ic.csv'),
			                                        bio['practice'], bio['formula'], codes=present,
			                                        crosswalk=crosswalk, beta=float(bio.get('beta', 1)))
		else:
			name = 'cn' if 'cn' in paths else 'p0'
			arr, gt2, proj2, nd = prep.read_raster(paths[name])
			if arr.shape != lulc.shape or not _same_grid(gt2, gt, proj2, proj):
				raise ValueError(f'the input {name} and the LULC are not on the same grid')
			arr = arr.astype('float64')
			bad = np.isnan(arr) | ((arr == nd) if nd is not None else False)
			if name == 'p0':
				arr = prep.cn_from_p0(np.where(bad, 0, arr), bio['formula'])  # raises for P0 < 0
				origin = f"the raster p0 of the recipe, CN = {cn52ic._formula_text(bio['formula'])}"
			else:
				origin = 'the raster cn of the recipe'
			cn = np.round(arr)
			wrong = ~bad & ~((cn > 0) & (cn <= 100))
			if wrong.any():
				raise ValueError(f'{int(wrong.sum())} pixels of the input {name} give a CN outside (0, 100]')
			cn = np.where(bad, prep.NODATA_INT, cn).astype(np.int64)
			codes = prep.composite_codes(lulc, cn)
			present = sorted(int(c) for c in np.unique(codes) if c != prep.NODATA_INT)
			out['biophysical'] = cn52ic.biophysical_from_cn(kc, os.path.join(folder, 'biophysical_cn.csv'), present,
			                                                origin=origin)
			log(f'LULC coded as class * 1000 + CN of the input {name} ({len(present)} combinations)')
		if fao56:
			codes, out['biophysical'] = _kc_fao56(bio, paths, lulc, codes, out['biophysical'], gt, proj, folder, log)
		paths['lulc'] = prep.write_raster(os.path.join(folder, 'lulc_cn.tif'), codes, gt, proj, prep.NODATA_INT)
	params = recipe.get('parameters') or {}
	if str(params.get('alpha_m', '')).strip().lower() == 'precipitation':
		out['monthly_alpha'] = alpha_table(paths, folder)
		log('alpha_m = P(m-1) / P(year) from the mean monthly precipitation over the area')
	return paths, out


def _kc_fao56(bio, paths, lulc, codes, table, gt, proj, folder, log):
	"""The codes base * 100 + i and the biophysical table for kc: fao56: i = kc.CROP_BIN where the Kc of the class
	comes from FAO-56 Tables 11-12, and the index of the twelve monthly Kc of the pixel where they come from its cover
	and height (method cover of tablas/clc_kc.csv), grouped (kc.group_vectors)."""
	import numpy as np
	from .. import kc as kcs, prep
	classes = kcs.classes()
	valid = codes != prep.NODATA_INT
	unknown = sorted(set(np.unique(lulc[valid]).tolist()) - set(classes))
	if unknown:
		raise ValueError(f'kc: fao56 needs the LULC of CORINE Land Cover (level 3): unknown classes {unknown[:10]}')
	cover_classes = [c for c, r in classes.items() if r['method'] == 'cover']
	is_cover = valid & np.isin(lulc, cover_classes)
	h = _grid(paths['canopy_height'], 'canopy_height', lulc.shape, gt, proj)
	months = month_paths(month_table(paths, 'ndvi', folder))
	ndvi = np.stack([_grid(months[m], f'ndvi (month {m})', lulc.shape, gt, proj) for m in MONTHS])
	inside = ndvi[:, is_cover]
	soil = kcs.ndvi_level(bio['ndvi_soil'], inside)
	veg = kcs.ndvi_level(bio['ndvi_veg'], inside)
	fc = kcs.fc_from_ndvi(ndvi, soil, veg)
	kc_min, ke = float(bio.get('kc_min', kcs.KC_MIN)), float(bio.get('ke', kcs.KE))
	climate = {k: float(bio[k]) for k in ('u2', 'rhmin') if k in bio}
	fr = kcs.stomatal_factor(float(bio['rl']), climate.get('u2', 2.0), float(bio['tmean'])) if 'rl' in bio else 1.0
	value = kcs.kc_cover(fc, h, kc_min, ke, fr=fr, **climate)  # (12, rows, cols)
	missing = is_cover & np.isnan(value).any(axis=0)
	vectors = np.where(np.isnan(value), np.nan, value)[:, is_cover].T  # (n, 12)
	filled = kcs.fill_missing(vectors, lulc[is_cover])
	if missing.any():
		log(f'{int(missing.sum())} pixels of natural vegetation without NDVI or height in some month: they take the '
		    'median monthly Kc of their class')
	base = codes[is_cover].astype(np.int64)
	index, groups, rmse = kcs.group_vectors(base, filled)
	out = np.where(valid, codes.astype(np.int64) * 100 + kcs.CROP_BIN, prep.NODATA_INT)
	out[is_cover] = base * 100 + index
	out = out.astype(np.int32)
	if is_cover.any():
		log(f'monthly Kc of {int(is_cover.sum())} pixels from their cover (NDVI of bare soil {soil:.2f}, of full cover '
		    f'{veg:.2f}) and height: mean {float(np.mean(filled)):.2f}, grouped into {len(groups)} sets of 12 Kc '
		    f'(RMSE of the grouping {rmse:.3f}), Fr {fr:.2f}')
	pairs = {divmod(int(c), 100) for c in np.unique(out) if c != prep.NODATA_INT}
	source = kcs.cover_source(kc_min, ke, fr, soil, veg, bio, climate)
	return out, kcs.expand_cover(table, os.path.join(folder, 'biophysical_kc.csv'), pairs, groups, source)


def _grid(path, name, shape, gt, proj):
	"""The raster at PATH as float with NaN on its NoData, checked to be on the grid of the LULC."""
	import numpy as np
	from .. import prep
	arr, gt2, proj2, nd = prep.read_raster(path)
	if arr.shape != shape or not _same_grid(gt2, gt, proj2, proj):
		raise ValueError(f'the input {name} and the LULC are not on the same grid')
	a = arr.astype('float64')
	if nd is not None:
		a[a == nd] = np.nan
	return a


def _same_grid(gt1, gt2, proj1, proj2):
	"""Same geotransform (to a thousandth of a pixel) and same CRS."""
	import numpy as np
	from osgeo import osr
	if not np.allclose(gt1, gt2, rtol=0, atol=abs(gt2[1]) * 1e-3):
		return False
	a, b = osr.SpatialReference(wkt=proj1), osr.SpatialReference(wkt=proj2)
	return bool(a.IsSame(b))


def alpha_table(paths, folder):
	"""The CSV month,alpha of alpha_m = P(m-1) / P(year), from the mean of each monthly raster of precipitation over
	its valid pixels (those inside the area once masked)."""
	from .. import prep
	rows = month_paths(month_table(paths, 'precipitation', folder))
	alpha = prep.monthly_alpha([prep.area_mean(rows[m]) for m in MONTHS])
	out = os.path.join(folder, 'monthly_alpha.csv')
	with open(out, 'w', newline='', encoding='utf-8') as f:
		w = csv.writer(f)
		w.writerow(['month', 'alpha'])
		for m in MONTHS:
			w.writerow([m, round(alpha[m], 6)])
	return out


def month_paths(table):
	"""{month: raster} of the CSV month,path TABLE (read as tables.read: commas, semicolons or tabs, UTF-8 or cp1252),
	its relative paths made absolute against the folder of the table (as InVEST reads them). Raises ValueError for a
	month repeated or not a whole number."""
	from .. import tables
	base = os.path.dirname(os.path.abspath(table))
	out = {}
	for i, r in enumerate(tables.read(table), 2):
		try:
			m = int(float(r['month']))
		except KeyError:
			raise ValueError('it has no column month') from None
		except ValueError:
			raise ValueError(f"line {i}: month {r['month']!r} is not a number") from None
		if m in out:
			raise ValueError(f'line {i}: month {m} again (each month once)')
		p = str(r.get('path') or '').strip()
		out[m] = p if os.path.isabs(p) else os.path.join(base, p)
	return out


def month_problems(table):
	"""The problems of the CSV month,path TABLE of a local monthly input: its columns, its twelve months and the
	rasters it lists."""
	try:
		months = month_paths(table)
	except (OSError, KeyError, ValueError, TypeError) as e:
		return [f'{table}: not a table month,path ({e})']
	out = []
	if sorted(months) != list(MONTHS):
		out.append(f'{table}: it needs the months 1 to 12, once each')
	missing = [os.path.basename(p) for p in months.values() if not os.path.exists(p)]
	if missing:
		out.append(f"{table}: rasters not found (relative paths are to the folder of the table): {', '.join(missing)}")
	return out


def month_table(paths, name, folder):
	"""The CSV month,path of the monthly input NAME: written from PATHS ({NAME_m01: raster, ...}) in FOLDER, or the
	table given as a local file (PATHS[NAME])."""
	if name in paths:
		return paths[name]
	missing = [m for m in MONTHS if f'{name}_m{m:02d}' not in paths]
	if missing:
		raise ValueError(f'input {name!r}: no raster for the months {missing}')
	os.makedirs(folder, exist_ok=True)
	out = os.path.join(folder, f'{name}_months.csv')
	with open(out, 'w', newline='', encoding='utf-8') as f:
		w = csv.writer(f)
		w.writerow(['month', 'path'])
		for m in MONTHS:
			w.writerow([m, os.path.abspath(paths[f'{name}_m{m:02d}'])])
	return out


def args(recipe, paths, tables, workspace):
	"""The args of execute: PATHS of the prepared inputs (input -> file), TABLES (table -> file)."""
	params = recipe.get('parameters') or {}
	missing = [k for k in PARAMETERS if k not in params]
	if missing:
		raise ValueError(f"seasonal_water_yield needs parameters: {', '.join(missing)} (the user guide of InVEST "
		                 "starts from alpha_m: 1/12, beta_i: 1, gamma: 1, and threshold_flow_accumulation from the "
		                 "streams of the DEM; calibrate them against gauged baseflow)")
	for k, spec in PARAMETERS.items():
		v = params[k]
		if 'options' in spec and v not in spec['options']:
			raise ValueError(f"parameter {k} must be one of {', '.join(spec['options'])}, not {v!r}")
	inputs = os.path.join(workspace, 'inputs')
	monthly = 'monthly_alpha' in tables
	if str(params['alpha_m']).strip().lower() == 'precipitation' and not monthly:
		raise ValueError('alpha_m: precipitation needs the table of monthly alpha (derive)')
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'threshold_flow_accumulation': float(params['threshold_flow_accumulation']),
	     'beta_i': float(params['beta_i']), 'gamma': float(params['gamma']),
	     'flow_dir_algorithm': params['flow_dir_algorithm'],
	     'user_defined_local_recharge': False, 'user_defined_climate_zones': False, 'monthly_alpha': monthly,
	     'lulc_raster_path': paths['lulc'], 'dem_raster_path': paths['dem'], 'soil_group_path': paths['soil_group'],
	     'aoi_path': paths['aoi'],
	     'precip_raster_table': month_table(paths, 'precipitation', inputs),
	     'et0_raster_table': month_table(paths, 'eto', inputs),
	     'biophysical_table_path': tables['biophysical'], 'rain_events_table_path': tables['rain_events']}
	if monthly:
		a['monthly_alpha_path'] = tables['monthly_alpha']
	else:
		a['alpha_m'] = str(params['alpha_m'])
	return a
