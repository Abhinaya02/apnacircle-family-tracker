"use strict";
import { enablePushNotifications } from "./push.js";

const API = "/api";
const TOKEN_KEY = "apnacircle_token";
const MOVING_SPEED_MS = 1.0; // metres/second, about 3.6 km/h
const LOW_BATTERY = 15;      // percent

const $ = (id) => document.getElementById(id);

let map = null;
let ws = null;
let reconnectTimer = null;
let toastTimer = null;
let retry = 0;
let watchId = null;
let me = null;             // {id, name} of the logged-in person
let pinning = false;       // true while waiting for a destination tap
let members = {};          // userId -> {id, name, color}
const familyLayers = {};   // userId -> Leaflet marker
const tripLayers = {};     // userId -> {line, dest}
const lastSeen = {};       // userId -> latest location object
const activeTrips = {};    // userId -> trip object

const authHeader = () => ({ Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY)}` });

function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.hidden = !text;
  clearTimeout(toastTimer);
  if (text) toastTimer = setTimeout(() => { el.hidden = true; }, 4000);
}

const formatDistance = (m) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${m} m`);
const etaMinutes = (trip) => Math.max(0, Math.ceil((trip.eta_ts - Date.now() / 1000) / 60));
function etaText(trip) {
  const clock = new Date(trip.eta_ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `${etaMinutes(trip)} min (${clock})`;
}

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
  for (const id of Object.keys(tripLayers)) removeTripLayers(id);
  for (const id of Object.keys(activeTrips)) delete activeTrips[id];
  for (const id of Object.keys(lastSeen)) delete lastSeen[id];
  setPinning(false);
  me = null;
  $("app-screen").hidden = true;
  $("login-screen").hidden = false;
}
$("logout").addEventListener("click", logout);

function startBackgroundTracking(authToken) {
  const BackgroundGeolocation =
    window.Capacitor?.Plugins?.BackgroundGeolocation;

  // Fallback gracefully if opened in a normal PC/mobile browser
  if (!BackgroundGeolocation) {
    console.log("Not running inside Capacitor APK; using browser geolocation.");
    return;
  }

  BackgroundGeolocation.addWatcher(
    {
      backgroundMessage: "ApnaCircle is sharing your live location.",
      backgroundTitle: "ApnaCircle Active",
      requestPermissions: true,
      stale: false,
      distanceFilter: 10 // meters moved before firing an update
    },
    (location, error) => {
      if (error) {
        if (error.code === "NOT_AUTHORIZED") {
          console.warn("Location permission denied by user.");
        }
        return console.error(error);
      }

      fetch("http://65.1.111.157:30080/api/location", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${authToken}`
        },
        body: JSON.stringify({
          lat: location.latitude,
          lng: location.longitude,
          accuracy: location.accuracy
        })
      }).catch((err) => console.error("Location POST failed:", err));
    }
  );
}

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

function makeDestIcon(member) {
  const pin = document.createElement("div");
  pin.className = "dest-pin";
  pin.style.borderColor = member.color;
  pin.style.color = member.color;
  pin.textContent = member.name.charAt(0).toUpperCase();
  return L.divIcon({ className: "", html: pin, iconSize: [28, 28], iconAnchor: [14, 28] });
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
  for (const layer of Object.values(tripLayers)) points.push(layer.dest.getLatLng());
  if (points.length === 0) return;
  map.fitBounds(L.latLngBounds(points), { padding: [50, 50], maxZoom: 16 });
}
$("fit-all").addEventListener("click", fitAll);
$("alerts-btn").addEventListener("click", async () => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) {
    toast("Log in first to enable alerts.");
    return;
  }
  toast("Enabling push alerts...");
  try {
    await enablePushNotifications(token);
    toast("Alerts enabled on this device!");
  } catch (err) {
    console.error(err);
    toast("Could not enable alerts. Check browser console.");
  }
});
// ---------- Trips ----------
function removeTripLayers(id) {
  if (!tripLayers[id]) return;
  tripLayers[id].line.remove();
  tripLayers[id].dest.remove();
  delete tripLayers[id];
}

function applyTrip(trip) {
  const member = members[trip.member_id];
  if (!member) return;
  removeTripLayers(member.id);
  activeTrips[member.id] = trip;
  const line = L.polyline(trip.route.geometry, { color: member.color, weight: 5, opacity: 0.8 }).addTo(map);
  const dest = L.marker([trip.dest.lat, trip.dest.lng], {
    icon: makeDestIcon(member),
    title: trip.dest.name || "Destination",
  }).addTo(map);
  tripLayers[member.id] = { line, dest };
  renderCards();
  renderTripPanel();
}

function clearTrip(memberId) {
  removeTripLayers(memberId);
  delete activeTrips[memberId];
  renderCards();
  renderTripPanel();
}

function renderTripPanel() {
  const trip = me && activeTrips[me.id];
  $("trip-panel").hidden = !trip;
  if (!trip) return;
  $("trip-summary").textContent =
    `To ${trip.dest.name || "destination"} - ${formatDistance(trip.route.distance_m)} - ETA ${etaText(trip)}`;
  $("gmaps-link").href = trip.google_maps_url;

  const list = $("trip-steps");
  if (list.dataset.trip === String(trip.started_ts)) return;   // steps unchanged, keep scroll position
  list.dataset.trip = String(trip.started_ts);
  list.replaceChildren();
  for (const step of trip.route.steps) {
    const li = document.createElement("li");
    li.textContent = step.distance_m
      ? `${step.instruction} (${formatDistance(step.distance_m)})`
      : step.instruction;
    list.append(li);
  }
}

function setPinning(on) {
  pinning = on;
  $("map")?.classList.toggle("pinning", on);
  $("pin-dest").textContent = on ? "Cancel" : "Navigate";
}

$("pin-dest").addEventListener("click", () => {
  if (!pinning && !lastSeen[me.id]) {
    toast("Share or simulate your location first.");
    return;
  }
  setPinning(!pinning);
  if (pinning) toast("Tap the map to choose a destination.");
});

async function startTrip(latlng) {
  setPinning(false);
  toast("Finding route...");
  const res = await fetch(`${API}/trips`, {
    method: "POST",
    headers: { ...authHeader(), "Content-Type": "application/json" },
    body: JSON.stringify({ dest_lat: latlng.lat, dest_lng: latlng.lng, dest_name: "Pinned location" }),
  }).catch(() => null);
  if (!res) { toast("Network error."); return; }
  if (res.status === 401) { logout(); return; }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    toast(err.detail || "Could not start trip.");
    return;
  }
  toast("");
  applyTrip(await res.json());   // everyone else gets it over the WebSocket
}

$("end-trip").addEventListener("click", async () => {
  const res = await fetch(`${API}/trips`, { method: "DELETE", headers: authHeader() }).catch(() => null);
  if (res && res.status === 401) { logout(); return; }
  clearTrip(me.id);
});

// ---------- Status strip ----------
function ago(ts) {
  const seconds = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  return `${Math.floor(seconds / 3600)} h ago`;
}

const isLowBattery = (loc) => loc && loc.battery !== null && loc.battery < LOW_BATTERY;

// "At Home" arrives with geofences in Phase 2.
function statusOf(loc, trip) {
  if (trip) return { text: `Navigating - ETA ${etaMinutes(trip)} min`, cls: "nav" };
  if (!loc) return { text: "No location yet", cls: "" };
  if (isLowBattery(loc)) return { text: "Low battery", cls: "low" };
  if (loc.speed !== null && loc.speed >= MOVING_SPEED_MS) return { text: "Moving", cls: "moving" };
  return { text: "Stopped", cls: "" };
}

function renderCards() {
  const strip = $("status-strip");
  strip.replaceChildren();
  for (const member of Object.values(members)) {
    const loc = lastSeen[member.id];
    const trip = activeTrips[member.id];
    const status = statusOf(loc, trip);

    const card = document.createElement("div");
    card.className = "card" + (isLowBattery(loc) ? " low" : "");
    card.style.borderLeftColor = member.color;

    const name = document.createElement("div");
    name.className = "name";
    name.textContent = member.name;

    const state = document.createElement("div");
    state.className = "state " + status.cls;
    state.textContent = status.text;

    const parts = [];
    if (trip) parts.push(`To ${trip.dest.name || "destination"}, ${formatDistance(trip.route.distance_m)}`);
    if (loc) {
      parts.push(loc.battery !== null ? `${loc.battery}% battery` : "battery unknown");
      parts.push(ago(loc.ts));
    }
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = parts.join(" - ");

    card.append(name, state, meta);
    card.addEventListener("click", () => {
      if (familyLayers[member.id]) map.flyTo(familyLayers[member.id].getLatLng(), 16);
    });
    strip.append(card);
  }
}
setInterval(() => { if (map && me) { renderCards(); renderTripPanel(); } }, 30000);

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
      for (const id of Object.keys(activeTrips)) clearTrip(Number(id));   // start from the truth
      msg.locations.forEach(applyLocation);
      (msg.trips || []).forEach(applyTrip);
      fitAll();
    } else if (msg.type === "location") {
      applyLocation(msg.location);
    } else if (msg.type === "trip_started") {
      applyTrip(msg.trip);
    } else if (msg.type === "trip_ended") {
      clearTrip(msg.member_id);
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
  if (pinning) { startTrip(event.latlng); return; }   // destination pinning wins over simulation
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
  const res = await fetch(`${API}/auth/me`, { headers: authHeader() }).catch(() => null);
  if (!res || !res.ok) { logout(); return; }
  me = await res.json();
  $("login-screen").hidden = true;
  $("app-screen").hidden = false;
  initMap();
  map.invalidateSize();   // the map was hidden while it was created
  renderCards();
  connectWs();
}

(async function main() {
  await loadMembers();
  if (localStorage.getItem(TOKEN_KEY)) await startApp();
})();