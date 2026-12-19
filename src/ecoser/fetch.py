"""Download of the inputs from Earth Engine with MonitorEO: the inputs of a recipe that are not local files become
the variables of a recipe of monitoreo (monitoreo.recipe), downloaded as aligned GeoTIFFs on one grid (the CRS and
pixel size of the recipe of ecoser) over its study area. ecoser has no Earth Engine code of its own: every download
goes through monitoreo, in its latest release (see update.py), so that the same computation gives the same values as
the other tools of MonitorEO.

Earth Engine computes with the project of the recipe (or EE_PROJECT) and, without one, with the shared account of
MonitorEO, as one of its tools (services.set_app('ecoser'), in monitoreo.services.APPS since the version that adds
it); a recipe of local files alone needs no Earth Engine.
"""

import os

from . import models

EE_KEYS = {'index', 'sensor', 'collection', 'ref', 'image', 'band', 'band_reducer', 'scale', 'offset', 'unit',
           'terrain', 'metric', 'temporal', 'interannual', 'season', 'quality', 'resample', 'aggregate',
           'exclude_landcover', 'where', 'categorical', 'period', 'above'}  # period: its own, e.g. for MODIS; above:
# the images at or above a number counted (monitoreo.variable, e.g. the days with rain)


# images of Earth Engine that cover part of the world: ID -> (rectangles (west, south, east, north in degrees), what
# to do elsewhere). The depth to bedrock of MonitorEO is the clip to three rectangles of Spain of the world file of
# ISRIC (monitoreo.bedrock).
BEDROCK = 'projects/ee-ugr-default-project/assets/monitoreo/depth_to_bedrock_soilgrids2017_es'
PARTIAL = {BEDROCK: (((-9.6, 35.9, 3.4, 43.9), (1.1, 38.6, 4.4, 40.1), (-18.2, 27.6, -13.3, 29.5)), (
	'the depth to bedrock of MonitorEO covers only Spain: the Iberian Peninsula, the Balearic and the Canary Islands (Shangguan et al. 2017, SoilGrids250m 2017, ODbL 1.0). '
	'Outside it: clip the world file of ISRIC (https://files.isric.org/soilgrids/former/2017-03-10/data/'
	'BDTICM_M_250m_ll.tif) to your area with python -m monitoreo.bedrock clip DIR --bbox W S E N and give it as '
	'your file (band in cm: ecoser needs mm, multiply it by 10), or, with an Earth Engine project of your own, '
	'upload it as an image of your project (python -m monitoreo.bedrock upload) and give its ID'))}


def coverage_warnings(recipe):
	"""The inputs of RECIPE from an image that does not cover its study area (PARTIAL): a list of texts. Only for an
	area that is a file, whose extent can be read."""
	out = []
	used = [(name, spec) for name, spec in ee_inputs(recipe).items() if spec.get('image') in PARTIAL]
	if not used:
		return out
	box = area_bounds(recipe.get('area'), recipe.get('layer'))
	for name, spec in used:
		boxes, what = PARTIAL[spec['image']]
		if box is None:
			continue
		if not any(box[0] >= w and box[1] >= s and box[2] <= e and box[3] <= n for w, s, e, n in boxes):
			out.append(f'input {name}: {what}')
	return out


def area_bounds(area, layer=None):
	"""(west, south, east, north) in degrees of the vector file AREA, or None if it is not a file or cannot be read."""
	if not isinstance(area, str) or not os.path.exists(area):
		return None
	try:
		from osgeo import ogr, osr
		ds = ogr.Open(area)
		lyr = ds.GetLayerByName(layer) if layer else ds.GetLayer(0)
		w, e, s, n = lyr.GetExtent()
		src = lyr.GetSpatialRef()
		if src is not None and not src.IsGeographic():
			dst = osr.SpatialReference()
			dst.ImportFromEPSG(4326)
			dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
			src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
			w, s, e, n = osr.CoordinateTransformation(src, dst).TransformBounds(w, s, e, n, 21)
		return w, s, e, n
	except Exception:  # noqa: BLE001 (any file GDAL cannot read: no warning, the run says what is wrong)
		return None


def ee_inputs(recipe):
	"""The inputs of RECIPE downloaded from Earth Engine (name -> spec), in the order of the recipe."""
	return {k: v for k, v in recipe['inputs'].items() if 'file' not in v}


def monitoreo_recipe(recipe):
	"""The recipe of monitoreo for the Earth Engine inputs of RECIPE (a dictionary for monitoreo.recipe.plan)."""
	variables = []
	for name, spec in ee_inputs(recipe).items():
		unknown = set(spec) - EE_KEYS
		if unknown:
			raise ValueError(f"input {name!r}: unknown keys {', '.join(sorted(unknown))}")
		if isinstance(spec.get('metric'), list):
			raise ValueError(f'input {name!r}: one metric per input, not a list')
		v = {'name': name, **spec}
		if 'index' in v:  # a categorical layer of the catalog (BIOME): monitoreo knows it, and refuses categorical
			v.pop('categorical', None)
		# categorical: true goes to monitoreo as it is: class codes never interpolated nor averaged, the majority class
		# (mode) on pixels bigger than those of the layer (monitoreo.variable.check_categorical, since v0.3.114)
		layers = _layers(recipe, name)
		if layers:
			# one variable per layer of the soil: the band of each one, its depths in BAND ({top}, {bottom} in cm)
			if '{top}' not in str(spec.get('band', '')):
				raise ValueError(f'input {name!r}: its band names the depth of each layer, e.g. val_{{top}}_{{bottom}}cm_mean')
			variables += [{**v, 'name': models.layer_name(name, t, b), 'band': spec['band'].format(top=t, bottom=b)}
			              for t, b in layers]
		elif _monthly(recipe, name):
			# twelve variables: the mean over the years of the period of each calendar month (its total in a year:
			# temporal annual over a season of one month, then the interannual mean), named NAME_m01 ... NAME_m12
			variables += [{**v, 'name': f'{name}_m{m:02d}', 'season': models.month_season(m)} for m in range(1, 13)]
		else:
			variables.append(v)
	out = {'crs': recipe['crs'], 'study': {'resolution': recipe['resolution'], 'buffer': 0, 'drive': False},
	       'variables': variables}
	for k in ('project', 'period', 'season'):
		if recipe.get(k):
			out[k] = recipe[k]
	return out


def connect(services, project=None):
	"""Connect monitoreo to Earth Engine as ecoser: with PROJECT, or EE_PROJECT, and without them with the shared account
	of MonitorEO. A monitoreo older than the one that knows ecoser (not in services.APPS) needs a project; init says so."""
	if 'ecoser' in services.APPS:
		services.set_app('ecoser')
	return services.init(project)


def download(recipe, folder, log=print):
	"""Download the Earth Engine inputs of RECIPE to FOLDER with monitoreo, and return {input: GeoTIFF}."""
	mr = monitoreo_recipe(recipe)
	if not mr['variables']:
		return {}
	from monitoreo import recipe as mrecipe, services
	connect(services, recipe.get('project'))
	plan = mrecipe.plan(mr, recipe['area'], recipe.get('layer'), warn=log)
	if len(plan.specs) != len(mr['variables']):
		raise ValueError('one file per input: give each input a single metric')
	res = mrecipe.run(plan, folder, log=log)
	if res.get('failed') or res.get('pending'):
		raise RuntimeError(f"monitoreo could not download every input: failed {res.get('failed')}, pending "
		                   f"{res.get('pending')}")
	files = [s['file'] for s in plan.specs]  # in the order of the variables
	return {v['name']: os.path.join(folder, f) for v, f in zip(mr['variables'], files)}


def _layers(recipe, name):
	m = models.MODELS.get(recipe.get('model'))
	return m.INPUTS.get(name, {}).get('layers') if m else None


def _monthly(recipe, name):
	m = models.MODELS.get(recipe.get('model'))
	return bool(m and m.INPUTS.get(name, {}).get('monthly'))
