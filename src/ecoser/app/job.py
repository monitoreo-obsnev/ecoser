"""A run of the app, in its own process: python -m ecoser.app.job RECIPE WORKSPACE [--no-update]. The same run.run as
ecoser run, with the messages of ecoser, monitoreo and natcap.invest written to the standard output (the log of the
run) and the final status in status.json, next to the recipe."""

import json
import logging
import os
import sys
import time
import traceback


def main(argv=None):
	argv = sys.argv[1:] if argv is None else argv
	update = '--no-update' not in argv
	recipe, workspace = [a for a in argv if not a.startswith('--')][:2]
	status_path = os.path.join(os.path.dirname(os.path.abspath(recipe)), 'status.json')
	logging.basicConfig(level=logging.INFO, stream=sys.stdout, force=True,
	                    format='%(asctime)s %(name)s %(levelname)s %(message)s')
	import warnings
	warnings.filterwarnings('ignore', category=FutureWarning, module='osgeo')  # UseExceptions of GDAL 4
	for noisy in ('urllib3', 'googleapiclient', 'google', 'matplotlib'):
		logging.getLogger(noisy).setLevel(logging.WARNING)

	def log(message):
		print(f'{time.strftime("%Y-%m-%d %H:%M:%S")} ecoser {message}', flush=True)
	status = _read(status_path)
	try:
		from ecoser import run
		registry = run.run(recipe, workspace, update=update, log=log)
		status.update(state='done', outputs=registry)
		log('done')
		code = 0
	except BaseException as e:  # noqa: BLE001 (KeyboardInterrupt and SystemExit too: the status must say it)
		traceback.print_exc()
		cancelled = isinstance(e, KeyboardInterrupt)
		status.update(state='cancelled' if cancelled else 'failed', error=f'{type(e).__name__}: {e}')
		code = 1
	status['ended'] = time.strftime('%Y-%m-%dT%H:%M:%S')
	now = _read(status_path)
	if now.get('state') != 'cancelled':  # the app may have cancelled it meanwhile
		status['pid'] = now.get('pid', status.get('pid'))
		tmp = status_path + '.tmp'
		with open(tmp, 'w', encoding='utf-8') as f:
			json.dump(status, f, indent=1, default=str)
		os.replace(tmp, status_path)
	sys.stdout.flush()
	return code


def _read(path):
	try:
		with open(path, encoding='utf-8') as f:
			return json.load(f)
	except (OSError, ValueError):
		return {}


if __name__ == '__main__':
	sys.exit(main())
