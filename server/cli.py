import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from server.agent.adapters import build_adapter
from server.agent.core import AdapterError
from server.chat import chat_loop
from server.config import JOB_CATEGORY, ConfigError, load_config
from server.env import load_env
from server.finance.importer import ImportFailed, commit_import, prepare_import
from server.finance.parser import StatementFormatError
from server.finance.statements import list_statement_files
from server.finance.store import CsvFinanceStore
from server.flags import is_on
from server.intake.approve import approve_bundle, reject_bundle
from server.integrations.data_repo.loader import DataRepoError, load_data
from server.memory.extract import extract_memories
from server.memory.pending import PendingError, approve_pending, reject_pending
from server.store.db import Db

CHECKS_RUN = 4


_USER: str | None = None  # --user USERNAME; default: the only account


def _cfg():
    """The config as seen by the account the command runs for."""
    from server.store.db import Db
    from server.users import resolve_user, user_config

    base = load_config()
    db = Db.system(base.db_path)
    try:
        return user_config(base, resolve_user(db, _USER))
    finally:
        db.conn.close()


def _catalog(cfg):
    """The model catalogue as last saved by ka serve; nothing is fetched."""
    from server.integrations.openrouter_catalog import Catalog

    catalog = Catalog(cfg.model_catalog_path)
    catalog.load()
    return catalog


def _check(_args: argparse.Namespace) -> int:
    """With --user, that account's data; without it, every account's, one line each. Configured
    OpenRouter models the saved catalogue lacks are a warning: they run with no thinking control,
    no image support and no fallback filtering."""
    from server.integrations.openrouter_catalog import configured_openrouter_ids
    from server.store.db import Db
    from server.users import user_config

    base = load_config()
    catalog = _catalog(base)
    missing = [m for m in configured_openrouter_ids(base) if catalog.raw(m) is None]
    if missing:
        print(f"warning: not in the model catalogue (ka serve fetches it): {', '.join(missing)}")
    if _USER:
        load_data(_cfg().data_repo)
        print("ok: 11 files")
        return 0
    db = Db.system(base.db_path)
    try:
        accounts = db.conn.execute("select id, username from users order by username").fetchall()
    finally:
        db.conn.close()
    if not accounts:
        print("ok: config valid; no accounts yet: sign up in the app")
        return 0
    failed = 0
    for user_id, username in accounts:
        try:
            load_data(user_config(base, user_id).data_repo)
            print(f"ok: {username}")
        except Exception as e:  # noqa: BLE001  report every account, then fail once
            failed += 1
            print(f"error: {username}: {e}")
    return 1 if failed else 0


def _confirm(question: str) -> bool:
    try:
        return input(question).strip().lower() == "y"
    except EOFError:  # no terminal attached: treat as no
        return False


def _import(args: argparse.Namespace) -> int:
    cfg = _cfg()
    store = CsvFinanceStore(cfg.finance_dir, cfg.user_id)
    p = prepare_import(Path(args.path).expanduser(), load_data(cfg.data_repo), store)
    s = p.statement
    print(f"account {s.account}  period {s.period_start} to {s.period_end}")
    print(
        f"rows {len(p.transactions)}  withdrawals {s.total_withdrawals}  deposits {s.total_deposits}"
    )
    if p.failures:
        for f in p.failures:
            print(f"check failed: {f.check} row {f.row_number}: {f.message}")
        print("nothing written")
        return 1
    print(f"checks: {CHECKS_RUN} passed")
    if p.unknown_types:
        print("unknown types:", "; ".join(p.unknown_types))
    if p.unknown_merchants:
        print(f"uncategorised merchants: {len(p.unknown_merchants)}")
    if p.unlinked:
        print("unlinked corrections:", ", ".join(p.unlinked))
    if p.already_imported:
        print(f"already imported: {s.statement_id}")
        return 0
    if not args.yes and not _confirm(f"Write {len(p.transactions)} rows? [y/N] "):
        print("declined, nothing written")
        return 0
    print(f"written: {commit_import(p, store)} rows")
    if is_on(cfg, "google"):
        print("sheet: copied" if _push_sheet(cfg) else "sheet: not copied (see ka google status)")
    _queue_suggestions(cfg, store, p.unknown_merchants, p.unknown_types)
    return 0


def _queue_suggestions(cfg, store, merchants: list[str], types: list[str]) -> int:
    from server.finance.suggest import (
        not_pending,
        queue_suggestions,
        suggest_categories,
        suggest_types,
    )

    load_env()
    db = Db(cfg.db_path, cfg.user_id)
    merchants = not_pending(db, merchants)
    if not merchants and not types:
        print("nothing to suggest")
        return 0
    try:
        adapter = build_adapter(cfg.model_for(JOB_CATEGORY["category_suggestions"]))
        cats = suggest_categories(merchants, load_data(cfg.data_repo), adapter)
        tags = suggest_types(types, adapter)
    except (AdapterError, ConfigError) as e:
        print(f"suggestions skipped: {e}")
        return 1
    n = queue_suggestions(db, cats, tags, "import", datetime.now())
    print(f"queued {len(cats)} category and {len(tags)} type suggestion(s) in {n} card(s)")
    return 0


def _suggest(_args: argparse.Namespace) -> int:
    from server.finance.suggest import uncategorised

    cfg = _cfg()
    store = CsvFinanceStore(cfg.finance_dir, cfg.user_id)
    return _queue_suggestions(cfg, store, uncategorised(store), [])


def _push_sheet(cfg) -> bool:
    from server.finance.sheet_copy import push_from_config

    return push_from_config(cfg)


def _sheet(_args: argparse.Namespace) -> int:
    cfg = _cfg()
    if not is_on(cfg, "google"):
        print("error: flag google is off in config.yaml")
        return 2
    ok = _push_sheet(cfg)
    print("sheet: copied" if ok else "sheet: not copied (see ka google status)")
    return 0 if ok else 1


def _google_probe(cfg, auth) -> int:
    from server.integrations.google.drive import ApiDrive
    from server.integrations.google.oauth import require_drive, require_sheet

    creds = auth.credentials()
    files = ApiDrive(creds).list_pdfs(require_drive(cfg))
    print(f"statements folder: {len(files)} PDF(s)")
    for f in files:
        print(f"  {f.name}")
    from googleapiclient.discovery import build

    sheet = build("sheets", "v4", credentials=creds, cache_discovery=False).spreadsheets()
    title = sheet.get(spreadsheetId=require_sheet(cfg), fields="properties.title").execute()
    print(f"sheet: {title['properties']['title']}")
    return 0


def _google(args: argparse.Namespace) -> int:
    from server.integrations.google.oauth import GoogleAuthError, auth_for

    cfg = _cfg()
    if not is_on(cfg, "google"):
        print("error: flag google is off in config.yaml")
        return 2
    try:
        auth = auth_for(cfg)
        if args.action == "login":
            auth.login_console()
        if args.action == "probe":
            return _google_probe(cfg, auth)
        email = auth.email()
        if email:
            Db(cfg.db_path, cfg.user_id).set_state("google_email", email)
        print(f"connected: {email or 'yes'}" if auth.connected() else "not connected")
    except GoogleAuthError as e:
        print(f"error: {e}")
        return 1
    return 0


def _statements(_args: argparse.Namespace) -> int:
    cfg = _cfg()
    for f in list_statement_files(cfg, CsvFinanceStore(cfg.finance_dir, cfg.user_id)):
        print(f"{'imported' if f.imported else 'new':9}{f.name}")
    return 0


def _chat(args: argparse.Namespace) -> int:
    load_env()
    cfg = _cfg()
    which = "local" if args.local else "chat"
    if which not in cfg.models:
        print(f"error: no models.{which} in config.yaml")
        return 2
    from server.tracing import TracedAdapter, setup_tracing, shutdown_tracing

    adapter = build_adapter(cfg.models[which], capabilities=_catalog(cfg).capabilities)
    if setup_tracing(cfg):
        adapter = TracedAdapter(adapter, "chat")
    try:
        chat_loop(cfg, adapter, resume=args.resume)
    finally:
        shutdown_tracing()
    return 0


def _serve(args: argparse.Namespace) -> int:
    import logging

    import uvicorn

    from server.agent.routing import build_job_factories
    from server.api.app import create_app

    # Ka's own INFO lines (model fallbacks, job timings) reach stderr, so journald keeps them.
    # httpx logs every outgoing URL at INFO, search queries included: keep it at WARNING.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpx2", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    load_env()
    cfg = load_config()
    mode = args.mode or cfg.model_mode
    if mode != "vendor" and not is_on(cfg, "local_models"):
        print("error: --mode needs flag local_models in config.yaml")
        return 2
    if mode != "local_only" and "chat" not in cfg.models:
        print("error: no models.chat in config.yaml")
        return 2
    catalog = _catalog(cfg)
    factories, routing, cfg = build_job_factories(
        cfg, mode, args.port, capabilities=catalog.capabilities
    )
    local = routing.as_dict()["local"]
    print(f"models: {mode}" + (f"; local: {local['model']} at {local['base_url']}" if local else ""))
    app = create_app(
        cfg,
        factories["chat"],
        start_scheduler=True,
        extraction_factory=factories["nightly_extraction"],
        loop_factory=factories["loops"],
        classification_factory=factories["category_suggestions"],
        routing=routing,
        catalog=catalog,
    )
    # One place reads X-Forwarded-For: uvicorn, trusting only the local tailnet proxy. It takes the
    # proxy's own (last) entry, so a client cannot pick its address; client_ip then sees that address.
    uvicorn.run(
        app, host="127.0.0.1", port=args.port, proxy_headers=True, forwarded_allow_ips="127.0.0.1"
    )
    return 0


def _intake(args: argparse.Namespace) -> int:
    import shutil
    import tempfile

    from server.intake.runner import run_documents_job, run_memory_job

    load_env()
    cfg = _cfg()
    if "chat" not in cfg.models:
        print("error: no models.chat in config.yaml")
        return 2
    if not args.files and not args.memory:
        print("error: give document files, or --memory FILE")
        return 2
    adapter = build_adapter(cfg.models["chat"])  # same model as the web onboarding
    db = Db(cfg.db_path, cfg.user_id)
    if db.running_intake_job():
        print("error: another intake job is running")
        return 1
    jobs = []
    if args.files:
        job = db.new_intake_job("documents", datetime.now())
        tmp = Path(tempfile.mkdtemp(prefix="ka-intake-"))
        copies = []
        for f in args.files:  # the runner deletes its inputs, so never hand it the originals
            copies.append(Path(shutil.copy(f, tmp / Path(f).name)))
        run_documents_job(job, copies, cfg, adapter)
        jobs.append(job)
    if args.memory:
        names = args.source or []
        if len(names) not in (0, len(args.memory)):
            print("error: give one --source per --memory file, in the same order")
            return 2
        sources = [
            (names[n] if names else "assistant", Path(f).read_text())
            for n, f in enumerate(args.memory)
        ]
        job = db.new_intake_job("memory", datetime.now())
        run_memory_job(job, sources, cfg, adapter)
        jobs.append(job)
    code = 0
    for job in jobs:
        got = db.get_intake_job(job)
        if got.status == "failed":
            print(f"failed: {got.message}")
            code = 1
            continue
        print(f"queued {got.result['cards']} card(s)")
        for w in got.result["warnings"]:
            print(f"  warning: {w}")
        for s in got.result["skipped"]:
            print(f"  skipped: {s}")
    return code


def _extract(args: argparse.Namespace) -> int:
    load_env()
    cfg = _cfg()
    day = date.fromisoformat(args.date) if args.date else date.today()
    if args.log:  # what each chat sent and got back; reads the DB only, so --local is moot
        for r in Db(cfg.db_path, cfg.user_id).extraction_log(day):
            print(f"== {r.conversation_id} {r.at} {r.status}: {r.found} found, {r.queued} queued,"
                  f" {r.known} known, {r.dropped} dropped")  # fmt: skip
            print(f"-- in:\n{r.input}\n-- out:\n{r.output}\n")
        return 0
    if args.local and "local" not in cfg.models:
        print("error: no models.local in config.yaml")
        return 2
    try:
        done = extract_memories(
            day,
            Db(cfg.db_path, cfg.user_id),
            load_data(cfg.data_repo),
            build_adapter(
                cfg.models["local"] if args.local else cfg.model_for(JOB_CATEGORY["nightly_extraction"])
            ),
            datetime.now(),
        )
    except (AdapterError, ConfigError) as e:
        print(f"error: {e}")
        return 1
    print(f"{day}: {done.summary()}")
    return 0


def _pending(args: argparse.Namespace) -> int:
    cfg = _cfg()
    db = Db(cfg.db_path, cfg.user_id)
    if args.action is None:
        old = {e.id: e.text for e in load_data(cfg.data_repo).memory.entries}
        for item in db.list_pending():
            p = item.payload
            if item.kind == "bundle":
                print(
                    f"{item.id:>3}  [{p['section']}] {p['title']}"
                    + (f"  BLOCKED: {p['blocked']}" if p.get("blocked") else "")
                )
                for it in p["items"]:
                    print(f"       - {it['label']}  ({it['detail']})")
                continue
            if item.kind == "statement":  # Drive imports are decided in the web Pending screen
                print(
                    f"{item.id:>3}  [statement] {p['file']}, {p['account']}, {p['rows']} rows (approve in the app)"
                )
                continue
            print(f"{item.id:>3}  [{p['type']}] {p['text']}")
            if p.get("replaces"):
                print(f"     replaces {p['replaces']}: {old.get(p['replaces'], '?')}")
        return 0
    try:
        item = db.get_pending(args.id)
        if (
            item is not None and item.kind == "statement"
        ):  # the app's reject also removes the downloaded PDF
            raise PendingError(
                "statement cards are approved or rejected in the app's Pending screen"
            )
        bundle = item is not None and item.kind == "bundle"
        if args.action == "approve":
            if bundle:
                print(
                    approve_bundle(
                        args.id,
                        None,
                        cfg.data_repo,
                        db,
                        date.today(),
                        CsvFinanceStore(cfg.finance_dir, cfg.user_id),
                    )
                )
            else:
                print(approve_pending(args.id, cfg.data_repo, db, date.today()))
        else:
            reject_bundle(args.id, db) if bundle else reject_pending(args.id, db)
            print(f"rejected {args.id}")
    except PendingError as e:
        print(f"error: {e}")
        return 1
    return 0


def _loops(args: argparse.Namespace) -> int:
    from server.loops.runner import PAUSED
    from server.loops.tasks import TaskStore
    from server.store.db import Db

    cfg = _cfg()
    db = Db(cfg.db_path, cfg.user_id)
    store = TaskStore(db)
    if args.action in ("pause", "resume"):
        db.set_state(PAUSED, "1" if args.action == "pause" else "0")
        print("all loops paused" if args.action == "pause" else "loops resumed")
        return 0
    if args.action == "run":
        if not args.id or store.get(args.id) is None:
            print("error: give a task id from ka loops list")
            return 2
        from server.loops.service import execute

        load_env()
        lookup = _catalog(cfg).capabilities
        execute(
            load_config(), cfg.user_id, args.id,
            lambda: build_adapter(cfg.model_for(JOB_CATEGORY["loops"]), capabilities=lookup),
        )  # fmt: skip
        run = store.runs(args.id, 1)[0]
        print(f"{run.status} {run.reason} {run.result}")
        return 0
    paused = db.get_state(PAUSED) == "1"
    print(
        f"loops {'paused' if paused else 'running'}"
    )
    for t in store.all():
        last = store.runs(t.id, 1)
        tail = f"{last[0].status} at {last[0].started_at[:16]}" if last else "never run"
        print(f"{t.id}  {t.status:<6} {t.mode:<6} {t.name}  ({tail})")
    return 0


def _users(args: argparse.Namespace) -> int:
    from getpass import getpass

    from server.auth.passwords import hash_password
    from server.auth.users import MIN_PASSWORD
    from server.store.db import Db
    from server.users import UserError, resolve_user

    db = Db.system(load_config().db_path)
    try:
        if args.action == "list":
            for name, created in db.conn.execute(
                "select username, created_at from users order by created_at"
            ):
                print(f"{name}  (since {created[:10]})")
            return 0
        user_id = resolve_user(db, args.username)
        if args.action == "delete":
            from server.auth.users import delete_user
            from server.users import user_root

            if input(f"type {args.username} to delete the account: ").strip() != args.username:
                raise UserError("not deleted")
            delete_user(db, user_id)
            print(f"deleted {args.username}: account, sessions and database rows")
            print(f"their files stay in {user_root(load_config(), user_id)}; restart ka serve")
            return 0
        password = getpass("new password: ")
        if len(password) < MIN_PASSWORD:
            raise UserError(f"password: at least {MIN_PASSWORD} characters")
        if getpass("again: ") != password:
            raise UserError("the passwords differ")
        with db.conn:
            db.conn.execute(
                "update users set password_hash=? where id=?", (hash_password(password), user_id)
            )
            db.conn.execute("delete from sessions where user_id=?", (user_id,))
        print(f"password set for {args.username}; their sessions are signed out")
        return 0
    finally:
        db.conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ka")
    parser.add_argument("--user", metavar="USERNAME", help="account to act as (default: the only one)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate the data repo").set_defaults(func=_check)
    imp = sub.add_parser("import", help="import a statement PDF")
    imp.add_argument("path")
    imp.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    imp.set_defaults(func=_import)
    sub.add_parser("statements", help="list statement PDFs").set_defaults(func=_statements)
    goo = sub.add_parser("google", help="sign in to Google or show the connection")
    goo.add_argument("action", choices=["login", "status", "probe"])
    goo.set_defaults(func=_google)
    sheet = sub.add_parser("sheet", help="copy finance rows to the Google Sheet")
    sheet.add_argument("action", choices=["push"])
    sheet.set_defaults(func=_sheet)
    sub.add_parser(
        "suggest", help="queue category suggestions for uncategorised rows"
    ).set_defaults(func=_suggest)
    chat = sub.add_parser("chat", help="talk to Ka in the terminal")
    chat.add_argument("--local", action="store_true", help="use the local Ollama model only")
    chat.add_argument("--resume", help="continue a saved conversation id")
    chat.set_defaults(func=_chat)
    serve = sub.add_parser("serve", help="run the web UI on localhost")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument(
        "--mode", choices=["vendor", "local_first", "local_only"], help="override model_mode"
    )
    serve.set_defaults(func=_serve)
    intake = sub.add_parser("intake", help="read a resume or pasted memory into pending cards")
    intake.add_argument("files", nargs="*", help="resume and other documents")
    intake.add_argument(
        "--memory", action="append", help="a memory export file; repeat for each assistant"
    )
    intake.add_argument(
        "--source", action="append", help="assistant name for each --memory, same order"
    )
    intake.set_defaults(func=_intake)
    ext = sub.add_parser("extract", help="queue new memories from a day's chats")
    ext.add_argument("--date", help="YYYY-MM-DD, default today")
    ext.add_argument("--local", action="store_true")
    ext.add_argument("--log", action="store_true", help="show what each chat sent and got back")
    ext.set_defaults(func=_extract)
    pend = sub.add_parser("pending", help="list, approve or reject queued memories")
    pend.add_argument("action", nargs="?", choices=["approve", "reject"])
    pend.add_argument("id", nargs="?", type=int)
    pend.set_defaults(func=_pending)
    loops = sub.add_parser("loops", help="list scheduled tasks, pause or resume all, run one now")
    loops.add_argument(
        "action", nargs="?", choices=["list", "pause", "resume", "run"], default="list"
    )
    loops.add_argument("id", nargs="?")
    loops.set_defaults(func=_loops)
    users = sub.add_parser("users", help="list accounts, set a new password, delete one")
    users.add_argument(
        "action", nargs="?", choices=["list", "reset-password", "delete"], default="list"
    )
    users.add_argument("username", nargs="?")
    users.set_defaults(func=_users)
    args = parser.parse_args(argv)
    if args.command == "users" and args.action != "list" and not args.username:
        parser.error(f"users {args.action} needs a username")
    if args.command == "pending" and args.action and args.id is None:
        parser.error("pending approve|reject needs an id")
    global _USER
    _USER = args.user
    from server.users import UserError

    try:
        return args.func(args)
    except (
        ConfigError, DataRepoError, ImportFailed, StatementFormatError, AdapterError, UserError,
    ) as e:  # fmt: skip
        print(f"error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
