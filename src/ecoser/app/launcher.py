"""The launcher of the desktop app of ecoser, as that of borreguil-detector: the app opens in a window of its own
(pywebview, with the web engine of the system: Edge WebView2 on Windows, WebKit on macOS, GTK or Qt on Linux), and the
Streamlit server runs in another process (this same program with --server), because pywebview and Streamlit both want
the main thread. Closing the window stops the server. If the window cannot open, the app opens in the browser.

At every start, before the server, it looks for a newer release of ecoser and installs it (updater.py); monitoreo is
brought to its latest release before every download (ecoser.update).

    ecoser-app                 the app in its window (python -m ecoser.app.launcher)
    ecoser-app --browser       the app in the browser
    ecoser-app --no-update     without looking for a new version of ecoser
    ecoser-app --selftest      check that everything the app needs is installed (the installers and the updater)
    ecoser-app --test-window   open the window, check that the app shows in it, and close it
    ecoser-app --server        (internal) the Streamlit server alone

The data of the user (projects, uploads, runs) go to ~/ecoser (ECOSER_DATA_DIR).
"""

import html
import importlib
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):  # the console of Windows is cp1252
	try:
		_stream.reconfigure(encoding='utf-8', errors='replace')
	except Exception:  # noqa: BLE001
		pass

TITLE = 'ecoser: ecosystem services'
HERE = Path(__file__).resolve().parent
APP = HERE / 'main.py'
SAFARI_MIN = (16, 4)  # Streamlit uses JavaScript that the WebKit of Safari < 16.4 does not understand (blank window)
ENGINE_TEST = ("(function(){try{new Function('class A{static{}}');new RegExp('(?<=a)b');return true}"
               "catch(e){return false}})()")
MODULES = ('numpy', 'yaml', 'packaging', 'osgeo.gdal', 'osgeo.ogr', 'osgeo.osr', 'ee', 'monitoreo', 'streamlit',
           'natcap.invest', 'natcap.invest.carbon', 'natcap.invest.annual_water_yield',
           'natcap.invest.seasonal_water_yield', 'natcap.invest.crop_production_percentile')


def data_dir():
	from .projects import data_dir as d
	return d()


def free_port(preferred=8601):
	for port in range(preferred, preferred + 10):
		with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
			if s.connect_ex(('127.0.0.1', port)) != 0:
				return port
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
		s.bind(('127.0.0.1', 0))
		return int(s.getsockname()[1])


def selftest(window=True):
	"""Check that everything the app needs is installed and works. Returns 0 if so. The server answers 200 even if the
	script of the app fails, so this is what tells a working installation from a broken one."""
	failed = []

	def check(what, fn):
		try:
			fn()
			print(f'  OK      {what}', flush=True)
		except Exception as e:  # noqa: BLE001
			print(f'  FAILED  {what}: {type(e).__name__}: {e}', flush=True)
			failed.append(what)
	print('Self-test of ecoser')
	print('-' * 50)
	for m in MODULES:
		check(f'import {m}', lambda m=m: importlib.import_module(m))
	if window:
		check('import webview (the window of the app)', lambda: importlib.import_module('webview'))

	def proj():
		from osgeo import osr
		s = osr.SpatialReference()
		if s.ImportFromEPSG(25830) != 0:
			raise RuntimeError('PROJ cannot read EPSG:25830 (PROJ_DATA)')
	check('PROJ and its database', proj)

	def gtiff():
		import tempfile
		import numpy as np
		from osgeo import gdal
		from . import results
		with tempfile.TemporaryDirectory() as d:
			p = os.path.join(d, 't.tif')
			ds = gdal.GetDriverByName('GTiff').Create(p, 4, 3, 1, gdal.GDT_Float32)
			ds.SetGeoTransform((500000, 100, 0, 4100000, 0, -100))
			ds.GetRasterBand(1).WriteArray(np.arange(12, dtype='float32').reshape(3, 4))
			ds.GetRasterBand(1).SetNoDataValue(0)
			ds = None
			s = results.summary(p)
			if s['pixels'] != 11 or s['sum'] != 66:
				raise RuntimeError(f'a GeoTIFF does not read back as written: {s}')
			img, _ = results.preview(p)
			if img.shape[2] != 4 or img.shape[0] * 4 != img.shape[1] * 3 or img[0, 0, 3] != 0:
				raise RuntimeError('the preview of a raster is wrong')
	check('GeoTIFF write, read and preview', gtiff)

	def recipes():
		from .. import recipe
		from .projects import templates
		if not templates():
			raise RuntimeError('no example recipes')
		for p in templates().values():
			recipe.load(str(p))
	check('example recipes', recipes)

	def tables():
		from .. import tables as t
		problems = t.verify()
		if problems:
			raise RuntimeError('; '.join(problems))
		from .. import kc
		import tempfile
		with tempfile.TemporaryDirectory() as d:
			kc.class_table(os.path.join(d, 'k.csv'), cover_rows=True)
	check('parameter tables and the Kc of FAO-56', tables)

	def script():
		for name in ('main.py', 'projects.py', 'results.py', 'job.py', 'updater.py', 'sources.py', 'launcher.py'):
			compile((HERE / name).read_text(encoding='utf-8'), str(HERE / name), 'exec')
	check('scripts of the app', script)
	print('-' * 50)
	if failed:
		print(f'RESULT: {len(failed)} FAILED -> ' + '; '.join(failed))
		return 1
	print('RESULT: OK, ecoser is complete.')
	return 0


def run_server(port):
	"""The Streamlit server of the app in this process, until it is closed."""
	flags = {'global_developmentMode': False, 'server_address': 'localhost', 'server_port': port,
	         'server_headless': True, 'server_fileWatcherType': 'none', 'server_maxUploadSize': 2000,
	         'browser_gatherUsageStats': False, 'client_toolbarMode': 'minimal', 'theme_base': 'light', 'theme_primaryColor': '#2E7D5B'}
	from streamlit import config
	from streamlit.web import bootstrap
	config._main_script_path = str(APP)
	bootstrap.load_config_options(flag_options=flags)
	bootstrap.run(str(APP), False, [], flags)


def start_server(port):
	cmd = [sys.executable, '-m', 'ecoser.app.launcher', '--server', '--no-update']
	return subprocess.Popen(cmd, env=dict(os.environ, ECOSER_PORT=str(port)))


def wait_server(port, child, timeout=180):
	url = f'http://localhost:{port}/_stcore/health'
	end = time.time() + timeout
	while time.time() < end:
		if child.poll() is not None:
			return False
		try:
			with urllib.request.urlopen(url, timeout=3) as r:
				if r.status == 200:
					return True
		except Exception:  # noqa: BLE001
			pass
		time.sleep(0.4)
	return False


def stop_server(child):
	if child is None or child.poll() is not None:
		return
	child.terminate()
	try:
		child.wait(timeout=10)
	except Exception:  # noqa: BLE001
		child.kill()


def update(say=print):
	"""Look for a newer release of ecoser and install it (updater.py). Never stops the start."""
	from . import updater
	try:
		say('Looking for a new version of ecoser...')
		state = updater.check()
		if state['state'] == 'available':
			say(f"Installing ecoser {state['tag']}...")
			state = updater.install_release(state, log=print)
		text = updater.message(state)
		if text:
			print(text, flush=True)
		return state
	except Exception as e:  # noqa: BLE001
		print(f'(the update failed: {type(e).__name__}: {e})', flush=True)
		return {'state': 'offline'}


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>
html,body{{height:100%;margin:0}} body{{display:flex;align-items:center;justify-content:center;background:#F4F7F5;
color:#1F2A24;font-family:"Segoe UI",system-ui,-apple-system,sans-serif}} .box{{max-width:36em;padding:2em;
text-align:center}} h1{{color:#2E7D5B;font-size:1.6em;margin:0 0 .5em}} p{{line-height:1.5;margin:.4em 0}}
.spin{{width:2.2em;height:2.2em;margin:1.4em auto 0;border-radius:50%;border:.3em solid #D5E3DA;
border-top-color:#2E7D5B;animation:s 1s linear infinite}} @keyframes s{{to{{transform:rotate(360deg)}}}}
</style></head><body><div class="box">{body}</div></body></html>"""


def loading(text='Opening the app...'):
	return PAGE.format(title=TITLE, body='<h1>ecoser</h1><p>Ecosystem services fed by MonitorEO</p>'
	                   f'<p>{html.escape(text)}</p><p>The first time it may take a minute.</p><div class="spin"></div>')


def failed_page(output):
	where = f'in the file {html.escape(output)}' if output else 'in the console'
	return PAGE.format(title=TITLE, body='<h1>The app could not start</h1>'
	                   f'<p>Its server did not start: the reason is {where}.</p><p>Close this window and open the '
	                   'app again. If it happens again, report it at github.com/monitoreo-obsnev/ecoser/issues with '
	                   'the last lines of that text.</p>')


def old_safari_page(port):
	return PAGE.format(title=TITLE, body='<h1>This Mac needs an update</h1><p>The app needs the web engine of Safari '
	                   '16.4 or later, and this window cannot show it with the one of this Mac.</p><p>Update macOS in '
	                   '<b>System Settings, General, Software Update</b>, and open the app again. Meanwhile, with this '
	                   f'window open, the app works in Chrome or Firefox at <b>http://localhost:{int(port)}</b>.</p>')


def safari_version():
	"""The version of Safari of this Mac, e.g. (16, 2), or None (not a Mac, or unreadable)."""
	if sys.platform != 'darwin':
		return None
	try:
		import plistlib
		with open('/Applications/Safari.app/Contents/Info.plist', 'rb') as f:
			text = str(plistlib.load(f).get('CFBundleShortVersionString') or '')
		return tuple(int(x) for x in text.split('.')[:2])
	except Exception:  # noqa: BLE001
		return None


def window(port, out, test=False, look_for_updates=True):
	"""The app in its window. Returns 'ok', 'no_window' (pywebview could not open it), 'no_server' or 'not_shown'
	(--test-window)."""
	try:
		import webview
	except Exception as e:  # noqa: BLE001
		print(f'(no window: {type(e).__name__}: {e})', flush=True)
		return 'no_window', None
	state = {'child': None, 'result': 'ok', 'closed': False}

	def load(win):
		if look_for_updates:
			update(lambda text: (print(text, flush=True), win.load_html(loading(text))))
		if state['closed']:
			return
		state['child'] = start_server(port)
		if state['closed']:  # the window closed meanwhile: no server left behind
			stop_server(state['child'])
			return
		if not wait_server(port, state['child']):
			state['result'] = 'no_server'
			win.load_html(failed_page(os.environ.get('ECOSER_OUTPUT', '')))
			if test:
				win.destroy()
			return
		old = safari_version()
		if old and old < SAFARI_MIN:
			win.load_html(old_safari_page(port))
		else:
			win.load_url(f'http://localhost:{port}')
		if sys.platform == 'darwin':
			try:
				if win.evaluate_js(ENGINE_TEST) is False:
					win.load_html(old_safari_page(port))
			except Exception:  # noqa: BLE001
				pass
		if test:
			state['result'] = 'not_shown'
			end = time.time() + 150
			while time.time() < end:
				time.sleep(2)
				try:
					text = win.evaluate_js('document.body ? document.body.innerText : ""') or ''
				except Exception:  # noqa: BLE001
					text = ''
				if 'Ecosystem services' in text:
					state['result'] = 'ok'
					break
			win.destroy()

	webview.settings['ALLOW_DOWNLOADS'] = True
	webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True
	win = webview.create_window(TITLE, html=loading(), width=1400, height=900, min_size=(900, 600),
	                            background_color='#F4F7F5', maximized=not test, text_select=True, zoomable=True)
	try:
		webview.start(load, (win,), private_mode=False, storage_path=str(out / '.window'))
	except Exception as e:  # noqa: BLE001
		print(f'(the window could not open: {type(e).__name__}: {e})', flush=True)
		state['closed'] = True
		return 'no_window', state['child']
	state['closed'] = True
	stop_server(state['child'])
	return state['result'], None


def open_browser_when_ready(url, port, timeout=120):
	def wait():
		end = time.time() + timeout
		while time.time() < end:
			with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
				if s.connect_ex(('127.0.0.1', port)) == 0:
					webbrowser.open(url)
					return
			time.sleep(0.4)
	threading.Thread(target=wait, daemon=True).start()


def main(argv=None):
	argv = sys.argv[1:] if argv is None else argv
	if '--selftest' in argv:
		return selftest(window='--no-window' not in argv)
	out = data_dir()
	os.environ.setdefault('ECOSER_DATA_DIR', str(out))
	if sys.stdout is None:  # pythonw (the shortcut of Windows): the messages go to output.log in the data folder
		log = out / 'output.log'
		if '--server' not in argv and log.exists() and log.stat().st_size > 5e6:  # only the parent rotates it
			try:
				os.replace(log, out / 'output.log.old')
			except OSError:
				pass
		sys.stdout = sys.stderr = open(log, 'a', encoding='utf-8', buffering=1)
		os.environ.setdefault('ECOSER_OUTPUT', str(log))
	for k, v in (('STREAMLIT_SERVER_HEADLESS', 'true'), ('STREAMLIT_BROWSER_GATHER_USAGE_STATS', 'false')):
		os.environ.setdefault(k, v)
	if '--server' in argv:
		run_server(int(os.environ.get('ECOSER_PORT') or free_port()))
		return 0
	port = free_port()
	url = f'http://localhost:{port}'
	look = '--no-update' not in argv
	print('=' * 64)
	print('  ecoser: ecosystem services with InVEST(R) models, fed by MonitorEO')
	print(f'  Your projects and runs: {out}')
	print('=' * 64, flush=True)
	test = '--test-window' in argv
	if '--browser' not in argv:
		result, child = window(port, out, test=test, look_for_updates=look)
		if test:
			print(f'  Window test: {result}', flush=True)
			return 0 if result == 'ok' else 1
		if result != 'no_window':
			return 0
		print(f'  The window of the app could not open: the app opens in the browser at {url}', flush=True)
		if child is not None:
			open_browser_when_ready(url, port)
			try:
				child.wait()
			except KeyboardInterrupt:
				stop_server(child)
			return 0
	if look:
		update()
	print(f'  The app is at {url}. Close this console (or press Ctrl+C) to stop it.', flush=True)
	open_browser_when_ready(url, port)
	try:
		run_server(port)
	except KeyboardInterrupt:
		pass
	return 0


if __name__ == '__main__':
	import multiprocessing
	multiprocessing.freeze_support()
	sys.exit(main())
