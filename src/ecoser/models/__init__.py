"""The InVEST models that ecoser prepares: what each input and table is, and how a recipe becomes the args of
natcap.invest.<model>.execute. The input ids and units are those of the MODEL_SPEC of natcap.invest 3.21."""

import calendar
import re

from . import annual_water_yield, carbon, crop_production, seasonal_water_yield

MODELS = {m.NAME: m for m in (annual_water_yield, carbon, crop_production, seasonal_water_yield)}
MONTH_SUFFIX = re.compile(r'_m(0[1-9]|1[0-2])$')
LAYER_SUFFIX = re.compile(r'_d\d+_\d+$')


def base(name):
	"""The input of the model of a prepared input: precipitation for precipitation_m01 (a month of a monthly input),
	wv0033 for wv0033_d0_5 (a layer of the soil, from 0 to 5 cm, of a layered input)."""
	return LAYER_SUFFIX.sub('', MONTH_SUFFIX.sub('', name))


def layer_name(name, top, bottom):
	"""The prepared input of the layer TOP-BOTTOM (cm) of the layered input NAME."""
	return f'{name}_d{top}_{bottom}'


def month_season(month):
	"""The season (MM-DD, MM-DD) of a calendar month for monitoreo: 02-29 is the 28th in common years."""
	return [f'{month:02d}-01', f'{month:02d}-{calendar.monthrange(2000, month)[1]:02d}']
