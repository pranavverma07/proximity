# 🤝 AI Handoff — Proximity Friend Alert App

> **Last Updated:** 2026-06-28 | **Session:** 2 — Core Infrastructure + Auth

---

## 1. Current Stack & Architecture

### Client (Android — future sessions)
| Layer | Technology |
|-------|-----------|
| Language | Kotlin |
| UI Framework | Jetpack Compose (Material 3) |
| Location | Google Fused Location Provider (Foreground Service) |
| Push Notifications | Firebase Cloud Messaging (FCM) |
| Networking | Retrofit / Ktor Client |
| Auth | JWT bearer tokens |

### Backend Server
| Layer | Technology |
|-------|-----------|
| Language / Framework | Python 3.11+ / FastAPI |
| ASGI Server | Uvicorn |
| Persistent Database | PostgreSQL (via SQLAlchemy async + asyncpg) |
| Migrations | Alembic |
| Spatial Index / Cache | Redis 7+ (`GEOADD` / `GEOSEARCH`) |
| Push Notifications | Firebase Admin SDK (FCM) |
| Auth | JWT (HS256 via PyJWT) |

### High-Level Flow
```
┌──────────────┐         HTTPS (JWT)          ┌──────────────────┐
│  Android App │ ──── POST /location/ping ───▸ │  FastAPI Server   │
│  (Foreground │                               │                   │
│   Service)   │ ◂── FCM Push ("X is nearby")─ │  ┌─────────────┐ │
└──────────────┘                               │  │   Redis      │ │
                                               │  │  GEOADD /    │ │
                                               │  │  GEOSEARCH   │ │
                                               │  └─────────────┘ │
                                               │  ┌─────────────┐ │
                                               │  │ PostgreSQL   │ │
                                               │  │ Users/Friends│ │
                                               │  └─────────────┘ │
                                               └──────────────────┘
```

---

## 2. Architecture Deep-Dive

### 2.1 Friend Code System

**Goal:** Let users add friends without exchanging phone numbers or emails.

| Property | Design Decision |
|----------|----------------|
| Format | 8-character alphanumeric, uppercase (e.g., `PROX-A7K2`) with a `PROX-` prefix for branding |
| Generation | `secrets.token_hex(4)` → uppercase hex = 8 chars. Collision check against DB before commit |
| Storage | `friend_codes` column on `users` table, indexed UNIQUE |
| Lookup | `GET /friends/lookup?code=PROX-A7K2` → returns display name + avatar (no sensitive data) |
| Add flow | `POST /friends/request` → creates a pending request. Other user accepts/rejects. **Mutual friendship required for proximity alerts.** |

### 2.2 Spatial Tracking (Server-Side)

**Goal:** Detect when two mutual friends are within 50m–100m of each other.

| Component | Detail |
|-----------|--------|
| Client ping | Android foreground service sends `POST /location/ping` with `{lat, lng}` every ~30s |
| Server ingestion | `GEOADD proximity:locations <lng> <lat> <user_id>` in Redis |
| TTL / Staleness | Each ping also sets `SETEX proximity:alive:<user_id> 300 1`. Users not pinged in 5 min are considered offline. |
| Proximity check | On each ping, run `GEOSEARCH proximity:locations FROMMEMBER <user_id> BYRADIUS 100 m ASC`. Filter results to only **mutual friends** (checked against PostgreSQL friendship table, cached in Redis). |
| Notification | If a nearby mutual friend is found AND a cooldown period has passed (30 min default), send FCM push to both users. |
| Cooldown | `SETEX proximity:cooldown:<sorted_pair_key> 1800 1` — prevents notification spam for the same friend pair. |

**Why server-side, not client-side?**
- Prevents spoofing (server validates all distances)
- Clients don't need to know friends' exact coordinates (privacy)
- Single source of truth for distance calculation

### 2.3 Database Schema (PostgreSQL)

```sql
-- Users table
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name  VARCHAR(50)  NOT NULL,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    friend_code   VARCHAR(12)  NOT NULL UNIQUE,  -- e.g., "PROX-A7K2B3F1"
    fcm_token     TEXT,                           -- Firebase device token
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Friend relationships (mutual/bidirectional)
CREATE TABLE friendships (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    friend_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      VARCHAR(20) NOT NULL DEFAULT 'pending',  -- pending | accepted | blocked
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(user_id, friend_id)
);

-- Index for fast friend lookups
CREATE INDEX idx_friendships_user   ON friendships(user_id, status);
CREATE INDEX idx_friendships_friend ON friendships(friend_id, status);
```

### 2.4 Redis Key Layout

| Key Pattern | Type | Purpose | TTL |
|-------------|------|---------|-----|
| `proximity:locations` | Geo Set | All active user positions | Entries are stale-checked via alive keys |
| `proximity:alive:<user_id>` | String | Heartbeat — user is actively pinging | 300s |
| `proximity:cooldown:<user_a>:<user_b>` | String | Notification cooldown (sorted user IDs) | 1800s |
| `proximity:friends:<user_id>` | Set | Cached set of mutual friend IDs | 600s |

### 2.5 API Endpoints (Planned)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/auth/register` | Register with email/password, generates friend code | No |
| `POST` | `/auth/login` | Returns JWT access token | No |
| `GET` | `/users/me` | Get current user profile + friend code | Yes |
| `GET` | `/friends/lookup` | Look up a user by friend code | Yes |
| `POST` | `/friends/request` | Send a friend request | Yes |
| `POST` | `/friends/respond` | Accept or reject a friend request | Yes |
| `GET` | `/friends/list` | List all friends + pending requests | Yes |
| `POST` | `/location/ping` | Send current lat/lng, triggers proximity check | Yes |

---

## 3. Completed Milestones

- [x] **Session 1:** Architecture design & tech stack selection
- [x] **Session 1:** Backend project structure initialized (`backend/app/{api,models,services,core}`)
- [x] **Session 1:** `requirements.txt`, `.env.example`, `.gitignore` created
- [x] **Session 1:** `AI_HANDOFF.md` created with full architecture plan
- [x] **Session 2:** `core/config.py` — Pydantic settings from `.env`
- [x] **Session 2:** `core/database.py` — Async SQLAlchemy engine + session dependency
- [x] **Session 2:** `core/redis.py` — Redis connection pool with lifecycle management
- [x] **Session 2:** `core/security.py` — JWT creation/verification + bcrypt password hashing
- [x] **Session 2:** `core/dependencies.py` — `get_current_user` JWT auth dependency
- [x] **Session 2:** `models/user.py` — User + Friendship SQLAlchemy models
- [x] **Session 2:** `api/auth.py` — Register (with friend code gen), Login, /me endpoints
- [x] **Session 2:** `main.py` — FastAPI app with lifespan, CORS, health check
- [x] **Session 2:** Alembic initialized with async `env.py` for migrations
- [x] **Session 2:** App import verified — all 8 routes load successfully

---

## 4. Current State & Bugs

**State:** Core backend infrastructure and auth system are fully coded. The FastAPI app loads all routes correctly. However, the server cannot be fully started yet because **PostgreSQL and Redis must be running locally** (or via Docker).

**Prerequisites to run:**
1. Install & start PostgreSQL 15+, create database `proximity_db` and user `proximity_user`
2. Install & start Redis 7+
3. Copy `.env.example` → `.env` and fill in real values
4. Run `alembic upgrade head` to create tables
5. Run `uvicorn app.main:app --reload`

**Bugs / Blockers:** None — all code compiles and imports successfully.

---

## 5. Next Immediate Steps

1. **Session 3a — Friends API:** Create `api/friends.py` with endpoints: `GET /friends/lookup?code=...`, `POST /friends/request`, `POST /friends/respond`, `GET /friends/list`. These use the `friendships` table.

2. **Session 3b — Location & Proximity Service:** Create `api/location.py` (`POST /location/ping`) and `services/proximity.py` (Redis `GEOADD`/`GEOSEARCH` logic + mutual friend filtering + notification cooldown).

---

## 6. Environment Details

### Required Software
| Tool | Min Version |
|------|-------------|
| Python | 3.11+ |
| PostgreSQL | 15+ |
| Redis | 7.0+ |
| Android Studio | Hedgehog+ |

### API Keys / Secrets (use dummy values for dev)
| Secret | Location | Value |
|--------|----------|-------|
| `JWT_SECRET` | `backend/.env` | `change-me-to-a-random-secret` |
| Firebase Service Account | `backend/firebase-service-account.json` | Download from Firebase Console |
| `DATABASE_URL` | `backend/.env` | `postgresql+asyncpg://proximity_user:your_password@localhost:5432/proximity_db` |
| `REDIS_URL` | `backend/.env` | `redis://localhost:6379/0` |

### Project Directory Structure
```
proximity/
├── AI_HANDOFF.md               ← This file
├── backend/
│   ├── .env.example
│   ├── .gitignore
│   ├── requirements.txt
│   ├── alembic.ini             ← ✅ Alembic config
│   ├── alembic/
│   │   ├── env.py              ← ✅ Async migration runner
│   │   ├── script.py.mako
│   │   └── versions/           ← (Run alembic revision --autogenerate)
│   └── app/
│       ├── __init__.py
│       ├── main.py             ← ✅ FastAPI entry point + lifespan
│       ├── api/
│       │   ├── __init__.py
│       │   ├── auth.py         ← ✅ Register / Login / Me
│       │   ├── friends.py      ← (Planned) Friend code lookup, requests
│       │   └── location.py     ← (Planned) Location ping + proximity check
│       ├── models/
│       │   ├── __init__.py
│       │   └── user.py         ← ✅ User + Friendship models
│       ├── services/
│       │   ├── __init__.py
│       │   ├── proximity.py    ← (Planned) Redis GEOSEARCH logic
│       │   └── notification.py ← (Planned) FCM push sender
│       └── core/
│           ├── __init__.py
│           ├── config.py       ← ✅ Pydantic settings
│           ├── database.py     ← ✅ Async SQLAlchemy setup
│           ├── dependencies.py ← ✅ get_current_user JWT dependency
│           ├── redis.py        ← ✅ Redis connection pool
│           └── security.py     ← ✅ JWT + password hashing
└── android/                    ← (Future) Kotlin/Jetpack Compose client
```
