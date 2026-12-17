"""FastAPI app: JSON endpoints over the core, SSE chat, and the built UI."""

import threading
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from server.agent.adapters import Adapter
from server.agent.routing import RoutingStatus
from server.config import Config
from server.flags import is_on
from server.jobs import account_ids, for_each_account
from server.store.db import Db
from server.voice.transcribe import Transcriber, build_transcriber


class SPAStatic(StaticFiles):
    """Serve the built UI; unknown paths get index.html so client-side routes survive a reload."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code == 404 and not (path == "api" or path.startswith("api/")):
                return await super().get_response("index.html", scope)
            raise


UPLOAD_LIMIT = 5 * 10 * 1024 * 1024 + 1024 * 1024  # five files of 10 MB plus form overhead
# The onboarding send also carries up to five 60k memory pastes and the basics.
UPLOAD_PATHS = {
    "/api/intake/onboarding": UPLOAD_LIMIT + 5 * 60_000 + 64 * 1024,
    "/api/voice/transcribe": 10 * 1024 * 1024 + 64 * 1024,  # voice.MAX_AUDIO plus form overhead
    "/api/attachments": 10 * 1024 * 1024 + 64 * 1024,  # attachments MAX_BYTES plus form overhead
}
SECURITY_HEADERS = {
    # blob: for previews of photos picked in the composer (flag attachments); made by the page
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}
UI_DIST = Path(__file__).resolve().parents[2] / "ui" / "dist"


def create_app(
    cfg: Config,
    adapter_factory: Callable[[], Adapter],
    approval_timeout: float = 600.0,
    start_scheduler: bool = False,
    extraction_factory: Callable[[], Adapter] | None = None,
    loop_factory: Callable[[], Adapter] | None = None,
    classification_factory: Callable[[], Adapter] | None = None,
    transcriber_factory: Callable[[Config], Transcriber] | None = None,
    routing: RoutingStatus | None = None,
) -> FastAPI:
    from server.auth.middleware import require_session
    from server.tracing import traced_factory

    from . import (
        activity,
        attachments,
        auth,
        chat,
        conversations,
        feedback,
        google,
        intake,
        loops,
        onboarding,
        pending,
        voice,
    )
    from . import settings as settings_api
    from .approvals import ApprovalBroker

    # One factory per task category (config.JOB_CATEGORY); a missing one uses the chat model.
    adapter_factory = traced_factory(cfg, adapter_factory, "chat")
    extraction_factory = traced_factory(cfg, extraction_factory, "extraction") or adapter_factory
    loop_factory = traced_factory(cfg, loop_factory, "reasoning") or adapter_factory
    classification_factory = (
        traced_factory(cfg, classification_factory, "classification") or adapter_factory
    )
    jobs = _jobs(cfg, extraction_factory) if start_scheduler else []
    run_loops = start_scheduler and is_on(cfg, "loops")
    if run_loops:
        from server.scheduler import ScheduledJob

        jobs.append(ScheduledJob("loop_watchdog", {"trigger": "interval", "minutes": 15},
                                 for_each_account(cfg, _watch, "loop_watchdog")))  # fmt: skip
    lifespan = _lifespan(cfg, jobs, loop_factory if run_loops else None)
    app = FastAPI(title="Ka", docs_url=None, redoc_url=None, lifespan=lifespan)
    allowed = {"127.0.0.1", "localhost", *cfg.ui_hosts}
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(allowed))

    @app.middleware("http")
    async def refuse_cross_site_writes(request, call_next):
        # A page on another site can POST here with a plain fetch; browsers always send Origin.
        # The whole origin must match, port included: another app on localhost is another site.
        origin = request.headers.get("origin")
        writes = request.method not in ("GET", "HEAD", "OPTIONS")
        own = f"{request.url.scheme}://{request.headers.get('host', '')}"
        tailnet = {f"https://{h}" for h in cfg.ui_hosts}
        if writes and origin and origin.rstrip("/") not in {own, *tailnet}:
            return JSONResponse({"detail": "cross-site request refused"}, status_code=403)
        return await call_next(request)

    # Added after the checks above, so it runs before them: no session, no further work.
    app.middleware("http")(require_session)

    @app.middleware("http")
    async def cap_upload_size(request, call_next):
        # Starlette spools a multipart body to disk before the handler runs, so refuse early.
        if request.url.path in UPLOAD_PATHS and request.method == "POST":
            length = request.headers.get("content-length")
            if length is None:
                return JSONResponse({"detail": "content-length required"}, status_code=411)
            try:
                size = int(length)
            except ValueError:
                return JSONResponse({"detail": "bad content-length"}, status_code=400)
            if size > UPLOAD_PATHS[request.url.path]:
                return JSONResponse({"detail": "upload is too large"}, status_code=413)
        return await call_next(request)

    # Added last, so it wraps every response, including the refusals above.
    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    boot = Db.system(cfg.db_path)  # create the schema once; request connections skip it
    boot.fail_interrupted_intake_jobs()  # a restart killed any running job's thread
    if boot.conn.execute("select 1 from users limit 1").fetchone():
        boot.set_state("signup_closed", "1")  # installs from before the marker existed
    boot.conn.close()
    app.state.cfg = cfg
    app.state.routing = routing
    app.state.adapter_factory = adapter_factory
    app.state.loop_factory = loop_factory
    app.state.classification_factory = classification_factory
    app.state.transcriber_factory = transcriber_factory or (lambda c: build_transcriber(c.voice))
    app.state.broker = ApprovalBroker()
    app.state.approval_timeout = approval_timeout
    app.state.running = set()
    app.state.lock = threading.Lock()  # guards the running-turns set and counts
    app.state.turns_by_user = {}  # user id -> chat turns running now
    app.state.google_auths = {}  # user_id -> GoogleAuth, see api/google.py
    app.state.limits = {}  # sign-up and login limiters, see api/auth.py
    app.state.on_user_created = lambda user_id: None  # loops add their built-in tasks here
    for module in (
        auth,
        conversations,
        pending,
        activity,
        settings_api,
        chat,
        intake,
        onboarding,
        loops,
        google,
        voice,
        feedback,
        attachments,
    ):
        app.include_router(module.router, prefix="/api")
    if UI_DIST.is_dir():
        app.mount("/", SPAStatic(directory=UI_DIST, html=True), name="ui")
    return app


def _jobs(cfg: Config, adapter_factory) -> list:
    from server.finance.drive_inbox import drive_job
    from server.scheduler import ScheduledJob, nightly_job

    jobs = [ScheduledJob("session_purge", {"trigger": "interval", "hours": 1},
                         lambda: _purge_sessions(cfg))]  # fmt: skip
    if is_on(cfg, "nightly_extraction"):
        # Every extraction.every_hours, for every account: each one catches up to its own local
        # yesterday, so the day ends in the person's time zone. The first run is the start-up catch-up.
        nightly = for_each_account(
            cfg,
            lambda u: nightly_job(u, adapter_factory).run(),
            "nightly_extraction",
        )
        jobs += [
            ScheduledJob(
                "nightly_extraction",
                {"trigger": "interval", "hours": cfg.extraction.every_hours},
                nightly,
            ),
            ScheduledJob("catch_up", {"trigger": "date"}, nightly),
        ]
    # With loops on, the statement import loop owns the Drive folder; the old job stays for "off".
    if is_on(cfg, "google") and cfg.google is not None and not is_on(cfg, "loops"):
        jobs.append(
            ScheduledJob(
                "drive_sync",
                {"trigger": "interval", "minutes": 30},
                for_each_account(cfg, lambda u: drive_job(u).run(), "drive_sync_job"),
            )
        )
    return jobs


def _purge_sessions(cfg: Config) -> None:
    from datetime import datetime

    from server.auth.sessions import purge_expired

    db = Db.system(cfg.db_path)
    try:
        purge_expired(db, datetime.now())
    finally:
        db.conn.close()


def _watch(ucfg: Config) -> None:
    from server.loops.service import watchdog

    watchdog(ucfg, ucfg.user_id)


def _start_loops(app, scheduler, cfg: Config, loop_factory) -> None:
    """Schedule every user's tasks and keep them in sync while the server runs."""
    from datetime import datetime

    from server.loops import triggers
    from server.loops.builtin import ensure_builtin_tasks
    from server.loops.service import scheduled
    from server.loops.tasks import TaskStore

    loops = triggers.LoopScheduler(
        scheduler, cfg, lambda user, task_id: scheduled(cfg, user, task_id, loop_factory)
    )
    triggers.ACTIVE = loops

    def added(user: str) -> None:
        db = Db(cfg.db_path, user)
        try:
            ensure_builtin_tasks(TaskStore(db), datetime.now())
        finally:
            db.conn.close()
        loops.sync(user)

    for user in account_ids(cfg):
        added(user)
    app.state.on_user_created = added
    app.state.loops = loops


def _lifespan(cfg: Config, jobs: list, loop_factory=None):
    from contextlib import asynccontextmanager

    from server.scheduler import start_scheduler
    from server.tracing import setup_tracing, shutdown_tracing

    @asynccontextmanager
    async def lifespan(_app):
        traced = setup_tracing(cfg)
        scheduler = start_scheduler(jobs) if jobs else None
        if scheduler is not None and loop_factory is not None:
            _start_loops(_app, scheduler, cfg, loop_factory)
        try:
            yield
        finally:
            from server.loops import triggers

            triggers.ACTIVE = None
            if scheduler is not None:
                scheduler.shutdown(wait=False)
            if traced:
                shutdown_tracing()

    return lifespan
