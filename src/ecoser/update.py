"""ecoser always downloads with the latest release of monitoreo: this module compares the installed version of the
package with that of the latest release on GitHub and, when asked, installs it (pip, from the tag). The tag of a release
is the version of the QGIS plugin (v0.3.112), not that of the package (0.3.122), so the version of the package comes
from the pyproject.toml of the tag. run.run calls it before every download (the app too, through run.run); without a
connection it keeps the installed version."""

import json
import re
import subprocess
import sys
import urllib.request

RELEASES = 'https://api.github.com/repos/monitoreo-obsnev/monitoreo/releases/latest'
PYPROJECT = 'https://raw.githubusercontent.com/monitoreo-obsnev/monitoreo/{tag}/pyproject.toml'
REPO = 'https://github.com/monitoreo-obsnev/monitoreo'


def parse(v):
	"""A version ('v0.3.111', '0.3.118.dev0', '0.3.118+g1234') as a comparable packaging Version."""
	from packaging.version import Version
	return Version(str(v).strip().lstrip('v'))


def package_version(pyproject):
	"""The version of the package in the text of a pyproject.toml, or None."""
	m = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', pyproject, re.M)
	return m.group(1) if m else None


def latest(timeout=10):
	"""(tag, package version) of the latest release of monitoreo (e.g. ('v0.3.112', '0.3.122')), or (None, None)
	without a connection."""
	try:
		with urllib.request.urlopen(RELEASES, timeout=timeout) as r:
			tag = json.load(r)['tag_name']
		with urllib.request.urlopen(PYPROJECT.format(tag=tag), timeout=timeout) as r:
			return tag, package_version(r.read().decode('utf-8'))
	except Exception:
		return None, None


def installed():
	try:
		from importlib.metadata import version
		return version('monitoreo')
	except Exception:
		return None


def outdated(current, newest):
	"""True when NEWEST (the version of the package of the latest release) is newer than CURRENT (the installed one),
	or when monitoreo is not installed."""
	if newest is None:
		return False
	return current is None or parse(newest) > parse(current)


def ensure_latest(install=True, log=print):
	"""Install the latest release of monitoreo if the installed one is older. Returns the version in use."""
	current, (tag, newest) = installed(), latest()
	if not outdated(current, newest):
		return current
	log(f'monitoreo {current or "(none)"} -> {newest} ({tag})')
	if install:
		# the zip of the tag, not git+: an installed app has no git (macOS would ask for the developer tools)
		subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--upgrade',
		                f'monitoreo @ {REPO}/archive/refs/tags/{tag}.zip'], check=True)
	return newest
