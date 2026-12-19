# Tablas de parámetros / Parameter tables

Cada tabla es un CSV con las columnas que lee InVEST y, en cada fila, `source`, `doi` y `scope`: de dónde salen los
valores y para dónde valen. Opcionalmente, `<columna>_min` y `<columna>_max`: el rango de cada valor para el Monte
Carlo. Las plantillas `*_plantilla.csv` solo tienen la cabecera: **no hay valores por defecto sin fuente**. Las tablas
publicadas se listan en `tablas.json` con su SHA-256 (`ecoser tables` lo comprueba).

Each table is a CSV with the columns that InVEST reads and, on every row, `source`, `doi` and `scope`: where the values
come from and where they hold. Optionally, `<column>_min` and `<column>_max`: the range of each value for the Monte
Carlo. The templates `*_plantilla.csv` have only the header: **there are no default values without a source**. The
published tables are listed in `tablas.json` with their SHA-256 (`ecoser tables` checks them).

| Plantilla | Modelo | Fuentes previstas |
|---|---|---|
| `awy_biophysical_plantilla.csv` | Annual Water Yield | Kc medio anual (FAO-56, Allen et al. 1998); profundidad de raíz por bioma (Schenk & Jackson 2002, https://doi.org/10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2) |
| `carbon_pools_plantilla.csv` | Carbon | ESA CCI Biomass (Santoro et al. 2021, https://doi.org/10.5194/essd-13-3927-2021) por estrato; raíz:tallo IPCC 2019; SoilGrids 2.0 `ocs` (Poggio et al. 2021, https://doi.org/10.5194/soil-7-217-2021) |
| `swy_biophysical_plantilla.csv` | Seasonal Water Yield | CN por grupo hidrológico A-D: umbral de escorrentía P0 de Témez (1987) / Instrucción 5.2-IC con `prep.cn_from_p0`, o USDA NRCS TR-55; Kc mensual (FAO-56, Allen et al. 1998) |
| `swy_rain_events_plantilla.csv` | Seasonal Water Yield | días de lluvia por mes, de estaciones de AEMET |
| `crop_landcover_plantilla.csv` | Crop Production | leyenda de EUCROPMAP (d'Andrimont et al. 2021, https://doi.org/10.1016/j.rse.2021.112708) o SIGPAC -> nombres de cultivo de InVEST |
