"""Annual Water Yield (natcap.invest.annual_water_yield): mean annual water yield P - AET, with AET from the Budyko
curve of Fu as in Zhang et al. (2004), w = Z * AWC / P + 1.25 capped at 5, AWC = min(root depth, depth to the root
restricting layer) * PAWC, and AET/P <= Kc * ET0 / P on vegetation. A law of catchments: only the results aggregated
by watershed can be interpreted, and only over a multi-year period (no change of storage).

    Zhang, L., et al. (2004). A rational function approach for estimating mean annual evapotranspiration. Water
      Resources Research, 40, W02502. https://doi.org/10.1029/2003WR002710
    Donohue, R. J., Roderick, M. L., & McVicar, T. R. (2012). Roots, storms and soil pores. Journal of Hydrology,
      436-437, 35-50. https://doi.org/10.1016/j.jhydrol.2012.02.033 (Z ~ 0.2 N, N the rain events per year)

Without the input pawc, ecoser computes it (derive, prep.pawc) from SoilGrids 2.0 (Poggio et al. 2021): the mean of
(water content at 33 kPa - at 1500 kPa) * (1 - coarse fragments) of its layers, weighted by their thickness down to
the depth to the root restricting layer of each pixel (at most the 200 cm of SoilGrids), the depth of soil over
which InVEST applies it.

    Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., Kempen, B., Ribeiro, E., & Rossiter, D. (2021).
      SoilGrids 2.0: producing soil information for the globe with quantified spatial uncertainty. SOIL, 7, 217-240.
      https://doi.org/10.5194/soil-7-217-2021

With the table biophysical as {from: maps, ndvi_soil: ..., ndvi_veg: ...}, ecoser builds it for a LULC of ESA WorldCover
(see defaults): each class in each biome of RESOLVE (input biome) is a code class * 100 + biome of the LULC it writes;
its root depth is the D95 of Schenk & Jackson (2002) of the vegetation of the biome, and its Kc the mean over its
pixels of the annual Kc of FAO-56 of each pixel (the monthly Kc from the NDVI of each month and the height of the
vegetation, kc.kc_cover, weighted by the monthly ET0 of the input eto_monthly); open water takes 1.05. A class whose
Kc falls outside the range of FAO-56 (defaults.KC_RANGE) is said, with the run.

    Schenk, H. J., & Jackson, R. B. (2002). The global biogeography of roots. Ecological Monographs, 72(3), 311-328.
      https://doi.org/10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2
    Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). Crop evapotranspiration. FAO Irrigation and Drainage
      Paper 56. FAO, Rome
"""

import os

from ..prep import SOILGRIDS_LAYERS_CM as SOIL_LAYERS

NAME = 'annual_water_yield'
MODULE = 'natcap.invest.annual_water_yield'

# input of the recipe -> arg of InVEST, its kind and unit (UDUNITS)
INPUTS = {
	'lulc': {'arg': 'lulc_path', 'kind': 'raster', 'categorical': True, 'land_cover': True},
	'precipitation': {'arg': 'precipitation_path', 'kind': 'raster', 'unit': 'mm'},  # mean annual total
	'eto': {'arg': 'eto_path', 'kind': 'raster', 'unit': 'mm'},  # mean annual reference ET
	'depth_to_root_rest_layer': {'arg': 'depth_to_root_rest_layer_path', 'kind': 'raster', 'unit': 'mm'},
	# fraction 0-1; or ecoser computes it (derive) from the water content of the layers of SoilGrids 2.0 below
	'pawc': {'arg': 'pawc_path', 'kind': 'raster', 'unit': '1', 'optional': True},
	'watersheds': {'arg': 'watersheds_path', 'kind': 'vector'},  # with an integer field ws_id
	'sub_watersheds': {'arg': 'sub_watersheds_path', 'kind': 'vector', 'optional': True},  # field subws_id
	# for the PAWC that ecoser computes: the water content at field capacity (33 kPa) and at the wilting point (1500
	# kPa), and the coarse fragments, of each layer of SoilGrids 2.0 (fractions: the water contents of Earth Engine are; cfvo needs scale 0.001), a variable each
	'wv0033': {'kind': 'raster', 'unit': '1', 'optional': True, 'layers': SOIL_LAYERS},
	'wv1500': {'kind': 'raster', 'unit': '1', 'optional': True, 'layers': SOIL_LAYERS},
	'cfvo': {'kind': 'raster', 'unit': '1', 'optional': True, 'layers': SOIL_LAYERS},
	# for the table biophysical {from: maps}: the biome of RESOLVE of each pixel, the NDVI and the ET0 of each month and
	# the height of the vegetation
	'biome': {'kind': 'raster', 'categorical': True, 'optional': True},
	'ndvi': {'kind': 'raster', 'unit': '1', 'optional': True, 'monthly': True},
	'eto_monthly': {'kind': 'raster', 'unit': 'mm', 'optional': True, 'monthly': True},
	'canopy_height': {'kind': 'raster', 'unit': 'm', 'optional': True},
}
FROM_MAPS = ('biome', 'ndvi', 'eto_monthly', 'canopy_height')  # the inputs of the table biophysical {from: maps}
BUILT_KEYS = {'from', 'ndvi_soil', 'ndvi_veg', 'kc_min', 'ke', 'u2', 'rhmin'}
SOIL = ('wv0033', 'wv1500', 'cfvo')
PROFILE_CM = 200  # the bottom of the profile of SoilGrids 2.0
TABLES = {'biophysical': {'arg': 'biophysical_table_path', 'columns': ['lucode', 'lulc_veg', 'root_depth', 'kc']}}
PARAMETERS = {'seasonality_constant': {'arg': 'seasonality_constant', 'unit': '1', 'min': 0}}


def required_inputs(parameters):
	return [k for k, v in INPUTS.items() if not v.get('optional')]


def required_tables(parameters):
	return list(TABLES)


def args(recipe, paths, tables, workspace):
	"""The args of execute: PATHS of the prepared inputs (input -> file), TABLES (table -> file)."""
	params = recipe.get('parameters') or {}
	if 'seasonality_constant' not in params:
		raise ValueError('annual_water_yield needs parameters: {seasonality_constant: Z} (Z ~ 0.2 N, Donohue et al. '
		                 '2012; calibrate it against gauged watersheds)')
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'seasonality_constant': float(params['seasonality_constant'])}
	for name, spec in INPUTS.items():
		if name in paths and 'arg' in spec:  # those without arg are for ecoser (the PAWC, the biophysical table)
			a[spec['arg']] = paths[name]
	a['biophysical_table_path'] = tables['biophysical']
	return a


def check(r):
	"""The problems of the recipe R that are particular to this model (a list of texts)."""
	inputs = r.get('inputs') or {}
	out = []
	bio = (r.get('tables') or {}).get('biophysical')
	if isinstance(bio, dict):
		out += check_built(bio)
		out += [f'table biophysical from maps: the input {i!r} is required' for i in FROM_MAPS if i not in inputs]
	if 'pawc' not in inputs:
		missing = [i for i in SOIL if i not in inputs]
		if missing:
			out.append("input 'pawc' is required, or the layers of SoilGrids 2.0 for ecoser to compute it: "
			           + ', '.join(repr(i) for i in missing))
		files = [i for i in SOIL if isinstance(inputs.get(i), dict) and 'file' in inputs[i]]
		if files:  # one file cannot be the six layers: ecoser computes the PAWC from those of Earth Engine
			out.append(f"the layers of SoilGrids ({', '.join(repr(i) for i in files)}) come from Earth Engine (a "
			           "variable each); with files of your own, give the input 'pawc' instead")
	return out


def check_built(t):
	"""The problems of a built table biophysical T: {from: maps, ndvi_soil, ndvi_veg, ...}."""
	from .. import kc as kcs
	from .seasonal_water_yield import KC_NUMBERS
	if t.get('from') != 'maps':
		return [f'table biophysical: ecoser builds it as {{from: maps, ...}}, not {t!r}']
	out = [f'table biophysical: unknown key {k!r}' for k in sorted(set(t) - BUILT_KEYS)]
	for k in ('ndvi_soil', 'ndvi_veg'):
		try:
			kcs.ndvi_level(t.get(k))
		except (TypeError, ValueError):
			out.append(f'table biophysical: {k} is required: an NDVI with its source, or a percentile of the NDVI of '
			           'the area (e.g. p2 for bare soil, p98 for full cover)')
	for k, (lo, hi) in KC_NUMBERS.items():
		if k in t:
			try:
				if not lo <= float(t[k]) <= hi:
					raise ValueError
			except (TypeError, ValueError):
				out.append(f'table biophysical: {k} must be a number in [{lo}, {hi}]')
	if ('u2' in t) != ('rhmin' in t):
		out.append('table biophysical: give u2 and rhmin together (climate of the mid-season, FAO-56 Eq. 62)')
	return out


def derive(recipe, paths, folder, log=print):
	"""Without the input pawc, the PAWC that ecoser computes from the layers of SoilGrids 2.0 (see the module), in
	FOLDER: (paths, tables)."""
	import numpy as np

	from .. import models, prep
	tables = {}
	bio = (recipe.get('tables') or {}).get('biophysical')
	if isinstance(bio, dict):
		paths, tables = biophysical_from_maps(bio, paths, folder, log)
	if 'pawc' in paths or not all(models.layer_name(i, *SOIL_LAYERS[0]) in paths for i in SOIL):
		return paths, tables
	paths = dict(paths)
	os.makedirs(folder, exist_ok=True)
	like = paths[models.layer_name(SOIL[0], *SOIL_LAYERS[0])]
	depth, gt, proj, nd = prep.read_raster(paths['depth_to_root_rest_layer'])
	_, gt_l, proj_l, _ = prep.read_raster(like)
	from .seasonal_water_yield import _same_grid
	if not _same_grid(gt, gt_l, proj, proj_l) or depth.shape != prep.read_raster(like)[0].shape:
		# a local file of another grid: on that of SoilGrids for the PAWC (InVEST aligns the rest itself)
		aligned = prep.align(paths['depth_to_root_rest_layer'], like, os.path.join(folder, 'depth_on_grid.tif'))
		depth, gt, proj, nd = prep.read_raster(aligned)
		paths['depth_to_root_rest_layer'] = aligned  # InVEST also needs it in the projected CRS of the recipe
		log('depth_to_root_rest_layer resampled (bilinear) to the grid of the layers of SoilGrids')
	depth = depth.astype('float64')
	bad = ~np.isfinite(depth) | (depth < 0) | ((depth == nd) if nd is not None else False)
	if bad.all():
		raise ValueError('depth_to_root_rest_layer has no data over the area (the image of MonitorEO covers only Spain: '
		                 'outside it, give a file or an image of your own, e.g. a clip of python -m monitoreo.bedrock)')
	depth_cm = np.where(bad, np.nan, np.minimum(depth / 10, PROFILE_CM))  # mm -> cm, within the profile
	stacks = {}
	for i in SOIL:
		layers = []
		for t, b in SOIL_LAYERS:
			arr, gt2, proj2, nd2 = prep.read_raster(paths[models.layer_name(i, t, b)])
			if arr.shape != depth.shape:
				raise ValueError(f'the layer {t}-{b} cm of {i} and depth_to_root_rest_layer are not on the same grid')
			arr = arr.astype('float64')
			layers.append(np.where(~np.isfinite(arr) | ((arr == nd2) if nd2 is not None else False), -1, arr))
		stacks[i] = np.stack(layers)
	out = prep.pawc(stacks['wv0033'], stacks['wv1500'], stacks['cfvo'], np.nan_to_num(depth_cm, nan=0), scale=1.0)
	out = np.where(np.isnan(depth_cm), np.nan, out)
	nodata = -1.0
	paths['pawc'] = os.path.join(folder, 'pawc_soilgrids.tif')
	prep.write_raster(paths['pawc'], np.where(np.isfinite(out), out, nodata).astype('float32'), gt, proj, nodata)
	ok = np.isfinite(out)
	log(f'PAWC from SoilGrids 2.0 down to the depth to the root restricting layer (at most {PROFILE_CM} cm): mean '
	    f'{float(out[ok].mean()) if ok.any() else float("nan"):.3f} over {int(ok.sum())} pixels')
	return paths, tables


def biophysical_from_maps(bio, paths, folder, log=print):
	"""The table biophysical {from: maps} (see the module) and the LULC coded class * 100 + biome, in FOLDER:
	(paths, {'biophysical': path})."""
	import csv

	import numpy as np

	from .. import defaults, kc as kcs, prep
	from .seasonal_water_yield import MONTHS, _grid, month_table
	paths = dict(paths)
	os.makedirs(folder, exist_ok=True)
	lulc, gt, proj, nd = prep.read_raster(paths['lulc'])
	lulc = lulc.astype(np.int64)
	missing = (lulc == nd) if nd is not None else np.zeros(lulc.shape, bool)
	unknown = sorted(set(np.unique(lulc[~missing]).tolist()) - set(defaults.curve_numbers()))
	if unknown:
		raise ValueError(f'table biophysical from maps needs the LULC of ESA WorldCover: unknown classes {unknown[:10]}')
	biome = _grid(paths['biome'], 'biome', lulc.shape, gt, proj)
	lost = ~missing & ~np.isfinite(biome)
	if lost.any():  # the coarse coasts of RESOLVE: the biome of most of the area, so that no pixel is left out
		known = biome[~missing & np.isfinite(biome)].astype(np.int64)
		if not known.size:
			raise ValueError('table biophysical from maps: the input biome has no data over the area')
		major = int(np.bincount(known).argmax())
		biome = np.where(lost, major, biome)
		log(f'warning: {100 * lost.sum() / (~missing).sum():.1f} % of the pixels of the LULC have no biome of RESOLVE '
		    f'(coasts, islets): they take that of most of the area, {major}')
	h = _grid(paths['canopy_height'], 'canopy_height', lulc.shape, gt, proj)

	def months(name):
		with open(month_table(paths, name, folder), newline='', encoding='utf-8') as f:
			rows = {int(r['month']): r['path'] for r in csv.DictReader(f)}
		return np.stack([_grid(rows[m], f'{name} (month {m})', lulc.shape, gt, proj) for m in MONTHS])

	ndvi, eto = months('ndvi'), months('eto_monthly')
	land = ~missing & (lulc != defaults.WATER)
	soil = kcs.ndvi_level(bio['ndvi_soil'], ndvi[:, land])
	veg = kcs.ndvi_level(bio['ndvi_veg'], ndvi[:, land])
	climate = {k: float(bio[k]) for k in ('u2', 'rhmin') if k in bio}
	kc_min, ke = float(bio.get('kc_min', kcs.KC_MIN)), float(bio.get('ke', kcs.KE))
	kc_m = kcs.kc_cover(kcs.fc_from_ndvi(ndvi, soil, veg), h, kc_min, ke, **climate)
	kc = np.where(lulc == defaults.WATER, defaults.KC_WATER, defaults.annual_kc(kc_m, eto))
	ok = ~missing & np.isfinite(biome)
	codes = np.where(ok, lulc * defaults.CODE + np.where(ok, biome, 0).astype(np.int64), prep.NODATA_INT)
	biomes, sj = defaults.root_types()
	rows, by_class = [], {}
	for code in (int(c) for c in np.unique(codes) if c != prep.NODATA_INT):
		cls, b = divmod(code, defaults.CODE)
		v = kc[codes == code]
		v = v[np.isfinite(v)]
		if not v.size:  # no Kc in the class of this biome: that of the class in the area
			v = kc[(lulc == cls) & np.isfinite(kc)]
		if not v.size:
			raise ValueError(f'class {cls}: no pixel with NDVI, height and ET0 for its Kc')
		veg_, depth, kind = defaults.root_depth(cls, b, biomes, sj)
		by_class[code] = float(v.mean())
		rows.append({'lucode': code, 'lulc_veg': veg_, 'root_depth': round(depth), 'kc': round(by_class[code], 3),
		             'source': (f'class {cls} of ESA WorldCover in biome {b} of RESOLVE (2017); root_depth: '
		                        + (f'D95 of {kind} of {defaults.SJ_SOURCE}' if kind else 'no vegetation')
		                        + '; kc: ' + ('open water, FAO-56 Table 12' if cls == defaults.WATER else
		                                     f'mean over {v.size} pixels of the annual Kc of FAO-56 (Allen et al. 1998, '
		                                     'Eq. 98-101 from the NDVI and the height, weighted by the monthly ET0)')),
		             'doi': f'{defaults.SJ_DOI}; {defaults.RESOLVE_DOI}', 'scope': 'the study area of the recipe'})
	for w in defaults.kc_out_of_range(by_class):
		log(f'warning: table biophysical: {w}')
	out = os.path.join(folder, 'biophysical_maps.csv')
	with open(out, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, fieldnames=list(rows[0]))
		w.writeheader()
		w.writerows(rows)
	paths['lulc'] = prep.write_raster(os.path.join(folder, 'lulc_biome.tif'), codes.astype(np.int32), gt, proj,
	                                  prep.NODATA_INT)
	log(f'table biophysical from maps: {len(rows)} classes of WorldCover by biome (NDVI of bare soil {soil:.2f}, '
	    f'of full cover {veg:.2f})')
	return paths, {'biophysical': out}
