# ApnaCircle — Real-Time Family Location, Navigation & Geofence Platform

A containerized, Kubernetes-deployed family tracking and alerting platform built with **FastAPI**, **WebSockets**, **Redis Pub/Sub**, **MySQL**, **Nginx**, **Docker**, **k3s on AWS EC2**, **AWS ECR**, and **Jenkins CI/CD**.

Built as a hands-on DevOps, Cloud Infrastructure, and Python Automation project—prioritizing zero-cost/Free-Tier infrastructure, automated container pipelines, and production Kubernetes patterns over app-store publishing.

---

## Architecture Overview

```text
Browser / Mobile Client (Leaflet.js + OpenStreetMap + Service Worker)
        │
        ▼
  Nginx (Reverse Proxy + Static Frontend)
        │
   ┌────┴────┐
   │         │
/api/     /ws/
   │         │
   ▼         ▼
FastAPI Backend (Python 3.12, AsyncIO, WebSockets, JWT PIN Auth)
   │         │         │
   ▼         ▼         ▼
 Redis     MySQL     Firebase Cloud Messaging (FCM)
(Live state (Profiles, (Push alerts: geofence,
& Pub/Sub)   PINs,      arrival, low battery)
             geofences)
```

### CI/CD Pipeline Flow
- **CI (GitHub Actions):** Runs `pytest` on every push and pull request targeting `main`.
- **CD (Local Dockerized Jenkins):** Checks out `main` → builds versioned Docker image → authenticates via least-privilege AWS IAM credentials → pushes to private **AWS ECR** → rolls out updates to **AWS EC2 `k3s`**.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI, AsyncIO, WebSockets, SQLAlchemy (`aiomysql`), Pydantic, `pytest` |
| **Frontend** | HTML/CSS/JS, Leaflet.js, OpenStreetMap, Web Push Service Worker |
| **State & DB** | Redis (live coordinates & Pub/Sub), MySQL 8.4 (family profiles, hashed PINs, FCM tokens, geofences) |
| **Notifications** | Firebase Cloud Messaging (`firebase-admin` Python SDK) |
| **Containers & Proxy** | Docker, Docker Compose, Nginx |
| **Orchestration & Cloud** | Kubernetes (`k3s` on AWS EC2 Ubuntu), AWS ECR, AWS IAM |
| **CI/CD** | GitHub Actions, Jenkins (declarative `Jenkinsfile` running locally in Docker) |
| **Mobile Wrapper (Experimental)** | Capacitor + Android foreground service wrapper (sideloaded APK, no Play Store) |

---

## Key Features

- **Family PIN Authentication:** 4-digit PIN login issuing signed JWT tokens to protect live coordinate endpoints and WebSocket streams.
- **Unified Live Map:** Real-time multi-user map view using Leaflet.js and OpenStreetMap with color-coded markers and live status cards.
- **No Route History:** Privacy-first design—stores only current live coordinates in Redis and static profiles/geofences in MySQL.
- **Automated Push Alerts:** Triggers background notifications via Firebase Cloud Messaging for geofence entry/exit, trip arrival, and low battery while moving.
- **Production Kubernetes Manifests:** Uses isolated `apnacircle` Namespace, `ConfigMap`, `Secret`, `PersistentVolumeClaim` (MySQL & Redis), and `/healthz` + `/readyz` health probes.
- **Cost-Optimized Cloud Setup:** Runs lightweight `k3s` on a single AWS EC2 Ubuntu instance instead of managed Amazon EKS (~$73/month saved), and runs the Jenkins controller locally in Docker.

---

## Quick Start (Local Docker Compose)

1. **Clone the repository**
   ```bash
   git clone https://github.com/Abhinaya02/apnacircle-family-tracker.git
   cd apnacircle-family-tracker
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Update .env with your MYSQL_*, JWT_SECRET, FAMILY_PIN, and REDIS_URL values
   ```
   Place your Firebase Admin SDK key at `backend/firebase-service-account.json` (git-ignored).

3. **Run the stack**
   ```bash
   docker compose up --build -d
   ```

4. **Verify health**
   ```bash
   docker compose ps
   ```
   Open `http://localhost:8080` in your browser.

---

## Kubernetes Deployment (`k8s/`)

All manifests live under `k8s/` and target the `apnacircle` namespace:
- `namespace.yaml` — isolates project resources
- `configmap.yaml` — non-secret configuration (`MYSQL_DATABASE`, `MYSQL_USER`, etc.)
- `mysql.yaml` — MySQL 8.4 `Deployment`, `Service`, and 2Gi `PersistentVolumeClaim`
- `redis.yaml` — Redis `Deployment`, `Service`, and 1Gi `PersistentVolumeClaim`
- `api.yaml` — FastAPI `Deployment` (with `/healthz` & `/readyz` probes and mounted Firebase secret) and `Service`
- `nginx.yaml` — Nginx reverse proxy and static frontend serving via `NodePort`

Secrets (`apnacircle-secrets`, `firebase-credentials`, and `ecr-cred`) are injected directly via `kubectl create secret` and are never committed to Git.

---

## Engineering Challenges & Lessons Learned

- **Local vs. Cluster Image Resolution:** Resolved `ErrImagePull` on local Kubernetes (`kind`) by setting `imagePullPolicy: IfNotPresent` and fixing a typo in `requirements.txt` that broke the Docker build.
- **MySQL Secret Alignment:** Diagnosed `CrashLoopBackOff` (`OperationalError 1045: Access denied`) using `kubectl logs --previous`, aligning `MYSQL_PASSWORD` and `DATABASE_URL` inside `apnacircle-secrets`.
- **Kubernetes Mount Dependencies:** Resolved `FailedMount` events on fresh AWS EC2 `k3s` by explicitly provisioning `firebase-credentials`, `nginx-config`, `frontend-files`, and `mysql-init-sql` before pod startup.
- **Private ECR Authentication:** Configured a `docker-registry` image pull secret (`ecr-cred`) patched onto the `default` ServiceAccount so EC2 `k3s` pulls private images cleanly.

---

## Known Trade-offs & Next Steps

- **HTTPS for Browser Geolocation & Web Push:** The live EC2 endpoint currently runs over plain HTTP (`NodePort 30080`), which causes mobile browsers and WebViews to restrict live Geolocation and Web Push APIs. Next step: attach a domain and configure **Cert-Manager + Let's Encrypt** on `k3s` Ingress.
- **Background GPS on Locked Phones:** Mobile OSes suspend browser JavaScript when locked. Tested a **Capacitor** Android APK wrapper (`mobile/`) to enable a foreground location service; an alternative lightweight approach is an OwnTracks webhook endpoint (`/api/locations/owntracks`).
- **Automated ECR Token Refresh:** AWS ECR login tokens expire after ~12 hours. Next step: add an inline `ecr-cred` refresh step inside the `Jenkinsfile` deploy stage.