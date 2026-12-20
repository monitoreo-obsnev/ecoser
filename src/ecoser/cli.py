"""Command line of ecoser: ecoser check RECIPE | ecoser plan RECIPE | ecoser run RECIPE WORKSPACE | ecoser tables |
ecoser update. Everything it does works without AI."""

import argparse
import json
import os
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
	im = sub.add_parser('import', help='a recipe from the parameters of InVEST Workbench (.invest.json)')
	im.add_argument('parameters')
	im.add_argument('recipe', help='the recipe to write (YAML); it must not exist')
	sub.add_parser('tables', help='check the published tables against tablas.json')
	sub.add_parser('update', help='install the latest release of monitoreo')
	a = p.parse_args(argv)
	try:
		if a.command == 'check':
			r = recipes.load(a.recipe)
			out = problems(r)
			for w in warnings(r) + fetch.coverage_warnings(r):
				print(f'warning: {w}', file=sys.stderr)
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
		if a.command == 'import':
			from . import invest_params
			if os.path.exists(a.recipe):
				raise ValueError(f'{a.recipe} exists: give a new file')
			model, args = invest_params.read(a.parameters)
			r, notes = invest_params.to_recipe(model, args, os.path.splitext(os.path.basename(a.recipe))[0])
			with open(a.recipe, 'w', encoding='utf-8') as f:
				f.write(invest_params.recipe_text(r, notes, os.path.basename(a.parameters)))
			for n in notes:
				print(f'note: {n}', file=sys.stderr)
			print(a.recipe)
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
			m = MODELS[r['model']]
			out += [f'{name}: {x}' for x in (m.check_built(t) if hasattr(m, 'check_built') else _check_built(t))]
			continue
		p = tables.path_of(t)
		rows = tables.read(p)
		out += [f'{name}: {x}' for x in tables.check(rows, spec['columns'], strict=tables.is_ecoser(p))]
		if 'lucode' in spec['columns'] and not spec.get('passthrough') and not spec.get('partial'):
			out += [f'{name}: {x}' for x in _codes(r, MODELS[r['model']], rows)]
	for name, spec in MODELS[r['model']].INPUTS.items():  # a local monthly input: a table month,path of rasters
		f = ((r.get('inputs') or {}).get(name) or {}).get('file')
		if spec.get('monthly') and f and str(f).lower().endswith('.csv') and os.path.exists(f):
			from .models.seasonal_water_yield import month_problems
			out += [f'input {name}: {x}' for x in month_problems(f)]
	return out


def _codes(r, m, rows):
	"""The codes of the local land cover rasters of the recipe R without a row lucode in ROWS (those of Earth Engine
	are checked when the run has them)."""
	out = []
	for k, spec in m.INPUTS.items():
		f = ((r.get('inputs') or {}).get(k) or {}).get('file')
		if not (spec.get('land_cover') and f and str(f).lower().endswith(('.tif', '.tiff')) and os.path.exists(f)):
			continue
		try:
			missing = tables.missing_codes(rows, tables.raster_codes(f))
		except Exception:  # noqa: BLE001 (a raster GDAL cannot read: the run says it)
			continue
		if missing:
			out.append(f"the land cover {os.path.basename(f)} has codes without a row lucode: "
			           f"{', '.join(map(str, missing[:20]))}")
	return out


def warnings(r, built_only=False):
	"""What the tables of the user of the loaded recipe R lack to say where their values come from (tables.warnings):
	they run, but their results cannot be traced to their values. A list of texts. BUILT_ONLY: only those of the
	tables a built table starts from (the Kc of the user), which the run does not read itself."""
	from .models import MODELS
	out = []
	for name, spec in MODELS[r['model']].TABLES.items():
		t = r['tables'].get(name)
		if isinstance(t, dict) and t.get('kc') and t['kc'] != 'fao56':
			name, t = f'{name}: kc', t['kc']
		elif not isinstance(t, str) or spec.get('passthrough') or built_only:
			continue
		try:
			info = {}
			rows = tables.read(tables.path_of(t), info)
			out += [f'{name}: {x}' for x in tables.warnings(rows) + tables.read_notes(info)]
		except (OSError, ValueError):
			pass  # problems says it
	return out


def _check_built(t):
	"""The problems of the tables behind a biophysical table that ecoser builds: the Kc and, for cn: 52ic, Table 2.3
	and the crosswalk, and that every class of the crosswalk has its Kc."""
	from . import cn52ic
	if t == {'from': 'maps'}:  # rain_events from the input rain_days: the model checks its inputs
		return []
	if not t.get('kc'):
		return []  # the model says what is missing (check)
	cols = ['lucode'] + [f'kc_{m}' for m in range(1, 13)]
	if t.get('kc') == 'fao56':  # the Kc of FAO-56 shipped with ecoser: check that every class has its method
		from . import kc as kcs
		import os
		import tempfile
		legend = tables.path_of(kcs.WORLDCOVER) if t.get('lulc') == 'worldcover' else None
		try:
			with tempfile.TemporaryDirectory() as d:
				rows = tables.read(kcs.class_table(os.path.join(d, 'k.csv'), classes_path=legend, cover_rows=True))
		except ValueError as e:
			return [f'kc: {e}']
	else:
		p = tables.path_of(t['kc'])
		rows = tables.read(p)
	out = [f'kc: {x}' for x in tables.check(rows, cols, strict=t.get('kc') != 'fao56' and tables.is_ecoser(p))]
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
