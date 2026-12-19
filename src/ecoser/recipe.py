"""A recipe of ecoser: a YAML file (or a dictionary) with the model, the study area, the grid and the source of each
input of the model.

    model: annual_water_yield          # one of models.MODELS
    area: andalucia.gpkg               # a vector file or a region of MonitorEO, e.g. {wdpa_id: 389011}
    area_source: {wdpa_id: 389011}     # optional: where the area file came from (the app writes it), to repeat it
    project: my-project                # Earth Engine project (default: EE_PROJECT)
    crs: EPSG:25830                    # one CRS for every input: InVEST does not mix projections
    resolution: 100                    # pixel size in metres
    period: ['1991-01-01', '2020-12-31']
    inputs:                            # each input: an Earth Engine variable of MonitorEO or a local file
      precipitation: {collection: IDAHO_EPSCOR/TERRACLIMATE, band: pr, metric: sum, temporal: annual,
                      interannual: mean, unit: mm}
      lulc: {image: ESA/WorldCover/v200, band: Map, categorical: true}
      watersheds: {file: cuencas.gpkg}
    tables:                            # parameter tables (see tables.py): a file of tablas/ or a path
      biophysical: awy_biophysical_worldcover.csv
    parameters: {seasonality_constant: 5}

An input with `file` is a local file (relative to the recipe); any other is a variable of a recipe of MonitorEO
(monitoreo.variable: catalog, collection or image), downloaded by fetch.py on the grid of the recipe.
"""

import os

import yaml

from .models import MODELS

KEYS = {'model', 'area', 'area_source', 'layer', 'project', 'crs', 'resolution', 'period', 'season', 'inputs', 'tables',
        'parameters', 'validation', 'name'}


class RecipeError(ValueError):
	pass


def load(recipe):
	"""The recipe RECIPE (a path to a YAML file or a dictionary) checked, with the paths of its local files made
	absolute (relative to the folder of the YAML file). Raises RecipeError with every problem found."""
	base = None
	if not isinstance(recipe, dict):
		base = os.path.dirname(os.path.abspath(recipe))
		with open(recipe, encoding='utf-8') as f:
			recipe = yaml.safe_load(f) or {}
	r = dict(recipe)
	problems = check(r)
	if problems:
		raise RecipeError('; '.join(problems))
	if base:
		for spec in r['inputs'].values():
			if 'file' in spec and not os.path.isabs(spec['file']):
				spec['file'] = os.path.join(base, spec['file'])
		if isinstance(r['area'], str) and not os.path.isabs(r['area']):
			r['area'] = os.path.join(base, r['area'])
		r['tables'] = dict(r.get('tables') or {})
		for name, t in list(r['tables'].items()):  # a table next to the recipe wins over one of tablas/
			if isinstance(t, dict):  # a table built by ecoser: its own tables (kc, crosswalk) are files too
				t = r['tables'][name] = dict(t)
				for k, v in t.items():
					if (k in ('kc', 'crosswalk') and isinstance(v, str) and not os.path.isabs(v)
					        and os.path.exists(os.path.join(base, v))):
						t[k] = os.path.join(base, v)
			elif not os.path.isabs(t) and os.path.exists(os.path.join(base, t)):
				r['tables'][name] = os.path.join(base, t)
	return r


def check(r):
	"""The problems of the recipe R (a list of texts; empty if none)."""
	out = [f'unknown key {k!r}' for k in sorted(set(r) - KEYS)]
	model = r.get('model')
	if model not in MODELS:
		return out + [f"model must be one of {', '.join(MODELS)}, not {model!r}"]
	m = MODELS[model]
	for k in ('area', 'crs', 'resolution'):
		if r.get(k) in (None, ''):
			out.append(f'{k} is required')
	if str(r.get('crs', '')).lower() == 'auto':
		out.append('crs must be a projected CRS in metres (e.g. EPSG:25830), not auto: InVEST needs one CRS for '
		           'every input, and auto may change between areas')
	inputs = r.get('inputs') or {}
	if not isinstance(inputs, dict):
		return out + ['inputs must be a mapping of input -> source']
	for name in m.required_inputs(r.get('parameters') or {}):
		if name not in inputs:
			out.append(f'input {name!r} is required by {model}')
	for name, spec in inputs.items():
		if name not in m.INPUTS:
			out.append(f"unknown input {name!r} of {model} (one of {', '.join(m.INPUTS)})")
		elif not isinstance(spec, dict):
			out.append(f'input {name!r}: give a mapping (file: ... or an Earth Engine variable)')
		elif m.INPUTS[name].get('kind') == 'vector' and 'file' not in spec:
			out.append(f'input {name!r} is a vector: give file:')
		elif m.INPUTS[name].get('categorical') and 'file' not in spec and not spec.get('categorical'):
			out.append(f'input {name!r} holds class codes: add categorical: true (never interpolated nor averaged)')
		elif m.INPUTS[name].get('monthly') and 'file' not in spec:
			if spec.get('season'):
				out.append(f'input {name!r} is monthly: ecoser gives each month its season, so leave season out')
			if 'collection' in spec and m.INPUTS[name].get('unit') == 'mm' and (
			        spec.get('temporal') != 'annual' or spec.get('metric') != 'sum'
			        or spec.get('interannual', 'mean') != 'mean'):
				out.append(f'input {name!r} is the mean total of each month: give metric: sum, temporal: annual '
				           '(the total of the month in each year) and interannual: mean')
	if not r.get('period') and any(_needs_period(s) for s in inputs.values() if isinstance(s, dict)):
		out.append('period is required for the inputs from image collections')
	for name in m.required_tables(r.get('parameters') or {}):
		if name not in (r.get('tables') or {}):
			out.append(f'table {name!r} is required by {model}')
	for name, t in (r.get('tables') or {}).items():
		if isinstance(t, dict) and not hasattr(m, 'derive'):
			out.append(f'table {name!r}: {model} cannot build its tables, give a file')
		elif not isinstance(t, (str, dict)):
			out.append(f'table {name!r}: give a file of tablas/ or a path')
	if hasattr(m, 'check'):
		out += m.check(r)
	return out


def _needs_period(spec):
	return 'collection' in spec  # catalog variables may be fixed layers (ELEVATION): monitoreo checks those
