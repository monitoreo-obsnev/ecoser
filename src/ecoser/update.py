"""ecoser always downloads with the latest release of monitoreo: this module compares the installed version with the
tag of the latest release on GitHub and, when asked, installs it (pip, from the tag). The app calls it at every start,
as the updater of borreguil-detector does with its own code; without a connection it keeps the installed version."""

import json
import subprocess
import sys
import urllib.request

RELEASES = 'https://api.github.com/repos/monitoreo-obsnev/monitoreo/releases/latest'
REPO = 'https://github.com/monitoreo-obsnev/monitoreo'


def parse(v):
	"""A version ('v0.3.111', '0.3.118.dev0', '0.3.118+g1234') as a comparable packaging Version."""
	from packaging.version import Version
	return Version(str(v).strip().lstrip('v'))


def latest(timeout=10):
	"""The tag of the latest release of monitoreo (e.g. 'v0.3.111'), or None without a connection."""
	try:
		with urllib.request.urlopen(RELEASES, timeout=timeout) as r:
			return json.load(r)['tag_name']
	except Exception:
		return None


def installed():
	try:
		from importlib.metadata import version
		return version('monitoreo')
	except Exception:
		return None


def outdated(current, newest):
	"""True when NEWEST (a tag) is newer than CURRENT (a version), or when monitoreo is not installed."""
	if newest is None:
		return False
	return current is None or parse(newest) > parse(current)


def ensure_latest(install=True, log=print):
	"""Install the latest release of monitoreo if the installed one is older. Returns the version in use."""
	current, newest = installed(), latest()
	if not outdated(current, newest):
		return current
	log(f'monitoreo {current or "(none)"} -> {newest}')
	if install:
		subprocess.run([sys.executable, '-m', 'pip', 'install', '--upgrade', f'monitoreo @ git+{REPO}@{newest}'],
		               check=True)
	return newest
