"""Main entrypoint for the GYMBROS API."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from access_log import hide_secret_queries
from controller import general
from dependencies import engine, logger, settings, run_digest_loop
from routes import (
    admin,
    agent,
    api_keys,
    auth,
    avatars,
    catalog,
    climb,
    compete,
    crew,
    crews,
    email,
    feed,
    feedback,
    gyms,
    steps,
    mcp,
    me,
    notifications,
    places,
    rules,
    whats_new,
    workouts,
)
from routes.errors import handle_domain_error
from services.errors import DomainError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Migrate (dev only), then dispose of the engine's connection pool on shutdown."""
    logger.info("Starting gymbros-api (env=%s)...", settings.app_env)
    if settings.run_migrations_on_startup:
        # Imported here: Alembic costs ~5 MB per process, and production migrates before uvicorn.
        from db.migrate import run_migrations  # pylint: disable=import-outside-toplevel

        await asyncio.to_thread(run_migrations)
        logger.info("Database migrated to head")
    digests = asyncio.create_task(run_digest_loop()) if settings.email_scheduler_enabled else None
    yield
    if digests is not None:
        digests.cancel()
    logger.info("Shutting down gymbros-api...")
    await engine.dispose()


hide_secret_queries()

# Docs under /api, so the nginx and Vite proxies reach them like any other route.
_DOCS = settings.api_docs_enabled
app: FastAPI = FastAPI(
    title="gymbros-api",
    description=(
        "GYMBROS: workouts, scoring and the ATUS Climb leaderboard.\n\n"
        "**Signing in.** Routes with a lock need a session, and sessions come from Google sign-in. "
        "In a browser that's signed in to the app, requests from this page already carry it. "
        "Anywhere else, copy the value of your `gymbros_session` cookie (dev tools → Application "
        "→ Cookies) and paste it under **Authorize** → *session token*. You get exactly what "
        "that account can do; admin routes still need an admin account."
    ),
    lifespan=lifespan,
    docs_url="/api/docs" if _DOCS else None,
    redoc_url="/api/redoc" if _DOCS else None,
    openapi_url="/api/openapi.json" if _DOCS else None,
)

# Root and health at `/` for the container HEALTHCHECK; the same router under `/api` for the
# browser, which only ever reaches the API through the nginx (or Vite) `/api` proxy.
app.include_router(general.router)
app.include_router(general.router, prefix="/api", include_in_schema=False)
app.add_exception_handler(DomainError, handle_domain_error)

app.include_router(auth.router, prefix="/api")
app.include_router(rules.router, prefix="/api")
app.include_router(places.router, prefix="/api")
app.include_router(steps.router, prefix="/api")
app.include_router(email.router, prefix="/api")
app.include_router(feedback.router, prefix="/api")
app.include_router(avatars.router, prefix="/api")
app.include_router(whats_new.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(gyms.router, prefix="/api")
app.include_router(api_keys.router, prefix="/api")
app.include_router(me.router, prefix="/api")
app.include_router(agent.router, prefix="/api")
app.include_router(mcp.router, prefix="/api")
app.include_router(crews.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(workouts.router, prefix="/api")
app.include_router(crew.router, prefix="/api")
app.include_router(climb.router, prefix="/api")
app.include_router(feed.router, prefix="/api")
app.include_router(notifications.router, prefix="/api")
app.include_router(compete.router, prefix="/api")
