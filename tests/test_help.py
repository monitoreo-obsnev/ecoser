"""The help of the inputs, tables and parameters (ecoser.help): every one of each model has its text, and the wiki
page has a section, with the anchor of the app, for each."""

import os
import re

from ecoser import help as helps
from ecoser.models import MODELS


def test_every_field_has_its_help():
	missing = [(model, kind, name) for model, m in MODELS.items()
	           for kind, specs in (('input', m.INPUTS), ('table', m.TABLES), ('parameter', m.PARAMETERS))
	           for name in specs if not helps.text(model, kind, name)]
	assert missing == []
	known = {(model, kind, name) for model, m in MODELS.items()
	         for kind, specs in (('input', m.INPUTS), ('table', m.TABLES), ('parameter', m.PARAMETERS))
	         for name in specs}
	assert set(helps.TEXTS) <= known  # no text of a field that is gone


def test_wiki_page_and_anchors():
	page = helps.wiki_page()
	heads = re.findall(r'^### (.+)$', page, re.M)
	slugs = {re.sub(r'[^a-z0-9_ -]', '', h.lower()).replace(' ', '-') for h in heads}
	for model, kind, name in helps.TEXTS:
		assert helps.url(model, name).split('#')[1] in slugs
	assert helps.anchor('annual_water_yield', 'depth_to_root_rest_layer') == \
		'annual-water-yield-depth_to_root_rest_layer'
	assert 'unit `mm`' in page and 'InVEST: `precipitation_path`' in page


def test_the_wiki_page_in_the_repository_is_that_of_the_help():
	# wiki/ is published to the wiki by the workflow Wiki: the page there must be the one the help writes
	path = os.path.join(os.path.dirname(__file__), '..', 'wiki', f'{helps.PAGE}.md')
	with open(path, encoding='utf-8') as f:
		assert f.read() == helps.wiki_page(), 'run: python -c "from ecoser import help; print(help.wiki_page(), end=\'\')"' \
		                                      f' > wiki/{helps.PAGE}.md'
