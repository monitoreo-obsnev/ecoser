"""Releases of ecoser, read from the repository itself (used by the workflows Tests and Release).

    python .github/release.py version            the version of the package (pyproject.toml)
    python .github/release.py notes [VERSION]    the notes of a version: its entry under **Changes.** in the README
    python .github/release.py needs BASE         exit 1 if the branch changes what users get (src/, environment.yml,
                                                 installer/, the dependencies) but not the version, against BASE

Every change that users get is released: its pull request raises the version (pyproject.toml, ecoser.__version__,
CITATION.cff) and writes its entry in the changes of the README (ES and EN); once it is merged, the workflow Release
tags v<version> on main and publishes its release, which Zenodo archives with a DOI and the app installs.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER_PATHS = ('src/', 'environment.yml', 'installer/')


def version(text=None):
	if text is None:
		with open(os.path.join(ROOT, 'pyproject.toml'), encoding='utf-8') as f:
			text = f.read()
	return re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)


def notes(v=None, readme=None):
	"""The bullets of version v under **Changes.** (English part of the README), or None."""
	v = v or version()
	if readme is None:
		with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as f:
			readme = f.read()
	i = readme.find('**Changes.**')
	if i < 0:
		return None
	lines = readme[i:].splitlines()
	out, inside = [], False
	for line in lines[1:]:
		if re.match(r'^\*\d+\.\d+\.\d+[^*]*\*$', line.strip()):
			if inside:
				break
			inside = line.strip().startswith(f'*{v} ')
			continue
		if inside:
			if line.startswith('- ') or line.startswith('  ') or (not line.strip() and out):
				out.append(line)
			elif line.strip():
				break
	text = '\n'.join(out).strip()
	return text or None


def changed(base):
	files = subprocess.run(['git', 'diff', '--name-only', f'{base}...HEAD'], capture_output=True, text=True,
	                       check=True, cwd=ROOT).stdout.split()
	return [f for f in files if f.startswith(USER_PATHS)]


def needs(base):
	"""A message if the branch changes what users get without a new version, else None."""
	users = changed(base)
	if not users:
		return None
	old = subprocess.run(['git', 'show', f'{base}:pyproject.toml'], capture_output=True, text=True, check=True,
	                     cwd=ROOT).stdout
	from packaging.version import Version
	if Version(version()) > Version(version(old)):
		return None
	return (f'This pull request changes what users get ({", ".join(users[:5])}{" ..." if len(users) > 5 else ""}) '
	        f'but not the version ({version()}): raise it in pyproject.toml, src/ecoser/__init__.py and CITATION.cff, '
	        'and write its entry in the changes of the README (ES and EN).')


if __name__ == '__main__':
	cmd = sys.argv[1] if len(sys.argv) > 1 else ''
	if cmd == 'version':
		print(version())
	elif cmd == 'notes':
		n = notes(sys.argv[2] if len(sys.argv) > 2 else None)
		if not n:
			sys.exit(f'no notes for {sys.argv[2] if len(sys.argv) > 2 else version()} under **Changes.** in README.md')
		print(n)
	elif cmd == 'needs':
		m = needs(sys.argv[2])
		if m:
			sys.exit(m)
		print('ok')
	else:
		sys.exit(__doc__)
