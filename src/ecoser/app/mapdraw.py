"""The map of the study area (a Streamlit component, st.components.v2, with Leaflet 1.9 and Leaflet-Geoman 2.17 from
unpkg, checked by their SHA-384): it shows the study area and the watersheds of HydroBASINS, lets the user click
watersheds to select them, draw polygons and rectangles (and edit or remove them), and asks for the watersheds of the
view. Its state goes back to Python: the HYBAS_IDs selected, the drawn polygons (GeoJSON in EPSG:4326) and, on the
button of the map, the rectangle of the view. The basemaps are OpenStreetMap and the World Imagery of Esri, with
their attributions; like the downloads, the map needs the internet."""

import json

import streamlit as st

LIBS = {
	'leaflet_css': ('https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',
	                'sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H'),
	'leaflet_js': ('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',
	               'sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH'),
	'geoman_css': ('https://unpkg.com/@geoman-io/leaflet-geoman-free@2.17.0/dist/leaflet-geoman.css',
	               'sha384-nfYqa/3Xh7kCl9/bO8fCcmqGuhuVWAle+CQgdE/LdgaQiO6fSkKh8C0fLdCVrrQJ'),
	'geoman_js': ('https://unpkg.com/@geoman-io/leaflet-geoman-free@2.17.0/dist/leaflet-geoman.js',
	              'sha384-7CTDkMmRSjHvjl8ftuwzLq/ogrEnsuNoi3825eH06KuMNWWwcfaNIHol5+I3EAzO'),
}

CSS = """
.ecoser-map { width: 100%; height: 520px; border-radius: 0.5rem; }
.ecoser-map .leaflet-control.ecoser-button a { width: auto; padding: 0 8px; font: 600 13px sans-serif;
  white-space: nowrap; }
.ecoser-map-note { font: 13px sans-serif; color: #a33; padding: 4px 0; }
"""

JS = r"""
const LIBS = __LIBS__;

function load(tag, url, sri) {
  window.__ecoserLibs = window.__ecoserLibs || {};
  if (!window.__ecoserLibs[url]) {
    window.__ecoserLibs[url] = new Promise((resolve, reject) => {
      const el = document.createElement(tag);
      if (tag === 'link') { el.rel = 'stylesheet'; el.href = url; } else { el.src = url; }
      el.integrity = sri; el.crossOrigin = 'anonymous';
      el.onload = resolve; el.onerror = () => reject(new Error('could not load ' + url));
      document.head.appendChild(el);
    });
  }
  return window.__ecoserLibs[url];
}

async function libs() {
  await Promise.all([load('link', ...LIBS.leaflet_css), load('link', ...LIBS.geoman_css)]);
  await load('script', ...LIBS.leaflet_js);
  await load('script', ...LIBS.geoman_js);
}

export default function (component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component;
  const d = data || {};
  const key = d.key || 'map';
  let box = parentElement.querySelector('.ecoser-map');
  if (!box) {
    box = document.createElement('div');
    box.className = 'ecoser-map';
    parentElement.appendChild(box);
  }
  let alive = true;
  libs().then(() => {
    if (!alive) return;
    const L = window.L;
    window.__ecoserViews = window.__ecoserViews || {};
    // the selection and the drawings live here, not in data: data is a run late, and a map rebuilt from it would
    // lose the last clicks (the state goes to Python with setStateValue)
    window.__ecoserState = window.__ecoserState || {};
    const kept = window.__ecoserState[key] = window.__ecoserState[key] || { selected: [], drawn: null };
    if (box.__map) { box.__map.remove(); box.__map = null; }
    const map = L.map(box, { zoomControl: true });
    box.__map = map;
    const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' });
    const esri = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19, attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics and the GIS User Community' });
    osm.addTo(map);
    L.control.layers({ 'Map (OpenStreetMap)': osm, 'Imagery (Esri)': esri }, {}, { position: 'topright' }).addTo(map);
    let bounds = null;
    const grow = (layer) => { const b = layer.getBounds(); if (b.isValid()) bounds = bounds ? bounds.extend(b) : b; };

    if (d.area) {
      const area = L.geoJSON(d.area, { style: { color: '#c83c28', weight: 2, fillOpacity: 0.12 }, pmIgnore: true,
        interactive: false });
      area.addTo(map); grow(area);
    }
    if (d.basins) {
      const selected = new Set(kept.selected.map(String));
      const style = (f) => selected.has(String(f.properties.HYBAS_ID))
        ? { color: '#1f5fbf', weight: 2, fillColor: '#1f5fbf', fillOpacity: 0.55 }
        : { color: '#2f6ec8', weight: 1, fillColor: '#2f6ec8', fillOpacity: 0.12 };
      const basins = L.geoJSON(d.basins, { style, pmIgnore: true, onEachFeature: (f, layer) => {
        if (f.properties.name) layer.bindTooltip(f.properties.name, { sticky: true });
        layer.on('click', () => {
          const id = String(f.properties.HYBAS_ID);
          if (selected.has(id)) selected.delete(id); else selected.add(id);
          layer.setStyle(style(f));
          kept.selected = Array.from(selected).map(Number);
          setStateValue('selected', kept.selected);
        });
      } });
      basins.addTo(map); grow(basins);
    }
    if (d.ask_view) {
      const Button = L.Control.extend({ options: { position: 'topleft' }, onAdd: () => {
        const div = L.DomUtil.create('div', 'leaflet-bar leaflet-control ecoser-button');
        const a = L.DomUtil.create('a', '', div);
        a.href = '#'; a.textContent = d.ask_view; a.title = d.ask_view;
        L.DomEvent.on(a, 'click', (e) => {
          L.DomEvent.stop(e);
          const b = map.getBounds();
          const c = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
          setTriggerValue('view', [c(b.getWest(), -180, 180), c(b.getSouth(), -90, 90), c(b.getEast(), -180, 180),
            c(b.getNorth(), -90, 90)]);
        });
        L.DomEvent.disableClickPropagation(div);
        return div;
      } });
      new Button().addTo(map);
    }
    if (d.draw) {
      const drawn = L.featureGroup().addTo(map);
      if (kept.drawn) L.geoJSON(kept.drawn).eachLayer((l) => drawn.addLayer(l));
      if (drawn.getLayers().length) grow(drawn);
      map.pm.setGlobalOptions({ layerGroup: drawn, allowSelfIntersection: false });
      map.pm.addControls({ position: 'topleft', drawMarker: false, drawCircleMarker: false, drawPolyline: false,
        drawCircle: false, drawText: false, cutPolygon: false, rotateMode: false, dragMode: true, editMode: true,
        removalMode: true, drawPolygon: true, drawRectangle: true });
      const send = () => {
        const fc = drawn.toGeoJSON();
        fc.features = fc.features.filter((f) => f.geometry && /Polygon$/.test(f.geometry.type));
        kept.drawn = fc.features.length ? fc : null;
        setStateValue('drawn', kept.drawn);
      };
      map.on('pm:create', (e) => { e.layer.on('pm:edit', send); e.layer.on('pm:dragend', send); send(); });
      map.on('pm:remove', send);
      drawn.eachLayer((l) => { l.on('pm:edit', send); l.on('pm:dragend', send); });
    }
    const view = window.__ecoserViews[key];
    if (view) map.setView(view.center, view.zoom);
    else if (bounds) map.fitBounds(bounds, { padding: [20, 20] });
    else if (d.bounds) map.fitBounds([[d.bounds[1], d.bounds[0]], [d.bounds[3], d.bounds[2]]]);
    else map.setView([40, -4], 5);
    map.on('moveend', () => { window.__ecoserViews[key] = { center: map.getCenter(), zoom: map.getZoom() }; });
    setTimeout(() => map.invalidateSize(), 0);
  }).catch((err) => {
    const note = document.createElement('div');
    note.className = 'ecoser-map-note';
    note.textContent = 'The map could not load (' + err.message + '): it needs the internet.';
    parentElement.appendChild(note);
  });
  return () => { alive = false; if (box.__map) { box.__map.remove(); box.__map = null; } };
}
"""

_MAP = None


def _component():
	global _MAP
	if _MAP is None:
		_MAP = st.components.v2.component('ecoser.map', css=CSS,
		                                  js=JS.replace('__LIBS__', json.dumps({k: list(v) for k, v in LIBS.items()})),
		                                  isolate_styles=False)
	return _MAP


def study_map(key, area=None, basins=None, draw=False, bounds=None, ask_view=None):
	"""Show the map and return its state: {'selected': [HYBAS_ID], 'drawn': FeatureCollection or None, 'view':
	[west, south, east, north] when its button was pressed, else None}. AREA, BASINS: GeoJSON in EPSG:4326; DRAW: the
	tools to draw polygons and rectangles; BOUNDS: the rectangle to show when there is nothing on the map; ASK_VIEW: the
	text of a button that sends the rectangle of the view. The selection and the drawings are kept by the map (in the
	page) for the session."""
	result = _component()(
		key=key, height=530,
		data={'key': key, 'area': area, 'basins': basins, 'draw': draw, 'bounds': bounds, 'ask_view': ask_view},
		on_selected_change=lambda: None, on_drawn_change=lambda: None, on_view_change=lambda: None)
	plain = lambda v: json.loads(json.dumps(v)) if v is not None else None  # noqa: E731 (plain lists and dicts)
	return {'selected': [int(i) for i in (getattr(result, 'selected', None) or [])],
	        'drawn': plain(getattr(result, 'drawn', None)), 'view': plain(getattr(result, 'view', None))}
