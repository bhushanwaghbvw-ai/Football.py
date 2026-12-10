from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes import (
    auth,
    branches,
    grounds_teams,
    health,
    match_operations,
    matches,
    tournaments,
    users,
)


settings = get_settings()

app = FastAPI(
    title="AQM Tournament Scoreboard API",
    version="0.1.0",
    debug=settings.debug,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(branches.router)
app.include_router(grounds_teams.router)
app.include_router(matches.router)
app.include_router(match_operations.router)
app.include_router(tournaments.router)
