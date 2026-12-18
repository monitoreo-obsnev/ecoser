"""The InVEST models that ecoser prepares: what each input and table is, and how a recipe becomes the args of
natcap.invest.<model>.execute. The input ids and units are those of the MODEL_SPEC of natcap.invest 3.21."""

from . import annual_water_yield, carbon, crop_production

MODELS = {m.NAME: m for m in (annual_water_yield, carbon, crop_production)}
