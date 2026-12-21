"use strict";

const API = "/api";
const TOKEN_KEY = "apnacircle_token";
const MOVING_SPEED_MS = 1.0; // metres/second, about 3.6 km/h
const LOW_BATTERY = 15;      // percent

const $ = (id) => document.getElementById(id);

let map = null;
let ws = null;
let reconnectTimer = null;
let retry = 0;
let watchId = null;
let members = {};          // userId -> {id, name, color}
const familyLayers = {};   // userId -> Leaflet marker
const lastSeen = {};       // userId -> latest location object

const authHeader = () => ({ Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY)}` });

// ---------- Login ----------
async function loadMembers() {
  const list = await (await fetch(`${API}/auth/members`)).json();
  members = Object.fromEntries(list.map((m) => [m.id, m]));
  const select = $("member");
  select.replaceChildren();
  for (const m of list) {
    const option = document.createElement("option");
    option.value = m.id;
    option.textContent = m.name;   // textContent, never innerHTML: names are untrusted text
    select.append(option);
  }
}

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("login-error").textContent = "";
  const res = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ member_id: Number($("member").value), pin: $("pin").value }),
  });
  $("pin").value = "";
  if (!res.ok) {
    $("login-error").textContent =
      res.status === 429 ? "Too many attempts. Try again in 15 minutes." : "Wrong PIN.";
    return;
  }
  localStorage.setItem(TOKEN_KEY, (await res.json()).access_token);
  startApp();
});

function logout() {
  localStorage.removeItem(TOKEN_KEY);   // removed first so ws.onclose knows this was intentional
  clearTimeout(reconnectTimer);
  if (ws) ws.close();
  if (watchId !== null) { navigator.geolocation.clearWatch(watchId); watchId = null; }
  for (const id of Object.keys(familyLayers)) { familyLayers[id].remove(); delete familyLayers[id]; }
  for (const id of Object.keys(lastSeen)) delete lastSeen[id];
  $("app-screen").hidden = true;
  $("login-screen").hidden = false;
}
$("logout").addEventListener("click", logout);

// ---------- Map ----------
function initMap() {
  if (map) return;
  map = L.map("map").setView([21.1458, 79.0882], 12);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  map.on("click", onMapClick);
}

function makeIcon(member) {
  const pin = document.createElement("div");
  pin.className = "pin";
  pin.style.background = member.color;
  pin.textContent = member.name.charAt(0).toUpperCase();
  return L.divIcon({ className: "", html: pin, iconSize: [34, 34], iconAnchor: [17, 17] });
}

function applyLocation(loc) {
  const member = members[loc.member_id];
  if (!member) return;
  lastSeen[member.id] = loc;
  const position = [loc.lat, loc.lng];
  if (familyLayers[member.id]) {
    familyLayers[member.id].setLatLng(position);
  } else {
    familyLayers[member.id] = L.marker(position, { icon: makeIcon(member), title: member.name }).addTo(map);
  }
  renderCards();
}

function fitAll() {
  const points = Object.values(familyLayers).map((marker) => marker.getLatLng());
  if (points.length === 0) return;
  map.fitBounds(L.latLngBounds(points), { padding: [50, 50], maxZoom: 16 });
}
$("fit-all").addEventListener("click", fitAll);

// ---------- Status strip ----------
function ago(ts) {
  const seconds = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  return `${Math.floor(seconds / 3600)} h ago`;
}

// "Navigating + ETA" arrives with routing and "At Home" with geofences (later steps).
function statusOf(loc) {
  if (!loc) return { text: "No location yet", cls: "" };
  if (loc.battery !== null && loc.battery < LOW_BATTERY) return { text: "Low battery", cls: "low" };
  if (loc.speed !== null && loc.speed >= MOVING_SPEED_MS) return { text: "Moving", cls: "moving" };
  return { text: "Stopped", cls: "" };
}

function renderCards() {
  const strip = $("status-strip");
  strip.replaceChildren();
  for (const member of Object.values(members)) {
    const loc = lastSeen[member.id];
    const status = statusOf(loc);

    const card = document.createElement("div");
    card.className = "card" + (status.cls === "low" ? " low" : "");
    card.style.borderLeftColor = member.color;

    const name = document.createElement("div");
    name.className = "name";
    name.textContent = member.name;

    const state = document.createElement("div");
    state.className = "state " + status.cls;
    state.textContent = status.text;

    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = loc
      ? `${loc.battery !== null ? loc.battery + "% battery" : "battery unknown"} - ${ago(loc.ts)}`
      : "";

    card.append(name, state, meta);
    card.addEventListener("click", () => {
      if (familyLayers[member.id]) map.flyTo(familyLayers[member.id].getLatLng(), 16);
    });
    strip.append(card);
  }
}
setInterval(() => { if (map) renderCards(); }, 30000); // refresh the "x min ago" text

// ---------- WebSocket ----------
function setConn(text, live) {
  $("conn-status").textContent = text;
  $("conn-status").classList.toggle("live", live);
}

function connectWs() {
  const token = localStorage.getItem(TOKEN_KEY);
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${scheme}://${location.host}/ws/locations?token=${encodeURIComponent(token)}`);

  ws.onopen = () => { retry = 0; setConn("live", true); };

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "snapshot") {
      msg.locations.forEach(applyLocation);
      fitAll();
    } else if (msg.type === "location") {
      applyLocation(msg.location);
    }
  };

  ws.onclose = async () => {
    if (!localStorage.getItem(TOKEN_KEY)) return;   // we logged out on purpose
    setConn("reconnecting...", false);
    // A rejected token and a dropped network look the same here, so ask the API.
    const check = await fetch(`${API}/auth/me`, { headers: authHeader() }).catch(() => null);
    if (check && check.status === 401) { logout(); return; }
    retry += 1;
    reconnectTimer = setTimeout(connectWs, Math.min(30000, 1000 * 2 ** retry));
  };
}

function sendLocation(payload) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(payload));
}

// ---------- Share or simulate my location ----------
async function getBattery() {
  if (!navigator.getBattery) return null;   // not supported on all browsers
  try { return Math.round((await navigator.getBattery()).level * 100); } catch { return null; }
}

$("share-btn").addEventListener("click", () => {
  if (watchId !== null) {
    navigator.geolocation.clearWatch(watchId);
    watchId = null;
    $("share-btn").textContent = "Share my real location";
    return;
  }
  if (!navigator.geolocation) { $("dev-msg").textContent = "Geolocation is not supported here."; return; }
  watchId = navigator.geolocation.watchPosition(
    async (pos) => sendLocation({
      lat: pos.coords.latitude,
      lng: pos.coords.longitude,
      accuracy: pos.coords.accuracy,
      speed: pos.coords.speed,
      battery: await getBattery(),
    }),
    (err) => { $("dev-msg").textContent = err.message; },
    { enableHighAccuracy: true, maximumAge: 5000 },
  );
  $("share-btn").textContent = "Stop sharing";
  $("dev-msg").textContent = "Real GPS needs HTTPS on phones. We add that in Phase 4.";
});

function onMapClick(event) {
  if (!$("sim-toggle").checked) return;
  sendLocation({
    lat: event.latlng.lat,
    lng: event.latlng.lng,
    battery: Number($("sim-battery").value),
    speed: Number($("sim-speed").value),
  });
}

// ---------- Startup ----------
async function startApp() {
  $("login-screen").hidden = true;
  $("app-screen").hidden = false;
  initMap();
  map.invalidateSize();   // the map was hidden while it was created
  renderCards();
  connectWs();
}

(async function main() {
  await loadMembers();
  if (localStorage.getItem(TOKEN_KEY)) {
    const check = await fetch(`${API}/auth/me`, { headers: authHeader() }).catch(() => null);
    if (check && check.ok) { startApp(); return; }
    localStorage.removeItem(TOKEN_KEY);
  }
})();