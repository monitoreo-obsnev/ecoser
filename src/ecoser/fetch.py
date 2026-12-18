"""Download of the inputs from Earth Engine with MonitorEO: the inputs of a recipe that are not local files become
the variables of a recipe of monitoreo (monitoreo.recipe), downloaded as aligned GeoTIFFs on one grid (the CRS and
pixel size of the recipe of ecoser) over its study area. ecoser has no Earth Engine code of its own: every download
goes through monitoreo, in its latest release (see update.py), so that the same computation gives the same values as
the other tools of MonitorEO.

Earth Engine computes with the project of the recipe (or EE_PROJECT); a recipe of local files alone needs no Earth
Engine. The shared account of MonitorEO is only for the
tools of MonitorEO (monitoreo.services.APPS); ecoser can use it only if the team adds it there.
"""

import os

EE_KEYS = {'index', 'sensor', 'collection', 'ref', 'image', 'band', 'band_reducer', 'scale', 'offset', 'unit',
           'terrain', 'metric', 'temporal', 'interannual', 'season', 'quality', 'resample', 'aggregate',
           'exclude_landcover', 'where', 'categorical'}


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
		if 'categorical' in v:
			# until monitoreo exports categorical layers outside its catalog (phase F0), nearest without aggregation
			# is right only at the native pixel of the layer (10 m for WorldCover): at a coarser pixel Earth Engine
			# takes its pyramids, not the majority class
			v.pop('categorical')
			v.setdefault('resample', 'nearest')
			v.setdefault('aggregate', 'none')
		variables.append(v)
	out = {'crs': recipe['crs'], 'study': {'resolution': recipe['resolution'], 'buffer': 0, 'drive': False},
	       'variables': variables}
	for k in ('project', 'period', 'season'):
		if recipe.get(k):
			out[k] = recipe[k]
	return out


def download(recipe, folder, log=print):
	"""Download the Earth Engine inputs of RECIPE to FOLDER with monitoreo, and return {input: GeoTIFF}."""
	mr = monitoreo_recipe(recipe)
	if not mr['variables']:
		return {}
	from monitoreo import recipe as mrecipe, services
	services.init(recipe.get('project'))
	plan = mrecipe.plan(mr, recipe['area'], recipe.get('layer'), warn=log)
	if len(plan.specs) != len(mr['variables']):
		raise ValueError('one file per input: give each input a single metric')
	res = mrecipe.run(plan, folder, log=log)
	if res.get('failed') or res.get('pending'):
		raise RuntimeError(f"monitoreo could not download every input: failed {res.get('failed')}, pending "
		                   f"{res.get('pending')}")
	files = [s['file'] for s in plan.specs]  # in the order of the variables
	return {name: os.path.join(folder, f) for name, f in zip(ee_inputs(recipe), files)}
