# ApnaCircle

**Real-time family location sharing, built for privacy.** Family members share their live position on one map, pin a destination, and see each other's route and ETA. Only the latest position is kept, with no location history.

![ApnaCircle live map](docs/screenshot-map.png)

> Status: **Phase 1 complete (v0.1.0-phase1)**. Geofence alerts and push notifications are next (Phase 2).

---

## Features

- **Live multi-user map**: each member appears as a colored marker that updates in real time over WebSockets.
- **Privacy by design**: Redis holds only each member's latest position, which expires after about 24 hours. No location history is stored.
- **Per-user navigation**: pin a destination and get a route, distance, ETA, and turn-by-turn steps from OSRM. Several members can navigate at once.
- **Open in Google Maps**: every trip has a one-tap link.
- **Status cards**: shows each member's state (Navigating, Stopped, No location yet), battery level, and last update time.
- **Simple family login**: a shared family PIN is hashed with bcrypt and returns a JWT.
- **Tested**: 21 automated tests. The routing tests use a fake OSRM server, so they never call the real service.
- **One-command setup** with Docker Compose.

---

## Architecture

~~~text
 Browser / Phone (Leaflet + OpenStreetMap)
          |   REST + WebSocket
          v
        Nginx
          |
          v
       FastAPI  ----------------> OSRM (route, ETA, steps)
        |    \
        |     \  pub/sub: locations, trips
        v      v
     MySQL     Redis
  (members,    (latest position, 24h TTL
   PIN login)   active trips, 6h TTL)
~~~

**How a location update flows**

1. A client sends its position over REST or a WebSocket.
2. FastAPI saves it to Redis as the member's latest position (`loc:<id>`, 24h TTL).
3. FastAPI publishes it on the `locations` Redis channel.
4. Every connected client receives the update through its WebSocket and moves the marker.

**How navigation works**

1. A member taps *Navigate* and picks a point on the map.
2. The API uses their last known position as the start and the pin as the destination.
3. OSRM returns the geometry, distance, duration, and steps.
4. The trip is saved as `trip:<id>` (6h TTL) and announced on the `trips` channel.
5. Everyone's map draws the colored route, the destination pin, and the ETA.

---

## Tech stack

| Layer | Technology |
|---|---|
| API | FastAPI (REST + WebSockets) |
| Live state | Redis (latest position, pub/sub) |
| Database | MySQL 8.4 |
| Auth | Shared family PIN, bcrypt, JWT |
| Routing | OSRM public API |
| Map UI | Leaflet + OpenStreetMap tiles |
| Reverse proxy | Nginx |
| Containers | Docker Compose |
| Tests | pytest |

---

## Getting started

### Prerequisites

- Docker and Docker Compose
- Git
- Python 3.10+ (only needed to run tests outside Docker)

### Run it

~~~bash
git clone https://github.com/Abhinaya02/apnacircle-family-tracker.git
cd apnacircle-family-tracker
cp .env.example .env      # on Windows PowerShell: copy .env.example .env
# edit .env and set your own secrets (DB password, JWT secret, family PIN)
docker compose up --build
~~~

Then open the app in your browser, log in as a family member with the family PIN, and allow location access.

### Run the tests

~~~powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -v
~~~

Expected result: **21 passed**.

---

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login` | Log in with member and family PIN, returns a JWT |
| POST | `/locations` | Send your latest position |
| GET | `/locations` | Get everyone's latest positions |
| WS | `/ws` | Live location and trip updates |
| POST | `/trips` | Pin a destination and start navigation |
| GET | `/trips` | List active trips |
| DELETE | `/trips` | Cancel your trip |

Endpoint paths are summarized here. See the interactive docs at `/docs` once the API is running.

---

## Privacy notes

- No location history is stored. Each member has one Redis key holding their latest position, which expires after about 24 hours.
- Secrets live in `.env`, which is git-ignored. Only `.env.example` is committed.
- The PIN is stored as a bcrypt hash, never in plain text.
- Routing requests go to the public OSRM service, so a self-hosted OSRM is a good option for stricter privacy.

---

## Roadmap

- [x] **Phase 1**: live location, WebSocket pub/sub, family login, Leaflet map, OSRM navigation with ETA
- [ ] **Phase 2**: geofence worker (arrival and leave alerts), push notifications, ETA that counts down as members move
- [ ] **Phase 3**: Kubernetes manifests
- [ ] **Phase 4**: AWS deployment, CI/CD pipeline with automated tests

---

## What I learned

- Designing a real-time system with WebSockets and Redis pub/sub
- Keeping data minimal by design (TTL-based storage, no history)
- Testing external-service features with mocks
- Running a multi-container stack with Docker Compose

---

## Author

**Saipa Abhinaya**  
M.Sc. in Data Science & AI · Nagpur, India

[![GitHub](https://img.shields.io/badge/GitHub-@Abhinaya02-181717?style=flat&logo=github)](https://github.com/Abhinaya02)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat&logo=linkedin)](https://linkedin.com/in/saipa-abhinaya)

## License

Add a license of your choice (MIT is a common option for portfolio projects).