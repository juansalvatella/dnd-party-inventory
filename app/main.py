"""Web de l'inventari compartit."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.db import (
    add_history,
    apply_take,
    delete_item,
    get_coins,
    get_item,
    init_db,
    insert_item,
    list_history,
    list_items,
    session,
    set_coins,
    update_item,
)
from app.logic import (
    Coins,
    InputError,
    coins_token,
    coin_weight_lb,
    format_amount,
    normalize_flags,
    parse_actor,
    parse_decimal,
    parse_int,
    parse_name,
    parse_notes,
    split_coins,
    total_gp,
)
from app.settings import Settings
from app.text import (
    describe_changes,
    format_when,
    summary_add,
    summary_coins,
    summary_delete,
    summary_edit,
    summary_split,
    summary_take,
)

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))

ACTOR_MAX_AGE = 60 * 60 * 24 * 180
SESSION_MAX_AGE = 60 * 60 * 24 * 60
QUANTITY_MESSAGE = "La quantitat ha de ser un enter entre 1 i 9999."
COIN_MESSAGE = "Les monedes han de ser enters entre 0 i 1000000."
PLAYERS_MESSAGE = "El nombre de jugadors ha de ser un enter entre 1 i 20."


@dataclass(frozen=True)
class ItemInput:
    name: str
    quantity: int
    weight_lb: Decimal
    value_gp: Decimal
    notes: str
    is_magic: bool
    requires_attunement: bool
    actor: str


def make_token(password: str) -> str:
    return hmac.new(password.encode(), b"inventari-sessio-v1", hashlib.sha256).hexdigest()


def secrets_equal(left: str, right: str) -> bool:
    left_b = left.encode()
    right_b = right.encode()
    if len(left_b) != len(right_b):
        hmac.compare_digest(left_b, left_b)
        return False
    return hmac.compare_digest(left_b, right_b)


def session_ok(password: str, cookie: str) -> bool:
    return secrets_equal(make_token(password), cookie)


def read_note(request: Request, name: str) -> str:
    raw = request.cookies.get(name, "")
    return unquote(raw) if raw else ""


def plant_note(response: Response, name: str, value: str, *, max_age: int) -> None:
    response.set_cookie(
        name,
        quote(value, safe=""),
        max_age=max_age,
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_note(response: Response, name: str) -> None:
    response.delete_cookie(name, path="/", samesite="lax", httponly=True)


def finish(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


def safe_next(value: str) -> str:
    if (
        not value.startswith("/")
        or value.startswith("//")
        or value.startswith("/\\")
        or "\\" in value
        or "\n" in value
        or "\r" in value
    ):
        return "/"
    return value


def current_path(request: Request) -> str:
    path = request.url.path
    if request.url.query:
        path = f"{path}?{request.url.query}"
    return safe_next(path)


def redirect_to(
    url: str,
    *,
    flash: str | None = None,
    actor: str | None = None,
    touch_actor: bool = False,
) -> RedirectResponse:
    response = RedirectResponse(safe_next(url) if url.startswith("/") else "/", status_code=303)
    if flash:
        plant_note(response, "flash", flash, max_age=30)
    if touch_actor:
        if actor:
            plant_note(response, "actor", actor, max_age=ACTOR_MAX_AGE)
        else:
            clear_note(response, "actor")
    return finish(response)


def render(
    request: Request,
    name: str,
    *,
    status_code: int = 200,
    actor: str | None = None,
    remember: bool = False,
    **context,
):
    if actor is None:
        actor = read_note(request, "actor")
    flash = read_note(request, "flash")
    settings: Settings = request.app.state.settings
    payload = {
        "request": request,
        "actor": actor,
        "campaign": settings.campaign,
        "flash": flash,
        "nav": "",
        "bare": False,
        "locked": bool(settings.password),
        "current_path": current_path(request),
        "error": "",
    }
    payload.update(context)
    response = templates.TemplateResponse(
        request, name, payload, status_code=status_code
    )
    if flash:
        clear_note(response, "flash")
    if remember and actor:
        plant_note(response, "actor", actor, max_age=ACTOR_MAX_AGE)
    return finish(response)


def is_open(path: str) -> bool:
    return path in {"/login", "/health"} or path.startswith("/static/")


async def read_form(request: Request) -> dict[str, str]:
    form = await request.form()
    return {str(key): value for key, value in form.items() if isinstance(value, str)}


def resolve_actor(request: Request, form: dict[str, str]) -> str:
    if "actor" in form:
        return parse_actor(form.get("actor", ""))
    return parse_actor(read_note(request, "actor"))


def present_item(item) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "quantity": item.quantity,
        "weight": format_amount(item.weight_lb),
        "value": format_amount(item.value_gp),
        "line_weight": format_amount(item.weight_lb * item.quantity),
        "line_value": format_amount(item.value_gp * item.quantity),
        "notes": item.notes,
        "is_magic": item.is_magic,
        "requires_attunement": item.requires_attunement,
        "many": item.quantity > 1,
    }


def home_context(conn) -> dict:
    items = list_items(conn)
    coins = get_coins(conn)
    item_weight = sum((item.weight_lb * item.quantity for item in items), Decimal("0"))
    item_value = sum((item.value_gp * item.quantity for item in items), Decimal("0"))
    money_weight = coin_weight_lb(coins)
    return {
        "items": [present_item(item) for item in items],
        "coins": coins,
        "total_gp": format_amount(total_gp(coins)),
        "item_value": format_amount(item_value),
        "item_weight": format_amount(item_weight),
        "coin_weight": format_amount(money_weight),
        "stash_weight": format_amount(item_weight + money_weight),
        "nav": "items",
    }


def render_home(
    request: Request,
    *,
    status_code: int = 200,
    error: str = "",
    actor: str | None = None,
):
    with session(request.app.state.settings) as conn:
        context = home_context(conn)
    context["error"] = error
    return render(request, "index.html", status_code=status_code, actor=actor, **context)


def empty_item_form() -> dict:
    return {
        "name": "",
        "quantity": "1",
        "weight": "",
        "value": "",
        "notes": "",
        "is_magic": False,
        "requires_attunement": False,
    }


def item_form_from_item(item) -> dict:
    return {
        "name": item.name,
        "quantity": str(item.quantity),
        "weight": format_amount(item.weight_lb),
        "value": format_amount(item.value_gp),
        "notes": item.notes,
        "is_magic": item.is_magic,
        "requires_attunement": item.requires_attunement,
    }


def item_form_from_post(form: dict[str, str]) -> dict:
    return {
        "name": form.get("name", ""),
        "quantity": form.get("quantity", ""),
        "weight": form.get("weight", ""),
        "value": form.get("value", ""),
        "notes": form.get("notes", ""),
        "is_magic": form.get("magic") == "si",
        "requires_attunement": form.get("attune") == "si",
    }


def parse_item_form(form: dict[str, str], request: Request) -> ItemInput:
    is_magic, requires_attunement = normalize_flags(
        form.get("magic") == "si",
        form.get("attune") == "si",
    )
    return ItemInput(
        name=parse_name(form.get("name", "")),
        quantity=parse_int(
            form.get("quantity", ""),
            minimum=1,
            maximum=9999,
            message=QUANTITY_MESSAGE,
        ),
        weight_lb=parse_decimal(form.get("weight", ""), "El pes"),
        value_gp=parse_decimal(form.get("value", ""), "El valor"),
        notes=parse_notes(form.get("notes", "")),
        is_magic=is_magic,
        requires_attunement=requires_attunement,
        actor=resolve_actor(request, form),
    )


def parse_coins_form(form: dict[str, str]) -> Coins:
    return Coins(
        cp=parse_int(form.get("cp", ""), minimum=0, maximum=1_000_000, message=COIN_MESSAGE, blank=0),
        sp=parse_int(form.get("sp", ""), minimum=0, maximum=1_000_000, message=COIN_MESSAGE, blank=0),
        ep=parse_int(form.get("ep", ""), minimum=0, maximum=1_000_000, message=COIN_MESSAGE, blank=0),
        gp=parse_int(form.get("gp", ""), minimum=0, maximum=1_000_000, message=COIN_MESSAGE, blank=0),
        pp=parse_int(form.get("pp", ""), minimum=0, maximum=1_000_000, message=COIN_MESSAGE, blank=0),
    )


def render_item_form(
    request: Request,
    *,
    heading: str,
    action: str,
    item: dict,
    error: str = "",
    actor: str | None = None,
    status_code: int = 200,
):
    return render(
        request,
        "item_form.html",
        status_code=status_code,
        actor=actor,
        nav="items",
        heading=heading,
        action=action,
        item=item,
        error=error,
    )


def render_coins(
    request: Request,
    *,
    values: dict[str, object],
    seen: str,
    total: str,
    weight: str,
    error: str = "",
    actor: str | None = None,
    status_code: int = 200,
):
    return render(
        request,
        "coins.html",
        status_code=status_code,
        actor=actor,
        nav="coins",
        values=values,
        seen=seen,
        total_gp=total,
        coin_weight=weight,
        error=error,
    )


def coin_values(coins: Coins) -> dict[str, int]:
    return {"cp": coins.cp, "sp": coins.sp, "ep": coins.ep, "gp": coins.gp, "pp": coins.pp}


def render_split(
    request: Request,
    *,
    players: str,
    electrum: bool,
    error: str = "",
    preview: str = "",
    each_gp: str = "",
    remainder_gp: str = "",
    status_code: int = 200,
    actor: str | None = None,
    remember: bool = False,
):
    with session(request.app.state.settings) as conn:
        coins = get_coins(conn)
    return render(
        request,
        "split.html",
        status_code=status_code,
        actor=actor,
        remember=remember,
        nav="coins",
        coins=coins,
        total_gp=format_amount(total_gp(coins)),
        players=players,
        electrum=electrum,
        error=error,
        preview=preview,
        each_gp=each_gp,
        remainder_gp=remainder_gp,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()
    app = FastAPI(
        title="Inventari de la party",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    init_db(settings)

    @app.middleware("http")
    async def gate(request: Request, call_next):
        configured = request.app.state.settings.password
        if configured and not is_open(request.url.path):
            if not session_ok(configured, request.cookies.get("session", "")):
                return finish(RedirectResponse("/login", status_code=303))
        return finish(await call_next(request))

    @app.exception_handler(404)
    async def not_found(request: Request, _exc: Exception):
        return render(request, "404.html", status_code=404)

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/login")
    def login_form(request: Request):
        configured = request.app.state.settings.password
        if not configured or session_ok(configured, request.cookies.get("session", "")):
            return redirect_to("/")
        return render(request, "login.html", bare=True)

    @app.post("/login")
    async def login(request: Request):
        configured = request.app.state.settings.password
        if not configured:
            return redirect_to("/")
        form = await read_form(request)
        if not secrets_equal(configured, form.get("password", "")):
            return render(
                request,
                "login.html",
                bare=True,
                status_code=401,
                error="La contrasenya no és correcta.",
            )
        response = redirect_to("/")
        plant_note(response, "session", make_token(configured), max_age=SESSION_MAX_AGE)
        return response

    @app.post("/sortir")
    def logout(request: Request):
        target = "/login" if request.app.state.settings.password else "/"
        response = redirect_to(target)
        clear_note(response, "session")
        return response

    @app.post("/qui")
    async def set_who(request: Request):
        form = await read_form(request)
        target = safe_next(form.get("next", "/"))
        try:
            actor = parse_actor(form.get("actor", ""))
        except InputError as exc:
            return redirect_to(target, flash=str(exc))
        return redirect_to(target, actor=actor, touch_actor=True)

    @app.get("/")
    def index(request: Request):
        return render_home(request)

    @app.get("/objectes/nou")
    def new_item_form(request: Request):
        return render_item_form(
            request,
            heading="Afegir objecte",
            action="/objectes",
            item=empty_item_form(),
        )

    @app.post("/objectes")
    async def create_item(request: Request):
        form = await read_form(request)
        try:
            incoming = parse_item_form(form, request)
        except InputError as exc:
            return render_item_form(
                request,
                heading="Afegir objecte",
                action="/objectes",
                item=item_form_from_post(form),
                error=str(exc),
                actor=form.get("actor", ""),
                status_code=400,
            )
        summary = summary_add(incoming.name, incoming.quantity)
        with session(request.app.state.settings) as conn:
            insert_item(
                conn,
                name=incoming.name,
                quantity=incoming.quantity,
                weight_lb=incoming.weight_lb,
                value_gp=incoming.value_gp,
                notes=incoming.notes,
                is_magic=incoming.is_magic,
                requires_attunement=incoming.requires_attunement,
            )
            add_history(conn, incoming.actor, summary)
        return redirect_to(
            "/",
            flash="Objecte afegit.",
            actor=incoming.actor,
            touch_actor=True,
        )

    @app.get("/objectes/{item_id}/editar")
    def edit_item_form(request: Request, item_id: int):
        with session(request.app.state.settings) as conn:
            item = get_item(conn, item_id)
        if item is None:
            raise HTTPException(status_code=404)
        return render_item_form(
            request,
            heading="Editar objecte",
            action=f"/objectes/{item_id}",
            item=item_form_from_item(item),
        )

    @app.post("/objectes/{item_id}")
    async def edit_item(request: Request, item_id: int):
        form = await read_form(request)
        try:
            incoming = parse_item_form(form, request)
        except InputError as exc:
            return render_item_form(
                request,
                heading="Editar objecte",
                action=f"/objectes/{item_id}",
                item=item_form_from_post(form),
                error=str(exc),
                actor=form.get("actor", ""),
                status_code=400,
            )
        with session(request.app.state.settings) as conn:
            current = get_item(conn, item_id)
            if current is None:
                raise HTTPException(status_code=404)
            changes = describe_changes(current, incoming)
            if changes:
                update_item(
                    conn,
                    item_id,
                    name=incoming.name,
                    quantity=incoming.quantity,
                    weight_lb=incoming.weight_lb,
                    value_gp=incoming.value_gp,
                    notes=incoming.notes,
                    is_magic=incoming.is_magic,
                    requires_attunement=incoming.requires_attunement,
                )
                add_history(conn, incoming.actor, summary_edit(incoming.name, changes))
        flash = "Objecte actualitzat." if changes else "Cap canvi."
        return redirect_to("/", flash=flash, actor=incoming.actor, touch_actor=True)

    @app.post("/objectes/{item_id}/agafar")
    async def take_item(request: Request, item_id: int):
        form = await read_form(request)
        settings = request.app.state.settings
        try:
            amount = parse_int(
                form.get("amount", ""),
                minimum=1,
                maximum=9999,
                message=QUANTITY_MESSAGE,
            )
            actor = resolve_actor(request, form)
        except InputError as exc:
            return render_home(request, status_code=400, error=str(exc), actor=form.get("actor", ""))
        try:
            with session(settings) as conn:
                item = get_item(conn, item_id)
                if item is None:
                    raise HTTPException(status_code=404)
                if amount > item.quantity:
                    raise InputError(f"Només n'hi ha {item.quantity} × {item.name}.")
                left = apply_take(conn, item, amount)
                summary = summary_take(item.name, amount, left)
                add_history(conn, actor, summary)
                taken_name = item.name
        except InputError as exc:
            return render_home(request, status_code=400, error=str(exc), actor=actor)
        return redirect_to(
            "/",
            flash=f"Has agafat {amount} × {taken_name}.",
            actor=actor,
            touch_actor=True,
        )

    @app.get("/objectes/{item_id}/eliminar")
    def delete_item_form(request: Request, item_id: int):
        with session(request.app.state.settings) as conn:
            item = get_item(conn, item_id)
        if item is None:
            raise HTTPException(status_code=404)
        return render(request, "delete.html", nav="items", item=present_item(item))

    @app.post("/objectes/{item_id}/eliminar")
    async def remove_item(request: Request, item_id: int):
        form = await read_form(request)
        try:
            actor = resolve_actor(request, form)
        except InputError as exc:
            return render_home(request, status_code=400, error=str(exc))
        with session(request.app.state.settings) as conn:
            item = get_item(conn, item_id)
            if item is None:
                raise HTTPException(status_code=404)
            delete_item(conn, item_id)
            add_history(conn, actor, summary_delete(item.name, item.quantity))
            name = item.name
        return redirect_to("/", flash=f"Has eliminat {name}.", actor=actor, touch_actor=True)

    @app.get("/monedes")
    def coins_form(request: Request):
        with session(request.app.state.settings) as conn:
            coins = get_coins(conn)
        return render_coins(
            request,
            values=coin_values(coins),
            seen=coins_token(coins),
            total=format_amount(total_gp(coins)),
            weight=format_amount(coin_weight_lb(coins)),
        )

    @app.post("/monedes")
    async def coins_save(request: Request):
        form = await read_form(request)
        settings = request.app.state.settings
        try:
            incoming = parse_coins_form(form)
            actor = resolve_actor(request, form)
        except InputError as exc:
            with session(settings) as conn:
                coins = get_coins(conn)
            return render_coins(
                request,
                values={
                    "cp": form.get("cp", ""),
                    "sp": form.get("sp", ""),
                    "ep": form.get("ep", ""),
                    "gp": form.get("gp", ""),
                    "pp": form.get("pp", ""),
                },
                seen=coins_token(coins),
                total=format_amount(total_gp(coins)),
                weight=format_amount(coin_weight_lb(coins)),
                error=str(exc),
                actor=form.get("actor", ""),
                status_code=400,
            )
        try:
            with session(settings) as conn:
                current = get_coins(conn)
                if "seen" in form and form.get("seen") != coins_token(current):
                    raise InputError(
                        "Les monedes han canviat mentrestant. Torna-ho a mirar."
                    )
                changed = current != incoming
                if changed:
                    set_coins(conn, incoming)
                    add_history(conn, actor, summary_coins(current, incoming))
        except InputError as exc:
            with session(settings) as conn:
                coins = get_coins(conn)
            return render_coins(
                request,
                values=coin_values(coins),
                seen=coins_token(coins),
                total=format_amount(total_gp(coins)),
                weight=format_amount(coin_weight_lb(coins)),
                error=str(exc),
                actor=actor,
                status_code=400,
            )
        return redirect_to(
            "/monedes",
            flash="Monedes actualitzades." if changed else "Cap canvi.",
            actor=actor,
            touch_actor=True,
        )

    @app.get("/repartir")
    def split_form(request: Request):
        return render_split(request, players="4", electrum=True)

    @app.post("/repartir")
    async def split_submit(request: Request):
        form = await read_form(request)
        settings = request.app.state.settings
        electrum = form.get("electrum") == "si"
        players_raw = form.get("players", "")
        action = form.get("action", "calcula")
        try:
            players = parse_int(
                players_raw,
                minimum=1,
                maximum=20,
                message=PLAYERS_MESSAGE,
            )
            actor = resolve_actor(request, form)
            if action not in {"calcula", "aplica"}:
                raise InputError("Acció desconeguda.")
            with session(settings) as conn:
                coins = get_coins(conn)
                result = split_coins(coins, players, use_electrum=electrum)
                summary = summary_split(players, result.each, result.remainder)
                if action == "aplica":
                    set_coins(conn, result.remainder)
                    add_history(conn, actor, summary)
        except InputError as exc:
            return render_split(
                request,
                players=players_raw or "",
                electrum=electrum,
                error=str(exc),
                actor=form.get("actor", ""),
                status_code=400,
            )
        if action == "aplica":
            return redirect_to(
                "/monedes",
                flash="Repartiment aplicat.",
                actor=actor,
                touch_actor=True,
            )
        return render_split(
            request,
            players=str(players),
            electrum=electrum,
            preview=summary,
            each_gp=format_amount(total_gp(result.each)),
            remainder_gp=format_amount(total_gp(result.remainder)),
            actor=actor,
            remember=bool(actor),
        )

    @app.get("/historial")
    def history(request: Request):
        with session(request.app.state.settings) as conn:
            entries = [
                {
                    "when": format_when(row["created_at"]),
                    "iso": row["created_at"],
                    "actor": row["actor"],
                    "summary": row["summary"],
                }
                for row in list_history(conn)
            ]
        return render(request, "history.html", nav="history", entries=entries)

    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
    return app
