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
           'exclude_landcover', 'where', 'categorical', 'period'}  # period: its own, e.g. for MODIS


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
		# categorical: true goes to monitoreo as it is: class codes never interpolated nor averaged, the majority class
		# (mode) on pixels bigger than those of the layer (monitoreo.variable.check_categorical, since v0.3.114)
		if _monthly(recipe, name):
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


def _monthly(recipe, name):
	m = models.MODELS.get(recipe.get('model'))
	return bool(m and m.INPUTS.get(name, {}).get('monthly'))
