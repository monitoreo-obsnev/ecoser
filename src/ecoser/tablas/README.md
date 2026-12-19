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
| `swy_kc_clc_plantilla.csv` | Seasonal Water Yield | Kc mensual por clase de CORINE (`lucode` = código CLC de nivel 3), para la tabla que ecoser construye con `cn: 52ic` o `cn: raster`: FAO-56 (Allen et al. 1998) sin estrés hídrico |
| `swy_rain_events_plantilla.csv` | Seasonal Water Yield | días de lluvia por mes, de estaciones de AEMET |
| `crop_landcover_plantilla.csv` | Crop Production | leyenda de EUCROPMAP (d'Andrimont et al. 2021, https://doi.org/10.1016/j.rse.2021.112708) o SIGPAC -> nombres de cultivo de InVEST |

## Tablas de fuentes oficiales / Tables from official sources

| Tabla | Qué es | Fuente |
|---|---|---|
| `norma_52ic_tabla23.csv` | Umbral de escorrentía inicial P0i (mm) por uso del suelo (CORINE Land Cover 2000 para España, nivel 5), práctica de cultivo (R: según la máxima pendiente; N: según las curvas de nivel), pendiente (≥ 3 % o < 3 %) y grupo hidrológico A-D; 176 filas transcritas del BOE y comprobadas (A ≥ B ≥ C ≥ D en todas) | Orden FOM/298/2016, Instrucción 5.2-IC Drenaje superficial, Tabla 2.3 (BOE n.º 60, 10-03-2016, pp. 18906-18910, [BOE-A-2016-2405](https://www.boe.es/eli/es/o/2016/02/15/fom298)); la corrección de errores BOE-A-2016-7256 no la modifica |
| `fao56_kc.csv` | Kc ini, Kc mid, Kc end, altura, duración de las fases y fecha de siembra de los cultivos de Andalucía (FAO-56, Tablas 11 y 12, valores mediterráneos); olivar: Kc mensuales de Pastor y Orgaz (1994) para España (FAO-56, Tabla 12, nota 24); agua libre: 1,05 | Allen et al. (1998), FAO Irrigation and Drainage Paper 56, transcritas de fao.org |
| `clc_kc.csv` | Método de Kc de cada clase de CORINE: `crops` (media de los cultivos de `fao56_kc.csv`) o `cover` (Kc de cada píxel por su cubierta y altura, FAO-56 ec. 98-101), con notas de lo que se supone | elaboración de ecoser |
| `tr55_tabla22.csv` | Números de curva por grupo hidrológico A-D (condición de humedad media, Ia = 0,2 S) de las cubiertas de la Tabla 2-2 (a-d) que usa ecoser | USDA Soil Conservation Service (1986), Urban Hydrology for Small Watersheds, TR-55, 2.ª ed., 210-VI-TR-55, pp. 2-5 a 2-8, transcritas y comprobadas |
| `sj2002_tabla4.csv` | Profundidades D50 y D95 (cm) de las raíces por tipo de vegetación (medias de las profundidades extrapoladas) | Schenk y Jackson (2002), Ecological Monographs 72: 311-328, Tabla 4, https://doi.org/10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2 |
| `ipcc2006_tabla22.csv` | Carbono de la hojarasca de bosques maduros (t C/ha) por clima, de hoja ancha caducifolia y de aciculifolia perenne; la madera muerta no está disponible (n.a.) | IPCC (2006), Directrices, vol. 4, cap. 2 (Aalde et al.), Tabla 2.2, p. 2.27 |
| `worldcover_tr55.csv` | Cruce de las clases de ESA WorldCover a una cubierta de TR-55, con una nota de lo que se supone (condición *fair* donde no se conoce; agua y nieve como superficies impermeables, que TR-55 no tiene) | elaboración de ecoser |
| `resolve_sj2002.csv` | Tipo de vegetación de Schenk y Jackson (2002) de las clases leñosas y herbáceas de WorldCover en cada bioma de RESOLVE (2017) | elaboración de ecoser |
| `worldcover_kc.csv` | Método de Kc de cada clase de WorldCover: `cover` (por píxel, FAO-56 ec. 98-101) salvo el agua (1,05) | elaboración de ecoser |
| `clc_52ic.csv` | Cruce de los 44 usos de CORINE nivel 3 (Earth Engine `COPERNICUS/CORINE/V20/100m`) a un uso de la Tabla 2.3, con una nota donde la elección pierde detalle (regadío/secano, cereales/hortalizas) | elaboración de ecoser a partir de la nomenclatura de CORINE y de la Tabla 2.3 |

Por defecto ecoser usa P0i sin el coeficiente regional β de la norma (P0 = P0i · β, Tabla 2.5 y Fig. 2.9, calibrado con
caudales punta y casi siempre mayor que 1). Con β = 1 el P0 es menor y el CN mayor: se sobrestima la escorrentía rápida
y se subestima la recarga. `beta:` en la tabla `biophysical` aplica el βm de la región (sin F_T), con su fuente en la
receta. P0 pasa a CN con `formula: exact` (CN = 5080/(50,8 + P0), relación SCS en mm) o `temez` (CN = 5000/(50 + P0));
difieren como mucho 0,4 CN, cerca de P0 = 50 mm. Los grupos de suelo A-D son los de la norma (Tabla 2.4, Fig. 2.7).
/ By default ecoser uses P0i without the regional factor β of the norm (calibrated on flood peaks, mostly above 1),
which overestimates quickflow and underestimates recharge; `beta:` applies the βm of the region. P0 becomes CN with
`formula: exact` or `temez` (at most 0.4 CN apart).
