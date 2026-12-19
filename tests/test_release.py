"""The version of the package, of CITATION.cff and its notes in the README agree (.github/release.py)."""
import importlib.util
import os
import re

import ecoser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('release', os.path.join(ROOT, '.github', 'release.py'))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def test_versions_agree():
	assert release.version() == ecoser.__version__
	with open(os.path.join(ROOT, 'CITATION.cff'), encoding='utf-8') as f:
		assert re.search(r'^version: "([^"]+)"', f.read(), re.M).group(1) == ecoser.__version__


def test_notes_of_the_version():
	"""Both languages: the notes of the release (English) and the entry of Cambios (Spanish)."""
	assert release.notes()
	with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as f:
		assert f'### {ecoser.__version__} (' in f.read()


def test_notes_parser():
	readme = ('x\n\n**Changes.** Intro.\n\n*0.2.0 (2027-01-02)*\n\n- New A,\n  continued.\n- New B.\n\n'
	          '*0.1.0 (2026-12-19)*\n\n- Old.\n\n**How to cite.** y\n')
	assert release.notes('0.2.0', readme) == '- New A,\n  continued.\n- New B.'
	assert release.notes('0.1.0', readme) == '- Old.'
	assert release.notes('0.3.0', readme) is None
