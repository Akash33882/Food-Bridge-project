import {esc, state, tr} from "./core.js";

const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

function streetTiles(L) {
  const pending = new WeakMap();
  const TileLayer = L.TileLayer.extend({
    createTile(coords, done) {
      const image = document.createElement("img");
      const request = new AbortController();
      image.alt = "";
      pending.set(image, request);
      fetch(this.getTileUrl(coords), {
        credentials:"omit", referrerPolicy:"strict-origin-when-cross-origin", signal:request.signal
      }).then(response => {
        if (!response.ok) throw new Error("Street map tile unavailable");
        return response.blob();
      }).then(blob => {
        if (request.signal.aborted) return;
        const source = URL.createObjectURL(blob);
        const finish = error => {
          URL.revokeObjectURL(source);
          if (!request.signal.aborted) done(error, image);
        };
        image.onload = () => finish(null);
        image.onerror = () => finish(new Error("Street map tile could not be displayed"));
        image.src = source;
      }).catch(error => {
        if (!request.signal.aborted) done(error, image);
      });
      return image;
    }
  });
  return new TileLayer(TILE_URL, {
    maxZoom:18, updateWhenIdle:true,
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).on("tileunload", event => pending.get(event.tile)?.abort());
}

function addCoordinateGrid(L, map) {
  const size = 256;
  const Grid = L.GridLayer.extend({
    createTile(coords) {
      const tile = document.createElement("div");
      const label = document.createElement("span");
      const corner = map.unproject([coords.x * size, coords.y * size], coords.z);
      tile.className = "map-coordinate-tile";
      tile.setAttribute("aria-hidden", "true");
      label.textContent = corner.lat.toFixed(3) + "°, " + corner.lng.toFixed(3) + "°";
      tile.append(label);
      return tile;
    }
  });
  new Grid({tileSize:size, maxZoom:18}).addTo(map);
}

export function drawDonationMap(node, warning, {items = [], profile = null, selected = null, onPick = null} = {}) {
  const L = window.L;
  if (state.map) { state.map.remove(); state.map = null; }
  if (!L || !node) { warning.hidden = false; return null; }
  warning.hidden = true;
  const map = L.map(node, {scrollWheelZoom:false, zoomAnimation:false, fadeAnimation:false, markerZoomAnimation:false, minZoom:3, maxZoom:18});
  state.map = map;
  const points = [];
  for (const item of items) {
    if (!Number.isFinite(item.lat) || !Number.isFinite(item.lng)) continue;
    const position = [item.lat, item.lng];
    points.push(position);
    L.marker(position).addTo(map).bindPopup(`<b>${esc(item.name)}</b><br>${esc(item.city || "")}
      <br><a href="#/donation/${Number(item.id)}">${tr("View donation")}</a>`);
  }
  if (Number.isFinite(profile?.lat) && Number.isFinite(profile?.lng)) {
    const point = [profile.lat, profile.lng];
    points.push(point);
    L.circle(point,{radius:Number(profile.service_km || 20)*1000,color:"#287044",fillOpacity:.11}).addTo(map);
  }
  if (selected) map.setView(selected,15);
  else if (points.length) map.fitBounds(L.latLngBounds(points),{padding:[30,30],maxZoom:12,animate:false});
  else map.setView([12.64,77.15],8);

  let pin;
  const setPin = (point, center = false) => {
    if (!pin) pin = L.marker(point).addTo(map);
    else pin.setLatLng(point);
    if (center) map.setView(point,15);
  };
  if (selected) setPin(selected);
  if (onPick) map.on("click", ({latlng}) => {
    setPin(latlng);
    onPick(latlng.lat,latlng.lng);
  });

  const tiles = streetTiles(L);
  tiles.on("tileerror", () => queueMicrotask(() => {
    if (state.map !== map || !map.hasLayer(tiles)) return;
    map.removeLayer(tiles);
    addCoordinateGrid(L, map);
    warning.hidden = false;
  }));
  tiles.addTo(map);
  return {setPin};
}
