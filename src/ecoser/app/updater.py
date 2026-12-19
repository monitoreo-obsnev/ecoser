"""The updater of the code of ecoser (the app and its package), as the updater of borreguil-detector: at every start the
app looks for the latest release of ecoser on GitHub and, if it is newer than the installed one, installs it with pip
from its tag (without its dependencies), checks it with the self-test of the app in another process, and goes back to
the version it had if the check fails. Without a connection it keeps the installed version.

A release whose environment.yml differs from the one the installer used (new libraries or versions) needs the
installer again: the updater says so and keeps the installed version. A copy installed from a folder (pip install -e,
the developers) is never updated. monitoreo is updated separately, before every download (ecoser.update).

Publishing a new version of the app is a release of ecoser: the version of pyproject.toml and of __init__.py, and a tag
v<version> on main.
"""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = 'monitoreo-obsnev/ecoser'
RELEASES = f'https://api.github.com/repos/{REPO}/releases/latest'
RAW = f'https://raw.githubusercontent.com/{REPO}/{{ref}}/environment.yml'
ARCHIVE = f'ecoser @ https://github.com/{REPO}/archive/{{ref}}.zip'  # a zip, not git+: no git needed
ENV_COPY = '.ecoser-environment.yml'  # written by the installers in the environment: the list it was made with
REF_COPY = '.ecoser-ref'  # the tag, branch or commit of ecoser installed by the installers or the updater
FAILED = '.ecoser-failed'  # the tags that did not pass the self-test here: not tried again


def parse(v):
	from packaging.version import Version
	return Version(str(v).strip().lstrip('v'))


def installed_ref(prefix=sys.prefix):
	"""The tag, branch or commit of ecoser that the installer or the updater installed, or None."""
	try:
		return (Path(prefix) / REF_COPY).read_text(encoding='utf-8').strip() or None
	except OSError:
		return None


def installed():
	"""{'version', 'commit', 'editable', 'ref'} of the installed ecoser (commit: of a pip install from git; ref: what
	the installer or the updater installed)."""
	from importlib import metadata
	try:
		dist = metadata.distribution('ecoser')
	except metadata.PackageNotFoundError:
		return {'version': None, 'commit': None, 'editable': True}  # run from the source folder
	try:
		direct = json.loads(dist.read_text('direct_url.json') or '{}')
	except ValueError:
		direct = {}
	return {'version': dist.version, 'commit': (direct.get('vcs_info') or {}).get('commit_id'),
	        'editable': bool((direct.get('dir_info') or {}).get('editable')), 'ref': installed_ref()}


def environment_lines(text):
	"""The lines of an environment.yml that matter (without comments nor blank lines), to compare two of them."""
	out = []
	for line in (text or '').splitlines():
		line = re.sub(r'\s+#.*$', '', line).rstrip()
		# the pin of monitoreo does not count: ecoser installs its latest release before downloading (update.py)
		if line.strip() and not line.lstrip().startswith('#') and 'monitoreo @' not in line:
			out.append(line)
	return out


def recorded_environment(prefix=sys.prefix):
	"""The environment.yml with which the installer made this environment, or None (not made by an installer)."""
	try:
		return (Path(prefix) / ENV_COPY).read_text(encoding='utf-8')
	except OSError:
		return None


def latest(timeout=10):
	"""(tag, environment.yml of the tag) of the latest release of ecoser, or (None, None) without a connection or a
	release."""
	try:
		with urllib.request.urlopen(RELEASES, timeout=timeout) as r:
			tag = json.load(r)['tag_name']
		with urllib.request.urlopen(RAW.format(ref=tag), timeout=timeout) as r:
			return tag, r.read().decode('utf-8')
	except Exception:  # noqa: BLE001
		return None, None


def check(timeout=10, current=None, newest=None, recorded=None):
	"""What to do with the code of ecoser: {'state': ..., 'tag', 'version'} with state
	'development' (installed from a folder: never updated), 'offline' (no connection or no release yet), 'current',
	'failed_before' (the release failed its self-test here before), 'needs_installer' (the release needs other
	libraries) or 'available' (install_release can install it). The tag of a release is v<version of the package>."""
	current = current or installed()
	if current['editable'] or current['version'] is None:
		return {'state': 'development', 'version': current['version']}
	tag, env = newest if newest is not None else latest(timeout)
	if tag is None:
		return {'state': 'offline', 'version': current['version']}
	if parse(tag) <= parse(current['version']):
		return {'state': 'current', 'version': current['version'], 'tag': tag}
	if tag in failed_tags():
		return {'state': 'failed_before', 'version': current['version'], 'tag': tag}
	recorded = recorded_environment() if recorded is None else recorded
	if recorded is not None and environment_lines(recorded) != environment_lines(env):
		return {'state': 'needs_installer', 'version': current['version'], 'tag': tag}
	return {'state': 'available', 'version': current['version'], 'tag': tag}


def _pip(ref, log):
	cmd = [sys.executable, '-m', 'pip', 'install', '--no-deps', '--force-reinstall', '--quiet', ARCHIVE.format(ref=ref)]
	log(' '.join(cmd))
	return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)


def selftest():
	"""The self-test of the app in another process (the code just installed): (ok, its last lines)."""
	r = subprocess.run([sys.executable, '-m', 'ecoser.app.launcher', '--selftest'], capture_output=True, text=True,
	                   encoding='utf-8', errors='replace', timeout=900)
	return r.returncode == 0, ((r.stdout or '') + (r.stderr or ''))[-2000:]


def install_release(state, log=print):
	"""Install the release of STATE (check() == 'available'), check it, and go back to the installed version if the
	check fails. Returns the state: 'updated', 'failed_check' (went back) or 'failed_install'."""
	before = installed()
	tag = state['tag']
	log(f'Installing ecoser {tag}...')
	r = _pip(tag, log)
	if r.returncode != 0:
		log(r.stdout[-1500:] + r.stderr[-1500:])
		return {**state, 'state': 'failed_install'}
	ok, text = selftest()
	if ok:
		_write_ref(tag)
		return {**state, 'state': 'updated'}
	log(f'The self-test of ecoser {tag} failed:\n{text}')
	_remember_failed(tag)
	# back to the version that was installed: its tag, or the commit or ref it came from (never a moving branch
	# when there is a tag)
	ref = before.get('ref')
	back = ref if ref and ref != 'main' else before.get('commit') or f"v{before['version']}"
	log(f'Going back to {back}...')
	r = _pip(back, log)
	if r.returncode != 0 or not selftest()[0]:
		return {**state, 'state': 'failed_rollback', 'back': back}
	return {**state, 'state': 'failed_check'}


def failed_tags(prefix=sys.prefix):
	try:
		return set((Path(prefix) / FAILED).read_text(encoding='utf-8').split())
	except OSError:
		return set()


def _remember_failed(tag, prefix=sys.prefix):
	try:
		with open(Path(prefix) / FAILED, 'a', encoding='utf-8') as f:
			f.write(tag + '\n')
	except OSError:
		pass


def _write_ref(ref, prefix=sys.prefix):
	try:
		(Path(prefix) / REF_COPY).write_text(ref, encoding='utf-8')
	except OSError:
		pass


def message(state):
	"""A sentence for the user about STATE, or '' when there is nothing to say."""
	s, tag = state.get('state'), state.get('tag')
	return {
		'updated': f'ecoser updated to {tag}.',
		'needs_installer': f'ecoser {tag} needs new libraries: run the installer again to have it (your projects are '
		                   'kept). Meanwhile the app goes on with the installed version.',
		'failed_check': f'ecoser {tag} did not pass its self-test: the app goes on with the installed version.',
		'failed_install': f'ecoser {tag} could not be installed: the app goes on with the installed version.',
		'failed_rollback': f'ecoser {tag} did not pass its self-test, and the version before could not be installed '
		                   'again: run the installer again.',
	}.get(s, '')
