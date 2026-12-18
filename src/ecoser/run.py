"""Run a model of InVEST from a recipe of ecoser: fetch, prepare, check the tables, validate the args with InVEST and
execute it, keeping the datastack of the run (to repeat it) and the version of monitoreo and of natcap.invest."""

import importlib
import json
import os

from . import __version__, fetch, prep, recipe as recipes, tables
from .models import MODELS


def prepare(r, folder, log=print):
	"""The prepared inputs of the recipe R in FOLDER: {input: path}. Downloads the Earth Engine inputs with
	monitoreo, and writes the categorical ones as integer codes."""
	m = MODELS[r['model']]
	paths = {k: v['file'] for k, v in r['inputs'].items() if 'file' in v}
	os.makedirs(folder, exist_ok=True)
	paths.update(fetch.download(r, os.path.join(folder, 'monitoreo'), log=log))
	for name, path in list(paths.items()):
		if m.INPUTS[name].get('categorical') and path.lower().endswith(('.tif', '.tiff')):
			paths[name] = prep.raster_codes(path, os.path.join(folder, f'{name}_codes.tif'))
	return paths


def invest_tables(r, folder):
	"""The tables of the recipe R checked and written with only the columns of InVEST in FOLDER: {table: path}."""
	m = MODELS[r['model']]
	os.makedirs(folder, exist_ok=True)
	out = {}
	for name, spec in m.TABLES.items():
		path = tables.path_of(r['tables'][name])
		out[name] = path if spec.get('passthrough') else tables.for_invest(path, spec['columns'],
		                                                                   os.path.join(folder, f'{name}.csv'))
	return out


def run(recipe, workspace, update=True, log=print):
	"""Run RECIPE (a YAML path or a dictionary) in WORKSPACE, first installing the latest release of monitoreo if
	UPDATE (see update.py). Returns the file registry of InVEST."""
	r = recipes.load(recipe)
	if update and fetch.ee_inputs(r):
		from . import update as updates
		updates.ensure_latest(log=log)
	m = MODELS[r['model']]
	os.makedirs(workspace, exist_ok=True)
	paths = prepare(r, os.path.join(workspace, 'inputs'), log)
	tabs = invest_tables(r, os.path.join(workspace, 'inputs'))
	args = m.args(r, paths, tabs, workspace)
	model = importlib.import_module(m.MODULE)
	problems = model.validate(args)
	if problems:
		raise ValueError('InVEST: ' + '; '.join(f"{', '.join(keys)}: {msg}" for keys, msg in problems))
	with open(os.path.join(workspace, 'ecoser_run.json'), 'w', encoding='utf-8') as f:
		json.dump({'ecoser': __version__, 'monitoreo': _version('monitoreo'), 'natcap.invest': _version('natcap.invest'),
		           'model': r['model'], 'args': args}, f, indent=1, default=str)
	return model.execute(args)


def _version(package):
	try:
		from importlib.metadata import version
		return version(package)
	except Exception:
		return None
