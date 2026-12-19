"""The values by default of the tables that ecoser builds from maps for any area, each from its source (tablas/):

curve numbers   of each class of ESA WorldCover by hydrologic soil group, from Table 2-2 of TR-55 (USDA SCS 1986) with
                the crosswalk worldcover_tr55.csv (its notes say what each choice assumes)
root depth      of each class of WorldCover and biome of RESOLVE (2017), the depth above which 95 % of the roots are
                (D95) of the vegetation type of Schenk & Jackson (2002, Table 4) that resolve_sj2002.csv gives to
                the woody (tree cover, shrubland, mangroves) or herbaceous (the others with vegetation) classes of
                each biome; built-up, snow and ice and water have no vegetation (lulc_veg 0) and no root depth
litter          the Tier 1 litter carbon stock of mature forests of IPCC (2006, Vol. 4, Table 2.2) of the climate of
                each pixel (Vol. 4, Ch. 3, Annex 3A.5: mean annual temperature MAT and the ratio of precipitation to
                potential evapotranspiration MAP:PET), the mean of its broadleaf deciduous and needleleaf evergreen
                forests, as WorldCover does not tell them apart; dead wood, not available in that table, is not
                included; the classes that are not forest have none (Tier 1: 0)
annual Kc       the mean of the monthly Kc of FAO-56 of each pixel (kc.kc_cover, from its ground cover and height)
                weighted by the monthly ET0, the mean over the pixels of each class
"""

import numpy as np

from . import tables

TR55 = 'tr55_tabla22.csv'
WORLDCOVER_TR55 = 'worldcover_tr55.csv'
SJ2002 = 'sj2002_tabla4.csv'
RESOLVE_SJ2002 = 'resolve_sj2002.csv'
IPCC2006 = 'ipcc2006_tabla22.csv'
WOODY = (10, 20, 95)  # WorldCover: tree cover, shrubland, mangroves
NO_VEGETATION = (50, 70, 80)  # WorldCover: built-up, snow and ice, permanent water bodies
FOREST = (10, 95)  # WorldCover: tree cover, mangroves
WATER = 80  # WorldCover: permanent water bodies, Kc of open water
KC_WATER = 1.05  # FAO-56 Table 12, open water (fao56_kc.csv)
# the range of the Kc of FAO-56: from that of bare soil (Kc min, 0.15) to 1.20, the base of the Kc max of Eq. 72: an
# annual Kc of a class outside it is said
KC_RANGE = (0.15, 1.25)  # FAO-56: Kc 0.15-1.20, and Kc max = max(1.2 + climate, Kcb + 0.05) (Eq. 72)
CODE = 100  # a code of the LULC of AWY is class * CODE + biome
SJ_SOURCE = ('Schenk, H. J., & Jackson, R. B. (2002). The global biogeography of roots. Ecological Monographs, 72(3), '
             '311-328, Table 4 (D95)')
SJ_DOI = '10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2'
RESOLVE = ('Dinerstein, E., et al. (2017). An ecoregion-based approach to protecting half the terrestrial realm. '
           'BioScience, 67(6), 534-545')
RESOLVE_DOI = '10.1093/biosci/bix014'


def _rows(name):
	return tables.read(tables.path_of(name))


def curve_numbers(table=TR55, crosswalk=WORLDCOVER_TR55):
	"""{class of WorldCover: ((cn_a, cn_b, cn_c, cn_d), text of the row of TR-55 and the note of the crosswalk)}."""
	tr = {r['key']: r for r in _rows(table)}
	out = {}
	for r in _rows(crosswalk):
		row = tr[r['tr55']]
		out[int(r['worldcover'])] = (tuple(int(row[f'cn_{g}']) for g in 'abcd'),
		                             f"TR-55 Table {row['table']}: {row['cover']} ({r['note']})")
	return out


def root_types(table=SJ2002, crosswalk=RESOLVE_SJ2002):
	"""{biome of RESOLVE: (vegetation type of Schenk & Jackson of its woody classes, of its herbaceous ones)} and
	{vegetation type: (name, D95 in mm)}."""
	sj = {r['key']: (r['vegetation'], float(r['d95_cm']) * 10) for r in _rows(table)}
	biomes = {int(r['biome']): (r['woody'], r['herbaceous']) for r in _rows(crosswalk)}
	unknown = {t for pair in biomes.values() for t in pair} - set(sj)
	if unknown:
		raise ValueError(f'{crosswalk}: unknown vegetation types {sorted(unknown)}')
	return biomes, sj


def root_depth(worldcover, biome, biomes=None, sj=None):
	"""(lulc_veg, root depth in mm, vegetation type or None) of a class of WorldCover in a biome of RESOLVE."""
	if biomes is None:
		biomes, sj = root_types()
	if worldcover in NO_VEGETATION:
		return 0, 0.0, None
	if biome not in biomes:
		raise ValueError(f'biome {biome} of RESOLVE is not in {RESOLVE_SJ2002}')
	kind = biomes[biome][0 if worldcover in WOODY else 1]
	return 1, sj[kind][1], sj[kind][0]


def climate_zone(mat, map_, pet):
	"""The key of the climate of IPCC (2006) Table 2.2 from the mean annual temperature MAT (degC), precipitation MAP
	and potential evapotranspiration PET (mm) of each pixel (arrays; None where any is missing): Vol. 4, Ch. 3, Annex
	3A.5 (Fig. 3A.5.2): tropical above 18 degC (the frost days are not known), warm temperate above 10, cold (cool)
	temperate above 0, boreal (also polar) below; moist where MAP:PET > 1. Table 2.2 has no polar row and its
	subtropical row has no criterion in the annex: neither is used."""
	mat, map_, pet = (np.asarray(a, dtype='float64') for a in (mat, map_, pet))
	moist = np.divide(map_, pet, out=np.full(mat.shape, np.nan), where=pet > 0) > 1
	wet = np.where(moist, 'moist', 'dry')
	zone = np.where(mat > 18, 'tropical', np.where(mat > 10, 'warm_temperate_' + wet,
	                np.where(mat > 0, 'cold_temperate_' + wet, 'boreal_' + wet)))
	bad = ~np.isfinite(mat) | ~np.isfinite(map_) | ~np.isfinite(pet) | (pet <= 0)
	return np.where(bad, None, zone)


def litter(table=IPCC2006):
	"""{climate key: (litter of forest in t C/ha, its name)}: the mean of broadleaf deciduous and needleleaf
	evergreen of Table 2.2."""
	return {r['key']: ((float(r['litter_broadleaf_deciduous']) + float(r['litter_needleleaf_evergreen'])) / 2,
	                   r['climate']) for r in _rows(table)}


def annual_kc(kc_months, eto_months):
	"""The annual Kc of each pixel: sum(Kc_m * ET0_m) / sum(ET0_m) over the months (arrays (12, ...)); NaN where a
	month has no Kc or ET0, or the ET0 of the year is 0."""
	kc, eto = np.asarray(kc_months, dtype='float64'), np.asarray(eto_months, dtype='float64')
	total = eto.sum(axis=0)
	return np.divide((kc * eto).sum(axis=0), total, out=np.full(total.shape, np.nan), where=total > 0)


def kc_out_of_range(kc_by_class):
	"""The texts of the classes whose annual Kc is outside KC_RANGE ({class: Kc})."""
	lo, hi = KC_RANGE
	def name(c):
		return f'WorldCover {c // CODE} in biome {c % CODE}' if c >= CODE else f'class {c}'
	return [f'{name(c)}: annual Kc {v:.2f} outside the range of FAO-56 ({lo}-{hi}): check its NDVI, height and ET0'
	        for c, v in sorted(kc_by_class.items()) if np.isfinite(v) and not lo <= v <= hi]
