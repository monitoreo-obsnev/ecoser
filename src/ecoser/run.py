"""Run a model of InVEST from a recipe of ecoser: fetch, prepare, check the tables, validate the args with InVEST and
execute it, keeping the datastack of the run (to repeat it) and the version of monitoreo and of natcap.invest."""

import importlib
import json
import os

from . import __version__, fetch, prep, recipe as recipes, tables
from . import models
from .models import MODELS


def prepare(r, folder, log=print):
	"""The prepared inputs of the recipe R in FOLDER: {input: path}. Downloads the Earth Engine inputs with
	monitoreo, and writes the categorical ones as integer codes."""
	m = MODELS[r['model']]
	paths = {k: v['file'] for k, v in r['inputs'].items() if 'file' in v}
	os.makedirs(folder, exist_ok=True)
	paths.update(fetch.download(r, os.path.join(folder, 'monitoreo'), log=log))
	for name, path in list(paths.items()):
		if m.INPUTS[models.base(name)].get('categorical') and _is_raster(path):
			paths[name] = prep.raster_codes(path, os.path.join(folder, f'{name}_codes.tif'))
	for name, path in list(paths.items()):
		if m.INPUTS.get(name, {}).get('kind') == 'vector':
			paths[name] = prep.vector_to_crs(path, r['crs'], os.path.join(folder, f'{name}.gpkg'))
	if isinstance(r['area'], str):
		outside = None
		for name, path in list(paths.items()):
			if _is_raster(path):
				paths[name], outside = prep.mask_outside(path, r['area'], os.path.join(folder, f'{name}_area.tif'),
				                                         r.get('layer'))
		if outside is not None:
			log(f'inputs masked to the study area ({outside:.1%} of the last grid is outside it)')
	else:
		log('the area is a region of MonitorEO: the inputs cover its rectangle, and the totals of InVEST include the '
		    'pixels around it')
	return paths


def _is_raster(path):
	return str(path).lower().endswith(('.tif', '.tiff'))


def invest_tables(r, folder, built=None, log=None):
	"""The tables of the recipe R checked and written with only the columns of InVEST in FOLDER: {table: path}.
	BUILT: the tables that ecoser derived (derive of the model), checked like the others. LOG gets the warnings of
	the tables without sources."""
	m = MODELS[r['model']]
	os.makedirs(folder, exist_ok=True)
	built = built or {}
	out = {k: v for k, v in built.items() if k not in m.TABLES}
	for name, spec in m.TABLES.items():
		if name in built:
			path = built[name]
		elif isinstance(r['tables'][name], dict):
			raise ValueError(f'table {name!r} is built by ecoser, but the model did not build it')
		else:
			path = tables.path_of(r['tables'][name])
		out[name] = path if spec.get('passthrough') else tables.for_invest(path, spec['columns'],
		                                                                   os.path.join(folder, f'{name}.csv'), log)
	return out


def check_codes(m, paths, tabs):
	"""Raise ValueError if a code of a land cover of PATHS (the inputs of the model M with land_cover, not its other
	categorical rasters, such as the biome or the hydrologic soil group) has no row lucode in a table TABS of M with
	that column: InVEST would fail late, or leave those pixels without a value."""
	lulcs = [paths[k] for k, s in m.INPUTS.items() if s.get('land_cover') and paths.get(k) and _is_raster(paths[k])]
	for name, spec in m.TABLES.items():
		if 'lucode' not in spec.get('columns', []) or spec.get('passthrough') or spec.get('partial') or name not in tabs:
			continue
		rows = tables.read(tabs[name])
		for lulc in lulcs:
			missing = tables.missing_codes(rows, tables.raster_codes(lulc))
			if missing:
				raise ValueError(f"{name}: the land cover {os.path.basename(lulc)} has the codes "
				                 f"{', '.join(map(str, missing[:20]))}{', ...' if len(missing) > 20 else ''} without a "
				                 'row lucode: add them to the table, or reclassify the land cover')


def run(recipe, workspace, update=True, log=print):
	"""Run RECIPE (a YAML path or a dictionary) in WORKSPACE, first installing the latest release of monitoreo if
	UPDATE (see update.py). Returns the file registry of InVEST."""
	r = recipes.load(recipe)
	before = _version('monitoreo')
	if update and fetch.ee_inputs(r):
		from . import update as updates
		updates.ensure_latest(log=log)
	elif fetch.ee_inputs(r):
		log(f'monitoreo {before}: not checked against its latest release (no update)')
	m = MODELS[r['model']]
	os.makedirs(workspace, exist_ok=True)
	said = []

	def keep(text):
		said.append(text)
		log(text)
	for w in fetch.coverage_warnings(r):  # an image that does not cover the area: its pixels outside have no data
		keep(f'warning: {w}')
	paths = prepare(r, os.path.join(workspace, 'inputs'), log)
	built = {}
	if hasattr(m, 'derive'):  # its warnings (warning: ...) go with the run, the rest to the log
		paths, built = m.derive(r, paths, os.path.join(workspace, 'inputs'),
		                        lambda t: keep(t) if str(t).startswith('warning: ') else log(t))
	from . import cli
	for w in cli.warnings(r, built_only=True):  # the Kc of the user behind a built table
		keep(f'warning: {w}')
	tabs = invest_tables(r, os.path.join(workspace, 'inputs'), built, keep)
	check_codes(m, paths, tabs)
	args = m.args(r, paths, tabs, workspace)
	model = importlib.import_module(m.MODULE)
	problems = model.validate(args)
	if problems:
		raise ValueError('InVEST: ' + '; '.join(f"{', '.join(keys)}: {msg}" for keys, msg in problems))
	with open(os.path.join(workspace, 'ecoser_run.json'), 'w', encoding='utf-8') as f:
		json.dump({'ecoser': __version__, 'monitoreo': _version('monitoreo'), 'monitoreo_before_update': before,
		           'natcap.invest': _version('natcap.invest'), 'model': r['model'], 'args': args,
		           'warnings': said}, f, indent=1,
		          default=str)
	return model.execute(args)


def _version(package):
	try:
		from importlib.metadata import version
		return version(package)
	except Exception:
		return None
