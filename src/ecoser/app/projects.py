"""Projects of the app: a folder of the user's data folder (~/ecoser/projects/NAME) with its recipe (recipe.yaml), the
files that the user uploads (files/) and its runs (runs/YYYYmmdd-HHMMSS/: the recipe as it ran, the workspace of
InVEST, the log and the status). A run is another process (job.py), so that the app stays responsive, a run can be
cancelled, and a crash of GDAL or InVEST does not close the app. One run at a time: the quota of Earth Engine of the
shared account belongs to everyone."""

import datetime as _dt
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import yaml

DATA_ENV = 'ECOSER_DATA_DIR'
SHARED_PROJECT = 'ee-ugr-default-project'  # the shared account of MonitorEO (its broker gives the credentials)
RECIPES = Path(__file__).resolve().parent.parent / 'recipes'
UPLOADS = ('.gpkg', '.geojson', '.json', '.tif', '.tiff', '.csv', '.yaml', '.yml', '.shp', '.shx', '.dbf', '.prj',
           '.cpg', '.qmd')
_PROCS = {}  # run folder -> Popen of the runs started by this server


def data_dir():
	"""The folder of the user's data (ECOSER_DATA_DIR, by default ~/ecoser), created if missing."""
	d = Path(os.environ.get(DATA_ENV) or Path.home() / 'ecoser')
	d.mkdir(parents=True, exist_ok=True)
	return d


def projects_dir():
	d = data_dir() / 'projects'
	d.mkdir(exist_ok=True)
	return d


def settings_path():
	return data_dir() / 'settings.json'


def settings():
	"""The settings of the app: {'account': 'shared' | 'own', 'project': Earth Engine project of the user}."""
	try:
		return {'account': 'shared', 'project': '', **json.loads(settings_path().read_text(encoding='utf-8'))}
	except (OSError, ValueError):
		return {'account': 'shared', 'project': ''}


def save_settings(s):
	settings_path().write_text(json.dumps(s, indent=1), encoding='utf-8')


def ee_project(s=None):
	"""The Earth Engine project of the runs: the user's own, or None for the shared account of MonitorEO."""
	s = s or settings()
	if s.get('account') != 'own':
		return None
	return (s.get('project') or '').strip() or None


def templates(pilots=True):
	"""The example recipes shipped with ecoser: {name: path}; without the pilots of Andalucía if not PILOTS."""
	# first those that run anywhere without files (global_*), then the pilots of Andalucía
	return {p.stem: p for p in sorted(RECIPES.glob('*.yaml'), key=lambda p: (is_pilot(p.stem), p.stem))
	        if pilots or not is_pilot(p.stem)}


def safe_name(name):
	"""NAME as the name of a folder: letters, digits, - and _, at most 60 characters. Raises ValueError if empty."""
	out = re.sub(r'[^A-Za-z0-9_-]+', '_', str(name).strip()).strip('_')[:60]
	if not out:
		raise ValueError('give the project a name (letters, digits, - or _)')
	return out


# short names of the models, for the automatic names of the projects (carbon_1, awy_2...)
SHORT = {'carbon': 'carbon', 'annual_water_yield': 'awy', 'seasonal_water_yield': 'swy', 'crop_production': 'crop'}


def is_pilot(template):
	"""Whether the example recipe TEMPLATE is a pilot of Andalucía, which needs local files of the user."""
	return not str(template).startswith('global_')


def template_label(template):
	"""What the example recipe TEMPLATE models, for the list of the app."""
	path = templates().get(template)
	model = (yaml.safe_load(path.read_text(encoding='utf-8')) or {}).get('model', '') if path else ''
	what = model.replace('_', ' ').capitalize() or template
	if is_pilot(template):
		return f'{what}: pilot of Andalucía, needs local files of yours ({template})'
	return f'{what}: anywhere, every input from Earth Engine ({template})'


def free_name(base):
	"""The first name BASE_1, BASE_2... that no project has."""
	base = safe_name(base)
	k = 1
	while (projects_dir() / f'{base}_{k}').exists():
		k += 1
	return f'{base}_{k}'


def _new_folder(name, model):
	"""The folder of a new project: NAME made safe, or an automatic name from MODEL when NAME is empty."""
	if name is None or not str(name).strip():
		return projects_dir() / free_name(SHORT.get(model, model or 'project'))
	folder = projects_dir() / safe_name(name)
	if folder.exists():
		raise ValueError(f'a project {folder.name!r} already exists')
	return folder


def create(name, template):
	"""A new project from the example recipe TEMPLATE (a name of templates()), called NAME, or, when NAME is empty or
	None, by its model and a number (carbon_1, awy_1...): the name can be changed later (rename). Returns its folder."""
	src = templates().get(template)
	if src is None:
		raise ValueError(f"no example recipe {template!r} (one of {', '.join(templates())})")
	text = src.read_text(encoding='utf-8')
	folder = _new_folder(name, (yaml.safe_load(text) or {}).get('model'))
	(folder / 'files').mkdir(parents=True)
	(folder / 'runs').mkdir()
	head = (f'# A project from the example recipe {template} of ecoser. Upload the local files of the recipe in the\n'
	        '# app (they go to files/) and write their paths as files/<name>.\n')
	(folder / 'recipe.yaml').write_text(head + text, encoding='utf-8')
	return folder


# Examples that run as they are: a recipe without files (global_*) over a small watershed of Sierra Nevada (Granada,
# Spain), the headwater basin 2090704140 of HydroBASINS level 9 (127 km²; Lehner & Grill 2013,
# https://doi.org/10.1002/hyp.9740, under the terms of use of HydroSHEDS, https://www.hydrosheds.org/terms-of-use),
# as monitoreo downloads it (areas.save_region), kept in examples/ so that making an example needs no Earth Engine.
EXAMPLES = {'carbon': 'global_carbon', 'annual_water_yield': 'global_awy', 'seasonal_water_yield': 'global_swy'}
EXAMPLE_AREA = Path(__file__).resolve().parent.parent / 'examples' / 'sierra_nevada_hybas_2090704140.geojson'
EXAMPLE_SOURCE = {'basin_id': [2090704140], 'upstream': True}


def create_example(model):
	"""A project of MODEL (one of EXAMPLES, or crop_production: _crop_example) that runs as it is: the recipe without files of the model, its study area the
	watershed of EXAMPLE_AREA, with the CRS and pixel that the step Study area and period suggests, and the period of
	the recipe. Named example_<model>_1, example_<model>_2... Returns its folder."""
	from . import study
	if model == 'crop_production':
		return _crop_example()
	if model not in EXAMPLES:
		raise ValueError(f"no example of {model!r} (one of {', '.join(EXAMPLES)}, crop_production)")
	folder = create(free_name('example_' + SHORT[model]), EXAMPLES[model])
	try:
		study._write_area(str(EXAMPLE_AREA), study.area_path(folder))
		made = study.summary(study.area_path(folder))
		crs, res = study.grid_for(made, yaml.safe_load(recipe_text(folder)) or {})
		study.apply_area(folder, EXAMPLE_SOURCE, crs, res, as_input=study.area_as_input(model, EXAMPLE_SOURCE))
	except Exception:
		shutil.rmtree(folder, ignore_errors=True)
		raise
	return folder


# the sample of Crop Production of InVEST (in its crop data, sample_user_data): a land cover of 30 m in Oregon, USA
# (NAD83 / UTM 10N) whose codes the table landcover_to_crop gives to barley, wheat and soybean, and three polygons
CROP_SAMPLE = ('landcover.tif', 'landcover_to_crop_table.csv', 'aggregate_shape.shp', 'aggregate_shape.shx',
               'aggregate_shape.dbf', 'aggregate_shape.prj')


def _crop_example():
	"""A project of Crop Production that runs as it is, without Earth Engine: the sample of InVEST (CROP_SAMPLE),
	copied to its files/, with the crop data of InVEST (cropdata, which must be downloaded first) as its tables."""
	from .. import invest_params
	from ..models import MODELS
	from . import cropdata
	sample, data = cropdata.sample_data(), cropdata.model_data()
	if sample is None or data is None:
		raise ValueError('download the crop data of InVEST first (page Recipe of a project of Crop Production, or the '
		                 'button of the page Projects)')
	folder = projects_dir() / free_name('example_crop')
	(folder / 'files').mkdir(parents=True)
	(folder / 'runs').mkdir()
	try:
		for f in CROP_SAMPLE:
			shutil.copy2(sample / f, folder / 'files' / f)
		files = folder / 'files'
		args = {'landcover_raster_path': str(files / 'landcover.tif'),
		        'landcover_to_crop_table_path': str(files / 'landcover_to_crop_table.csv'),
		        'aggregate_polygon_path': str(files / 'aggregate_shape.shp')}
		r, notes = invest_params.to_recipe('crop_production', args, folder.name)
		rel = lambda p: Path(p).relative_to(folder).as_posix()  # noqa: E731
		r['area'] = rel(r['area'])
		r['inputs'] = {k: {'file': rel(v['file'])} for k, v in r['inputs'].items()}
		r['tables'] = {'landcover_to_crop': rel(r['tables']['landcover_to_crop']),
		               **MODELS['crop_production'].crop_data_tables(str(data))}
		notes = ['the sample of Crop Production of InVEST (Oregon, USA): its land cover, its table landcover_to_crop '
		         '(barley, wheat, soybean) and its polygons; the yields and nutrients, the crop data of InVEST',
		         *[n for n in notes if not n.startswith('study area')]]
		text = invest_params.recipe_text(r, notes, 'x').split('\n', 1)[1]  # its notes, without the line of the import
		(folder / 'recipe.yaml').write_text('# An example of ecoser that runs as it is, without Earth Engine\n' + text,
		                                    encoding='utf-8')
	except Exception:
		shutil.rmtree(folder, ignore_errors=True)
		raise
	return folder


def create_from_invest(name, data, filename):
	"""A new project from a parameter set of InVEST Workbench (DATA: its bytes, FILENAME: its name), see
	invest_params, called NAME or, when NAME is empty, by its model and a number. Returns (folder, notes)."""
	from .. import invest_params
	try:
		text = data.decode('utf-8-sig')
	except UnicodeDecodeError:
		raise ValueError('not a parameter set of InVEST (.invest.json): it is not text')
	model, args = invest_params.read(text=text)
	folder = _new_folder(name, model)
	r, notes = invest_params.to_recipe(model, args, folder.name)
	(folder / 'files').mkdir(parents=True)
	(folder / 'runs').mkdir()
	(folder / 'recipe.yaml').write_text(invest_params.recipe_text(r, notes, Path(filename).name), encoding='utf-8')
	return folder, notes


def _running(folder):
	"""Whether a run of the project FOLDER is in progress."""
	return any(status(run).get('state') == 'running' for run in runs(folder))


def rename(folder, name):
	"""Give the project FOLDER the name NAME (made safe). The recipes of its runs, which have absolute paths, follow it.
	Returns the new folder. Raises ValueError if a project has that name, RuntimeError while one of its runs is
	running."""
	folder = Path(folder)
	new = projects_dir() / safe_name(name)
	if new == folder:
		return folder
	if new.exists():
		raise ValueError(f'a project {new.name!r} already exists')
	if _running(folder):
		raise RuntimeError('a run of the project is in progress: cancel it first, or wait for it to end')
	folder.rename(new)
	for run in runs(new):
		f = run / 'recipe.yaml'
		if f.exists():
			text = f.read_text(encoding='utf-8')
			old = str(folder) + os.sep
			if old in text:
				f.write_text(text.replace(old, str(new) + os.sep), encoding='utf-8')
	return new


def delete(folder):
	"""Delete the project FOLDER with its files and runs (they cannot be recovered). Raises RuntimeError while one of
	its runs is running."""
	folder = Path(folder)
	if folder.parent != projects_dir() or not (folder / 'recipe.yaml').exists():
		raise ValueError(f'{folder} is not a project')
	if _running(folder):
		raise RuntimeError('a run of the project is in progress: cancel it first, or wait for it to end')
	shutil.rmtree(folder)


def projects():
	"""The projects of the user: {name: folder}, sorted by name."""
	return {p.name: p for p in sorted(projects_dir().iterdir()) if (p / 'recipe.yaml').exists()}


def recipe_text(folder):
	return (Path(folder) / 'recipe.yaml').read_text(encoding='utf-8')


def save_recipe(folder, text):
	"""Save the text of the recipe of the project FOLDER, if it is YAML (raises ValueError otherwise)."""
	try:
		data = yaml.safe_load(text)
	except yaml.YAMLError as e:
		raise ValueError(f'the recipe is not valid YAML: {e}') from e
	if not isinstance(data, dict):
		raise ValueError('the recipe must be a mapping of keys (model, area, crs, inputs...)')
	(Path(folder) / 'recipe.yaml').write_text(text, encoding='utf-8')


def upload_name(filename):
	"""The path relative to the recipe (files/NAME) of an uploaded file FILENAME: its name made safe. Raises
	ValueError if it is not a file the recipes use, or its name has no letter or digit."""
	base = os.path.basename(str(filename).replace('\\', '/'))
	stem, ext = os.path.splitext(base)
	if ext.lower() not in UPLOADS:
		raise ValueError(f"{base}: not a file the recipes use ({', '.join(UPLOADS)})")
	try:
		name = safe_name(stem) + ext.lower()
	except ValueError:
		raise ValueError(f'{base}: give the file a name with letters (a-z) or digits')
	return f'files/{name}'


def save_upload(folder, filename, data):
	"""Save an uploaded file in files/ of the project FOLDER, with a safe name (upload_name). Returns its path
	relative to the recipe (files/NAME), to write in the recipe."""
	rel = upload_name(filename)
	(Path(folder) / 'files').mkdir(exist_ok=True)
	(Path(folder) / rel).write_bytes(data)
	return rel


def missing_files(folder, r):
	"""The local files of the recipe R (as yaml.safe_load gives it, paths relative to the project FOLDER) that do not
	exist: [(what, path)]."""
	out = []
	base = Path(folder)

	def exists(p):
		return (Path(p) if os.path.isabs(p) else base / p).exists()
	if isinstance(r.get('area'), str) and not exists(r['area']):
		out.append(('area', r['area']))
	for name, spec in (r.get('inputs') or {}).items():
		if isinstance(spec, dict) and 'file' in spec and not exists(spec['file']):
			out.append((f'input {name}', spec['file']))
	return out


def check(folder):
	"""Every problem of the recipe of the project FOLDER that can be seen without Earth Engine: the recipe
	(recipe.check), its local files and its tables (cli.problems). Returns (recipe or None, [problems])."""
	from .. import cli, recipe as recipes
	path = Path(folder) / 'recipe.yaml'
	try:
		raw = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
	except yaml.YAMLError as e:
		return None, [f'the recipe is not valid YAML: {e}']
	problems = [f'{what}: no file {p} (upload it, or correct its path)' for what, p in missing_files(folder, raw)]
	try:
		r = recipes.load(str(path))
	except recipes.RecipeError as e:
		return None, str(e).split('; ') + problems
	try:
		problems += cli.problems(r)
	except (ValueError, FileNotFoundError, KeyError) as e:
		problems.append(str(e))
	return r, problems


def runs(folder):
	"""The runs of the project FOLDER, newest first: [run folder]."""
	d = Path(folder) / 'runs'
	return sorted((p for p in d.iterdir() if p.is_dir()), reverse=True) if d.exists() else []


def status(run):
	"""The status of the run folder RUN: {'state': 'running' | 'done' | 'failed' | 'cancelled' | 'interrupted', ...}.
	A run that says running but whose process is gone (e.g. the computer restarted) is interrupted."""
	s = _read_status(run)
	if s.get('state') == 'running' and not _alive(run, s):
		s = _read_status(run)  # it may have just written its final status
		if s.get('state') == 'running':
			s = {**s, 'state': 'interrupted'}
	return s


def _read_status(run):
	try:
		return json.loads((Path(run) / 'status.json').read_text(encoding='utf-8'))
	except (OSError, ValueError):
		return {'state': 'interrupted'}


def _alive(run, s=None):
	"""Whether the process of the run RUN is alive: the one this app started, or the pid in its status (a run that
	goes on after the app was closed and opened again)."""
	p = _PROCS.get(str(Path(run)))
	if p is not None:
		return p.poll() is None
	pid = (s or _read_status(run)).get('pid')
	return bool(pid) and pid_alive(int(pid))


def pid_alive(pid):
	"""Whether the process PID exists (without signalling it: os.kill(pid, 0) would end it on Windows)."""
	if sys.platform == 'win32':
		import ctypes
		k = ctypes.windll.kernel32
		h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
		if not h:
			return False
		code = ctypes.c_ulong()
		ok = k.GetExitCodeProcess(h, ctypes.byref(code))
		k.CloseHandle(h)
		return bool(ok) and code.value == 259  # STILL_ACTIVE
	try:
		os.kill(pid, 0)
	except ProcessLookupError:
		return False
	except PermissionError:
		return True
	return True


def active():
	"""The run in progress, started by this app or by an earlier session of it, or None."""
	for run, p in list(_PROCS.items()):
		if p.poll() is not None:
			del _PROCS[run]
		elif status(run).get('state') == 'running':
			return Path(run)
	for folder in projects().values():
		for run in runs(folder)[:3]:
			if str(run) not in _PROCS and status(run).get('state') == 'running':
				return run
	return None


def wait(run, timeout=None):
	"""Wait for the process of RUN to end (its status may be final a moment before)."""
	p = _PROCS.get(str(Path(run)))
	if p is not None:
		p.wait(timeout=timeout)


def start(folder, project=None, update=True):
	"""Start a run of the recipe of the project FOLDER in another process (job.py), with the Earth Engine project
	PROJECT (None: the shared account of MonitorEO) and, if UPDATE, the latest release of monitoreo. The recipe of
	the run is written with absolute paths and its project in the run folder. Returns the run folder."""
	from .. import recipe as recipes
	if active() is not None:
		raise RuntimeError('a run is in progress: wait for it or cancel it (one run at a time)')
	r = recipes.load(str(Path(folder) / 'recipe.yaml'))
	if project:
		r['project'] = project
	else:
		r.pop('project', None)  # the shared account
	stamp = _dt.datetime.now().strftime('%Y%m%d-%H%M%S')
	run = Path(folder) / 'runs' / stamp
	k = 1
	while run.exists():  # two runs in the same second
		run = Path(folder) / 'runs' / f'{stamp}-{k}'
		k += 1
	run.mkdir(parents=True)
	with open(run / 'recipe.yaml', 'w', encoding='utf-8') as f:
		yaml.safe_dump(r, f, sort_keys=False, allow_unicode=True)
	cmd = [sys.executable, '-m', 'ecoser.app.job', str(run / 'recipe.yaml'), str(run / 'workspace')]
	if not update:
		cmd.append('--no-update')
	from .. import fetch
	ee = bool(fetch.ee_inputs(r))  # a recipe of local files alone does not use Earth Engine
	_write_status(run, {'state': 'running', 'started': _now(), 'earth_engine': ee,
	                    'project': (project or SHARED_PROJECT) if ee else None, 'shared_account': ee and not project})
	log = open(run / 'run.log', 'w', encoding='utf-8')
	kw = {}
	if sys.platform == 'win32':  # its own group, so that cancelling it does not reach the app
		kw['creationflags'] = subprocess.CREATE_NEW_PROCESS_GROUP
	else:
		kw['start_new_session'] = True
	env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8')
	if not project:
		env.pop('EE_PROJECT', None)  # the shared account, as the app says: not a project of the environment
	try:
		p = _PROCS[str(run)] = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=str(run), env=env,
		                                        **kw)
	finally:
		log.close()  # the child keeps its own handle
	_write_status(run, {**_read_status(run), 'pid': p.pid})
	return run


def cancel(run):
	"""Stop the run RUN and the processes it started, and mark it cancelled."""
	s = _read_status(run)
	p = _PROCS.get(str(Path(run)))
	pid = p.pid if p is not None else s.get('pid')
	if pid and _alive(run, s):
		try:
			if sys.platform == 'win32':  # the whole tree (pythonw has no console for CTRL_BREAK)
				subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, timeout=60)
			else:
				os.killpg(int(pid), signal.SIGTERM)
				end = _dt.datetime.now() + _dt.timedelta(seconds=20)
				while _alive(run, s) and _dt.datetime.now() < end:
					if p is not None:
						p.poll()
					time.sleep(0.2)
				if _alive(run, s):
					os.killpg(int(pid), signal.SIGKILL)
		except (OSError, subprocess.SubprocessError):
			pass
	if p is not None:
		try:
			p.wait(timeout=20)
		except subprocess.TimeoutExpired:
			pass
	_write_status(run, {**_read_status(run), 'state': 'cancelled', 'ended': _now()})


def log_tail(run, lines=200):
	"""The last LINES lines of the log of RUN."""
	try:
		with open(Path(run) / 'run.log', encoding='utf-8', errors='replace') as f:
			return ''.join(f.readlines()[-lines:])
	except OSError:
		return ''


def delete_run(run):
	if status(run).get('state') == 'running' or _alive(run):
		raise RuntimeError('the run is still running: cancel it first, or wait a moment')
	shutil.rmtree(run)


def _write_status(run, s):
	tmp = Path(run) / 'status.json.tmp'
	tmp.write_text(json.dumps(s, indent=1, default=str), encoding='utf-8')
	os.replace(tmp, Path(run) / 'status.json')


def _now():
	return _dt.datetime.now().isoformat(timespec='seconds')
