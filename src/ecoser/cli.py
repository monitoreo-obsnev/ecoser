"""Command line of ecoser: ecoser check RECIPE | ecoser plan RECIPE | ecoser run RECIPE WORKSPACE | ecoser tables |
ecoser update. Everything it does works without AI."""

import argparse
import json
import sys

from . import __version__, fetch, recipe as recipes, tables


def main(argv=None):
	p = argparse.ArgumentParser(prog='ecoser', description='Ecosystem services with InVEST® models, fed by MonitorEO')
	p.add_argument('--version', action='version', version=__version__)
	sub = p.add_subparsers(dest='command', required=True)
	c = sub.add_parser('check', help='check a recipe and its tables, without Earth Engine')
	c.add_argument('recipe')
	pl = sub.add_parser('plan', help='the recipe of monitoreo that would download the Earth Engine inputs')
	pl.add_argument('recipe')
	r = sub.add_parser('run', help='download, prepare and run the model')
	r.add_argument('recipe')
	r.add_argument('workspace')
	r.add_argument('--no-update', action='store_true',
	               help='keep the installed monitoreo (by default ecoser installs its latest release before downloading)')
	sub.add_parser('tables', help='check the published tables against tablas.json')
	sub.add_parser('update', help='install the latest release of monitoreo')
	a = p.parse_args(argv)
	try:
		if a.command == 'check':
			out = problems(recipes.load(a.recipe))
			print('\n'.join(out) or 'OK')
			return 1 if out else 0
		if a.command == 'plan':
			print(json.dumps(fetch.monitoreo_recipe(recipes.load(a.recipe)), indent=1))
			return 0
		if a.command == 'run':
			from . import run
			out = run.run(a.recipe, a.workspace, update=not a.no_update)
			print(json.dumps(out, indent=1, default=str))
			return 0
		if a.command == 'tables':
			found = tables.verify()
			print('\n'.join(found) or 'OK')
			return 1 if found else 0
		if a.command == 'update':
			from . import update
			print(update.ensure_latest())
			return 0
	except (recipes.RecipeError, ValueError, FileNotFoundError, RuntimeError) as e:
		print(f'error: {e}', file=sys.stderr)
		return 2


def problems(r):
	"""The problems of the tables of the loaded recipe R (a list of texts; empty if none), without Earth Engine: what
	ecoser check prints, and the app shows."""
	from .models import MODELS
	out = []
	for name, spec in MODELS[r['model']].TABLES.items():
		t = r['tables'][name]
		if isinstance(t, dict):  # built by ecoser when it runs: check the tables it starts from
			out += [f'{name}: {x}' for x in _check_built(t)]
			continue
		out += [f'{name}: {x}' for x in tables.check(tables.read(tables.path_of(t)), spec['columns'])]
	return out


def _check_built(t):
	"""The problems of the tables behind a biophysical table that ecoser builds: the Kc and, for cn: 52ic, Table 2.3
	and the crosswalk, and that every class of the crosswalk has its Kc."""
	from . import cn52ic
	cols = ['lucode'] + [f'kc_{m}' for m in range(1, 13)]
	if t.get('kc') == 'fao56':  # the Kc of FAO-56 shipped with ecoser: check that every class has its method
		from . import kc as kcs
		import os
		import tempfile
		try:
			with tempfile.TemporaryDirectory() as d:
				rows = tables.read(kcs.class_table(os.path.join(d, 'k.csv'), cover_rows=True))
		except ValueError as e:
			return [f'kc: {e}']
	else:
		rows = tables.read(tables.path_of(t['kc']))
	out = [f'kc: {x}' for x in tables.check(rows, cols)]
	if t.get('cn') == '52ic' and not out:
		crosswalk = tables.path_of(t['crosswalk']) if t.get('crosswalk') else cn52ic.CROSSWALK
		try:
			p0, _ = cn52ic.p0(t.get('practice', 'mean'), crosswalk=crosswalk)
		except ValueError as e:
			return out + [str(e)]
		kc = {int(r['lucode']) for r in rows}
		missing = sorted({c for c, _ in p0} - kc)
		if missing:
			out.append(f'kc: no Kc for the classes of CORINE {missing} (needed only if they are in the area)')
	return out


if __name__ == '__main__':
	sys.exit(main())
