"""
Proximity Backend — FastAPI Application Entry Point.

Run with: uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.core.redis import close_redis, init_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown of shared resources."""
    # ── Startup ──
    print("🚀 Starting Proximity Backend...")
    try:
        await init_redis()
        print("✅ Redis connected")
    except Exception as e:
        print(f"⚠️  Redis connection failed (non-fatal for auth-only testing): {e}")

    yield

    # ── Shutdown ──
    await close_redis()
    print("🛑 Proximity Backend shut down.")


app = FastAPI(
    title="Proximity API",
    description="Backend for the Proximity-Based Friend Alert App",
    version="0.1.0",
    lifespan=lifespan,
)

# ── CORS (allow Android client + dev tools) ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──
app.include_router(auth_router)


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok", "service": "proximity-api"}
