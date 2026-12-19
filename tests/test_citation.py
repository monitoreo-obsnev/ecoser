"""CITATION.cff (GitHub) and .zenodo.json (Zenodo) say the same: title, authors with their ORCID, licence, keywords
and version."""
import json
import os

import yaml

import ecoser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
	with open(os.path.join(ROOT, 'CITATION.cff'), encoding='utf-8') as f:
		cff = yaml.safe_load(f)
	with open(os.path.join(ROOT, '.zenodo.json'), encoding='utf-8') as f:
		zen = json.load(f)
	return cff, zen


def test_same_metadata():
	cff, zen = _load()
	assert cff['title'] == zen['title']
	assert cff['license'] == zen['license']
	assert cff['keywords'] == zen['keywords']
	authors = [(f"{a['family-names']}, {a['given-names']}", a['orcid'].rsplit('/', 1)[-1]) for a in cff['authors']]
	assert authors == [(c['name'], c['orcid']) for c in zen['creators']]


def test_version():
	cff, _ = _load()
	assert cff['version'] == ecoser.__version__
