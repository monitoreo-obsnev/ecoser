"""Carbon (natcap.invest.carbon): carbon stored as the sum of four pools per class of land cover (t/ha: above and
below ground, soil, dead matter) and, with a second land cover, its change. The pools of each class come from
tables.py (with their sources), or ecoser builds them from maps of carbon over the study area (carbon_pools:
{from: maps}): the mean of the pixels of each class of the land cover of the biomass carbon of Spawn et al. (2020;
inputs agb_carbon and bgb_carbon) and of the soil organic carbon stock of 0-30 cm of SoilGrids 2.0 (Poggio et al.
2021; input soil_carbon). No global map gives the dead matter (dead wood and litter): its pool is 0, which the
table says, or, with dead: ipcc2006 and the classes of forest (forest: [10, 95] for ESA WorldCover), the Tier 1 litter
of mature forests of IPCC (2006, Vol. 4, Table 2.2) of the climate of each pixel (inputs mean_temperature,
annual_precipitation and annual_pet), averaged over the pixels of each class of forest (see defaults); dead wood is
not in that table, and the classes that are not forest have none (Tier 1). InVEST applies the change of the soil and dead pools at once (the IPCC assumes 20 years): say so with
the results.

    Spawn, S. A., Sullivan, C. C., Lark, T. J., & Gibbs, H. K. (2020). Harmonized global maps of above and belowground
      biomass carbon density in the year 2010. Scientific Data, 7, 112. https://doi.org/10.1038/s41597-020-0444-4
    Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., Kempen, B., Ribeiro, E., & Rossiter, D. (2021).
      SoilGrids 2.0: producing soil information for the globe with quantified spatial uncertainty. SOIL, 7, 217-240.
      https://doi.org/10.5194/soil-7-217-2021
"""

import os

NAME = 'carbon'
MODULE = 'natcap.invest.carbon'

INPUTS = {
	'lulc_bas': {'arg': 'lulc_bas_path', 'kind': 'raster', 'categorical': True, 'land_cover': True},
	'lulc_alt': {'arg': 'lulc_alt_path', 'kind': 'raster', 'categorical': True, 'land_cover': True, 'optional': True},
	# for carbon_pools: {from: maps}: maps of carbon (Mg C/ha) whose mean over each class gives its pools
	'agb_carbon': {'kind': 'raster', 'unit': 'Mg ha-1', 'optional': True},
	'bgb_carbon': {'kind': 'raster', 'unit': 'Mg ha-1', 'optional': True},
	'soil_carbon': {'kind': 'raster', 'unit': 'Mg ha-1', 'optional': True},
	# for dead: ipcc2006: the climate of IPCC of each pixel (Vol. 4, Ch. 3, Annex 3A.5)
	'mean_temperature': {'kind': 'raster', 'unit': 'degC', 'optional': True},
	'annual_precipitation': {'kind': 'raster', 'unit': 'mm', 'optional': True},
	'annual_pet': {'kind': 'raster', 'unit': 'mm', 'optional': True},
}
CLIMATE = ('mean_temperature', 'annual_precipitation', 'annual_pet')
DEAD = ('ipcc2006',)
IPCC = ('IPCC (2006). 2006 IPCC Guidelines for National Greenhouse Gas Inventories, Vol. 4, Ch. 2 (Aalde et al.), '
        'Table 2.2, litter of mature forests (mean of broadleaf deciduous and needleleaf evergreen)')
MAPS = {'c_above': 'agb_carbon', 'c_below': 'bgb_carbon', 'c_soil': 'soil_carbon'}
MIN_PIXELS = 10  # pixels of a class with data in a map below which its mean is said to be uncertain
SOURCES = {
	'agb_carbon': 'Spawn et al. (2020), above ground biomass carbon of 2010',
	'bgb_carbon': 'Spawn et al. (2020), below ground biomass carbon of 2010',
	'soil_carbon': 'Poggio et al. (2021), SoilGrids 2.0, soil organic carbon stock of 0-30 cm',
}
DOIS = '10.1038/s41597-020-0444-4; 10.5194/soil-7-217-2021'
TABLES = {'carbon_pools': {'arg': 'carbon_pools_path', 'columns': ['lucode', 'c_above', 'c_below', 'c_soil',
                                                                   'c_dead']}}
PARAMETERS = {}


def required_inputs(parameters):
	return ['lulc_bas']


def required_tables(parameters):
	return list(TABLES)


def args(recipe, paths, tables, workspace):
	a = {'workspace_dir': workspace, 'results_suffix': recipe.get('name', ''),
	     'lulc_bas_path': paths['lulc_bas'], 'carbon_pools_path': tables['carbon_pools'],
	     'calc_sequestration': 'lulc_alt' in paths, 'do_valuation': False}
	if 'lulc_alt' in paths:
		a['lulc_alt_path'] = paths['lulc_alt']
	return a


def check(r):
	"""The problems of the recipe R that are particular to this model (a list of texts)."""
	t = (r.get('tables') or {}).get('carbon_pools')
	if not isinstance(t, dict):
		return []
	out = check_built(t)
	inputs = r.get('inputs') or {}
	out += [f'table carbon_pools from maps: the input {i!r} is required' for i in MAPS.values() if i not in inputs]
	if t.get('dead'):
		out += [f'table carbon_pools: dead: ipcc2006 needs the input {i!r}' for i in CLIMATE if i not in inputs]
	return out


def check_built(t):
	"""The problems of a built table carbon_pools T: {from: maps}."""
	if not isinstance(t, dict) or t.get('from') != 'maps' or set(t) - {'from', 'dead', 'forest'}:
		return ["table carbon_pools: ecoser builds it as {from: maps} (the maps of the inputs agb_carbon, bgb_carbon "
		        f"and soil_carbon; optionally dead: ipcc2006 with forest: [its classes]), not {t!r}"]
	out = []
	if 'dead' in t and t['dead'] not in DEAD:
		out.append(f"table carbon_pools: dead must be one of {', '.join(DEAD)}, not {t['dead']!r}")
	if ('dead' in t) != ('forest' in t):
		out.append('table carbon_pools: dead: ipcc2006 goes with forest: the classes of forest of the land cover '
		           '(e.g. [10, 95] of ESA WorldCover)')
	f = t.get('forest')
	if 'forest' in t and not (isinstance(f, list) and f and all(isinstance(c, int) and not isinstance(c, bool)
	                                                             for c in f)):
		out.append('table carbon_pools: forest must be a list of class codes, e.g. [10, 95]')
	return out


def derive(recipe, paths, folder, log=print):
	"""The table carbon_pools that ecoser builds ({from: maps}) from the prepared PATHS, in FOLDER: (paths, tables).
	Each class of the land covers gets the mean, over its pixels with data (inside the study area), of each map of
	carbon; a class of lulc_alt that is not in lulc_bas, that of its pixels in lulc_alt. A class with fewer than
	MIN_PIXELS pixels with data in a map gets its mean with a warning (in its scope and in the log); one without any
	is an error."""
	import csv

	import numpy as np

	from .. import prep
	t = (recipe.get('tables') or {}).get('carbon_pools')
	if not isinstance(t, dict) or t.get('from') != 'maps':
		return paths, {}
	os.makedirs(folder, exist_ok=True)

	def codes(name):
		arr, gt, proj, nd = prep.read_raster(paths[name])
		arr = arr.astype(np.int64)
		return np.where(arr == (prep.NODATA_INT if nd is None else nd), prep.NODATA_INT, arr), gt, proj

	bas, gt, proj = codes('lulc_bas')
	alt = codes('lulc_alt')[0] if 'lulc_alt' in paths else None
	maps = {}
	for pool, name in MAPS.items():
		arr, gt2, proj2, nd = prep.read_raster(paths[name])
		if arr.shape != bas.shape or not _same_grid(gt2, gt, proj2, proj):
			raise ValueError(f'the input {name} and lulc_bas are not on the same grid')
		arr = arr.astype('float64')
		bad = ~np.isfinite(arr) | (arr < 0) | ((arr == nd) if nd is not None else False)
		maps[pool] = np.where(bad, np.nan, arr)
	litter = _litter(t, paths, bas, gt, proj, log) if t.get('dead') else None
	rows, problems, few = [], [], []
	classes = sorted(set(np.unique(bas)) | (set(np.unique(alt)) if alt is not None else set()))
	for c in (int(c) for c in classes if c != prep.NODATA_INT):
		where = bas == c
		if not where.any():  # only in lulc_alt
			where = alt == c
		row = {'lucode': c}
		pixels = []
		for pool, arr in maps.items():
			v = arr[where]
			v = v[np.isfinite(v)]
			if v.size == 0:
				problems.append(f'class {c}: no pixel with data in {MAPS[pool]}')
				continue
			row[pool] = round(float(v.mean()), 2)
			pixels.append(v.size)
		dead = '; c_dead: not estimated (no global map of dead wood and litter), 0'
		row['c_dead'] = 0
		if litter is not None:
			if c in t['forest']:
				v = litter[where]
				v = v[np.isfinite(v)]
				if v.size == 0:
					problems.append(f'class {c}: no pixel with the climate of IPCC for its litter')
				else:
					row['c_dead'] = round(float(v.mean()), 2)
					dead = f'; c_dead: litter of {IPCC}, the climate of each pixel (dead wood not included)'
			else:
				dead = '; c_dead: 0, not forest (IPCC 2006 Tier 1: no litter nor dead wood outside forests)'
		row['source'] = ('mean of the pixels of the class in the study area: '
		                 + '; '.join(f'{pool}: {SOURCES[name]}' for pool, name in MAPS.items()) + dead)
		row['doi'] = DOIS
		n = min(pixels) if pixels else 0
		row['scope'] = f'the study area of the recipe, {n} pixels of the class' + (
			f' (fewer than {MIN_PIXELS}: an uncertain mean)' if n < MIN_PIXELS else '')
		if n < MIN_PIXELS:
			few.append(f'{c} ({n})')
		rows.append(row)
	if problems:
		raise ValueError('carbon_pools from maps: ' + '; '.join(problems)
		                 + ': give the pools of those classes in a table of yours')
	out = os.path.join(folder, 'carbon_pools_maps.csv')
	with open(out, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, ['lucode', 'c_above', 'c_below', 'c_soil', 'c_dead', 'source', 'doi', 'scope'])
		w.writeheader()
		w.writerows(rows)
	log(f'carbon_pools built from the maps of carbon: {len(rows)} classes ('
	    + ('c_dead: litter of IPCC 2006 in the forests)' if litter is not None else 'c_dead 0: not estimated)'))
	if few:
		log(f"warning: carbon_pools: classes with fewer than {MIN_PIXELS} pixels with data, an uncertain mean: "
		    f"{', '.join(few)}")
	return paths, {'carbon_pools': out}


def _litter(t, paths, lulc, gt, proj, log):
	"""The litter (t C/ha) of IPCC 2006 of the climate of each pixel (defaults.climate_zone), NaN without it."""
	import numpy as np

	from .. import defaults
	from .seasonal_water_yield import _grid
	mat, map_, pet = (_grid(paths[i], i, lulc.shape, gt, proj) for i in CLIMATE)
	zone = defaults.climate_zone(mat, map_, pet)
	table = defaults.litter()
	out = np.full(lulc.shape, np.nan)
	for key, (value, name) in table.items():
		out[zone == key] = value
	forest = np.isin(lulc, t['forest']) & np.isfinite(out)
	if forest.any():
		keys, counts = np.unique(zone[forest].astype(str), return_counts=True)
		log('climate of IPCC 2006 of the forests: ' + ', '.join(f'{table[k][1]} {n / forest.sum():.0%}'
		                                                        for k, n in zip(keys, counts)))
	return out


def _same_grid(gt1, gt2, proj1, proj2):
	from .seasonal_water_yield import _same_grid as same
	return same(gt1, gt2, proj1, proj2)
