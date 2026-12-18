"""Parameter tables: the scientific product of ecoser. A table is a CSV in tablas/ (or a path) with the columns that
InVEST reads (see models.*.TABLES) and, on every row, where its values come from:

    source   reference of the values (author, year), with its DOI in doi when it has one
    doi      DOI of that reference (empty for reports without one)
    scope    where the values were made for or checked (e.g. "Andalucía", "global, IPCC Tier 1")

and, optionally, <column>_min and <column>_max: the range of a value for a Monte Carlo of the parameters (to come).

The tables published for everybody are listed in tablas/tablas.json with their SHA-256, as the models of
borreguil-detector (modelos.json): the app downloads those it lacks or that changed, and checks each one with its
hash. A table of the user (a path) is used as it is.
"""

import csv
import hashlib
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


def read(path):
	"""The rows of the CSV at PATH (a list of dictionaries)."""
	with open(path, newline='', encoding='utf-8') as f:
		return list(csv.DictReader(f))


def check(rows, columns):
	"""The problems of the table ROWS for the model columns COLUMNS (a list of texts; empty if none): missing
	columns, rows without a source, empty or non-numeric values (but crop_name and path), ranges that do not hold the
	value."""
	if not rows:
		return ['the table has no rows']
	out = [f'missing column {c!r}' for c in columns if c not in rows[0]]
	out += [f'missing column {c!r} (where the values come from)' for c in ('source', 'scope') if c not in rows[0]]
	if out:
		return out
	for i, row in enumerate(rows, 2):  # line 1 is the header
		if not row['source'].strip():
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


def for_invest(path, columns, out_path):
	"""Write to OUT_PATH the table at PATH with only the COLUMNS that InVEST reads (after check), and return
	OUT_PATH. Raises ValueError with the problems of the table."""
	rows = read(path)
	problems = check(rows, columns)
	if problems:
		raise ValueError(f'{os.path.basename(path)}: ' + '; '.join(problems))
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
