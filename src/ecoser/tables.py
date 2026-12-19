"""Parameter tables: the scientific product of ecoser. A table is a CSV in tablas/ (or a path) with the columns that
InVEST reads (see models.*.TABLES) and, on every row, where its values come from:

    source   reference of the values (author, year), with its DOI in doi when it has one
    doi      DOI of that reference (empty for reports without one)
    scope    where the values were made for or checked (e.g. "Andalucía", "global, IPCC Tier 1")

and, optionally, <column>_min and <column>_max: the range of a value for a Monte Carlo of the parameters (to come).

The tables of ecoser must have source and scope on every row (check with strict). A table of the user may come as
InVEST reads it, without them (e.g. one of a project of the InVEST Workbench): it runs, with a warning (warnings) that
its values have no source, which the run keeps in ecoser_run.json. Its columns are read as InVEST reads them: names
in any case (LULC_veg, Kc), separated by commas, semicolons or tabs, in UTF-8 (with or without the BOM of Excel) or
cp1252, with decimal commas when the separator is ';' (the Excel of Spain), and empty rows dropped. Every code of the
land cover must have its row lucode (missing_codes), which the run checks before InVEST. The tables of tablas/ are always checked with strict (is_ecoser).

The tables published for everybody are listed in tablas/tablas.json with their SHA-256, as the models of
borreguil-detector (modelos.json): the app downloads those it lacks or that changed, and checks each one with its
hash. A table of the user (a path) is used as it is.
"""

import csv
import hashlib
import io
import json
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), 'tablas')
REGISTRY = 'tablas.json'
META = ('source', 'doi', 'scope')


def path_of(name):
	"""The path of the table NAME: a file of tablas/ or a path."""
	if os.path.exists(name):
		return os.path.abspath(name)
	p = os.path.normpath(os.path.join(ROOT, name))
	if not os.path.exists(p):
		raise FileNotFoundError(f'no table {name!r} (neither a path nor a file of tablas/)')
	return p


ENCODINGS = ('utf-8-sig', 'cp1252')  # UTF-8 (with or without the BOM of Excel), else the Excel of Windows in Spanish
DECIMAL_COMMA = re.compile(r'^\s*-?\d+,\d+\s*$')


def read(path, info=None):
	"""The rows of the CSV at PATH (a list of dictionaries), with the names of the columns in lower case and without
	spaces around them, as InVEST reads them; separated by commas, semicolons or tabs (csv.Sniffer on its first lines,
	else the most frequent in its header); in UTF-8 or, failing that, cp1252 (the Excel of Windows); with ';' as
	separator, a decimal comma (10,5) is read as a point (10.5). INFO (a dictionary), if given, gets 'encoding',
	'delimiter' and 'decimal_comma' (whether some value had one), for a warning."""
	raw = open(path, 'rb').read()
	for encoding in ENCODINGS:
		try:
			text = raw.decode(encoding)
			break
		except UnicodeDecodeError:
			continue
	delimiter = _delimiter(text)
	out, comma = [], False
	for row in csv.DictReader(io.StringIO(text, newline=''), delimiter=delimiter):
		row = {(k or '').strip().lower(): (v if isinstance(v, str) else '') for k, v in row.items()}
		if delimiter == ';':
			for k, v in row.items():
				if DECIMAL_COMMA.match(v):
					row[k], comma = v.replace(',', '.'), True
		if any(v.strip() for v in row.values()):  # the empty rows (;;; of Excel) are dropped, as InVEST does
			out.append(row)
	if info is not None:
		info.update(encoding=encoding, delimiter=delimiter, decimal_comma=comma)
	return out


def _delimiter(text):
	"""The separator of the CSV TEXT: ',', ';' or tab."""
	sample = '\n'.join(text.splitlines()[:20])
	try:
		return csv.Sniffer().sniff(sample, delimiters=',;\t').delimiter
	except csv.Error:
		first = text.split('\n', 1)[0]
		return max((',', ';', '\t'), key=first.count)


def read_notes(info):
	"""Warnings of how a table was read (INFO of read): its encoding and its decimal comma."""
	out = []
	if info.get('encoding') == 'cp1252':
		out.append('read as cp1252 (Windows), not UTF-8: check its accents')
	if info.get('decimal_comma'):
		out.append("decimal commas read as points (separator ';')")
	return out


def missing_codes(rows, codes):
	"""The land cover CODES (integers of a raster) that have no row lucode in the table ROWS, sorted."""
	have = set()
	for row in rows:
		try:
			have.add(int(float((row.get('lucode') or '').strip())))
		except ValueError:
			pass
	return sorted(int(c) for c in set(codes) - have)


def raster_codes(path):
	"""The values of the raster PATH (its first band), without NoData."""
	import numpy as np
	from osgeo import gdal
	ds = gdal.Open(str(path))
	if ds is None:
		raise ValueError(f'cannot read the raster {path}')
	band = ds.GetRasterBand(1)
	a = band.ReadAsArray()
	nd = band.GetNoDataValue()
	vals = np.unique(a)
	return [int(v) for v in vals if nd is None or v != nd]


def is_ecoser(path):
	"""Whether PATH is a table of ecoser (of tablas/), which must say where every value comes from (check strict)."""
	root = os.path.realpath(ROOT)
	return os.path.realpath(path).startswith(root + os.sep)


def check(rows, columns, strict=False):
	"""The problems of the table ROWS for the model columns COLUMNS (a list of texts; empty if none): missing
	columns, empty or non-numeric values (but crop_name and path), ranges that do not hold the value; with STRICT (the
	tables of ecoser), also the columns source and scope and rows without a source, which for a table of the user are
	only warnings."""
	if not rows:
		return ['the table has no rows']
	out = [f'missing column {c!r}' for c in columns if c not in rows[0]]
	if strict:
		out += [f'missing column {c!r} (where the values come from)' for c in ('source', 'scope') if c not in rows[0]]
	if out:
		return out
	for i, row in enumerate(rows, 2):  # line 1 is the header
		if strict and not row['source'].strip():
			out.append(f'line {i}: no source')
		for c in columns:
			v = (row.get(c) or '').strip()
			if c in ('crop_name', 'path'):
				if not v:
					out.append(f'line {i}: empty {c}')
				continue
			try:
				x = float(v)
			except ValueError:
				out.append(f'line {i}: {c} is not a number ({v!r})')
				continue
			lo, hi = (row.get(f'{c}_{e}') for e in ('min', 'max'))
			if lo not in (None, '') and hi not in (None, ''):
				try:
					if not float(lo) <= x <= float(hi):
						out.append(f'line {i}: {c} = {x} is outside its range [{lo}, {hi}]')
				except ValueError:
					out.append(f'line {i}: the range of {c} is not numeric ({lo!r}, {hi!r})')
	if 'lucode' in columns:
		codes = [(row.get('lucode') or '').strip() for row in rows]
		bad = [c for c in codes if not re.fullmatch(r'-?\d+', c)]
		if bad:
			out.append(f"lucode must be whole numbers: {', '.join(bad[:5])}")
		dup = sorted({c for c in codes if codes.count(c) > 1})
		if dup:
			out.append(f"repeated lucode: {', '.join(dup[:5])}")
	return out


def warnings(rows):
	"""What a table of the user lacks to say where its values come from (a list of texts; empty if nothing): the
	columns source and scope, or a source on some rows. It runs, but its results cannot be traced to their values."""
	if not rows:
		return []
	missing = [c for c in ('source', 'scope') if c not in rows[0]]
	if 'source' in missing:
		return [f"no column {' nor '.join(missing)}: its values have no source (add the columns source, doi and scope: "
		        'where each row comes from and where it holds)']
	out = [f'no column scope: say where its values hold'] if missing else []
	lines = [str(i) for i, row in enumerate(rows, 2) if not (row.get('source') or '').strip()]
	if lines:
		out.append(f"no source on line{'s' if len(lines) > 1 else ''} {', '.join(lines[:10])}"
		           f"{', ...' if len(lines) > 10 else ''}")
	return out


def for_invest(path, columns, out_path, log=None):
	"""Write to OUT_PATH the table at PATH with only the COLUMNS that InVEST reads (after check), and return
	OUT_PATH. Raises ValueError with the problems of the table; LOG gets its warnings."""
	info = {}
	rows = read(path, info)
	problems = check(rows, columns, strict=is_ecoser(path))
	if problems:
		raise ValueError(f'{os.path.basename(path)}: ' + '; '.join(problems))
	for w in (warnings(rows) + read_notes(info)) if log else []:
		log(f'warning: {os.path.basename(path)}: {w}')
	with open(out_path, 'w', newline='', encoding='utf-8') as f:
		w = csv.DictWriter(f, columns)
		w.writeheader()
		for row in rows:
			w.writerow({c: row[c] for c in columns})
	return out_path


def sha256(path):
	h = hashlib.sha256()
	with open(path, 'rb') as f:
		for block in iter(lambda: f.read(1 << 16), b''):
			h.update(block)
	return h.hexdigest()


def registry(root=ROOT):
	"""The published tables: {'formato': 1, 'tablas': [{archivo, modelo, tabla, nombre, doi, sha256, bytes}]}."""
	p = os.path.join(root, REGISTRY)
	if not os.path.exists(p):
		return {'formato': 1, 'tablas': []}
	with open(p, encoding='utf-8') as f:
		return json.load(f)


def verify(root=ROOT):
	"""The published tables whose file is missing or whose SHA-256 does not match the registry (a list of texts)."""
	out = []
	for t in registry(root)['tablas']:
		p = os.path.join(root, t['archivo'])
		if not os.path.exists(p):
			out.append(f"{t['archivo']}: missing")
		elif sha256(p) != t['sha256']:
			out.append(f"{t['archivo']}: SHA-256 does not match tablas.json")
	return out
