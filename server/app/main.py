import asyncio
import functools
import hmac
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from . import agent, i18n, llm
from .db import LOGIN_SECONDS, SESSION_SECONDS, Database
from .flow import decide
from .models import DecideRequest, Decision, Flow
from .oidc import Oidc, OidcError
from .settings import Settings

HERE = Path(__file__).parent
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; form-action 'self'; "
    "base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Cache-Control": "no-store",
}


class Throttle:
    """In-memory sliding window; enough for a single process."""

    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds = limit, seconds
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        if len(self.hits) > 10_000:
            self.hits.clear()
        q = self.hits[key]
        while q and now - q[0] > self.seconds:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


class LoginRequired(Exception):
    pass


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    settings = settings or Settings()
    db = Database(settings.database_path)
    templates = Jinja2Templates(directory=HERE / "templates")

    def current_lang(request: Request) -> str:
        lang = request.cookies.get("lang", i18n.DEFAULT_LANG)
        return lang if lang in i18n.SUPPORTED else i18n.DEFAULT_LANG

    def render(request: Request, template: str, context: dict, status_code: int = 200):
        lang = current_lang(request)
        return templates.TemplateResponse(
            request,
            template,
            {
                **context,
                "lang": lang,
                "t": functools.partial(i18n.t, lang),
                "path": request.url.path,
            },
            status_code=status_code,
        )

    async def monthly_billing_loop():
        cents = round(settings.monthly_charge_pln * 100)
        while True:
            db.charge_monthly_due(cents)
            await asyncio.sleep(3600)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(monthly_billing_loop())
        try:
            yield
        finally:
            task.cancel()

    app = FastAPI(
        title="Freight Auto-Reply", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan
    )
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    login_throttle = Throttle(10, 15 * 60)
    api_throttle = Throttle(60, 60)
    oidc = Oidc(settings, transport)
    allowed_groups = {g.strip() for g in settings.oidc_allowed_groups.split(",") if g.strip()}

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.exception_handler(LoginRequired)
    async def to_login(request: Request, exc: LoginRequired):
        return RedirectResponse("/login", status_code=303)

    def client_ip(request: Request) -> str:
        # Only Caddy can reach the container, and it sets this header itself.
        return request.headers.get("x-real-ip") or (request.client.host if request.client else "?")

    def current_user(request: Request):
        token = request.cookies.get("session")
        user = db.session(token) if token else None
        if not user:
            raise LoginRequired()
        return user

    async def checked_form(request: Request, user=Depends(current_user)):
        form = await request.form()
        if not hmac.compare_digest(str(form.get("csrf", "")), user["csrf"]):
            raise HTTPException(403, "invalid form token, reload the page")
        return user, form

    def is_admin(user) -> bool:
        return bool(settings.admin_email) and user["email"] == settings.admin_email.strip().lower()

    def monthly_rate_pln(balance) -> float:
        cents = balance["monthly_charge_cents"]
        return (cents if cents is not None else round(settings.monthly_charge_pln * 100)) / 100

    def dashboard(request: Request, user, status: int = 200, **extra):
        balance = db.balance(user["id"])
        return render(
            request,
            "dashboard.html",
            {
                "user": user,
                "flow": db.flow(user["id"]),
                "key": db.api_key(user["id"]),
                "llm_ready": bool(settings.llm_api_key),
                "llm_used": db.llm_calls_today(user["id"]),
                "llm_limit": settings.llm_daily_limit,
                "balance_pln": balance["balance_cents"] / 100,
                "allow_negative": bool(balance["allow_negative"]),
                "monthly_charge_pln": monthly_rate_pln(balance),
                "base_url": settings.base_url,
                "is_admin": is_admin(user),
                **extra,
            },
            status_code=status,
        )

    async def run_flow(user, msg: DecideRequest, client: httpx.AsyncClient) -> Decision:
        async def ask(flow: Flow, instructions: str, m: DecideRequest):
            if not settings.llm_api_key:
                raise llm.LlmError("AI replies are not configured on the server")
            if not db.can_use_ai(user["id"]):
                raise llm.LlmError("insufficient funds, top up your balance")
            if not db.take_llm_call(user["id"], settings.llm_daily_limit):
                raise llm.LlmError("daily AI limit reached")
            text, usage = await llm.complete(client, settings, flow, instructions, m)
            db.charge_usage(user["id"], llm.cost_cents(usage, settings))
            return text

        return await decide(db.flow(user["id"]), msg, ask)

    # ---- API used by the browser extension

    def api_user(request: Request):
        scheme, _, key = request.headers.get("authorization", "").partition(" ")
        user = db.user_by_api_key(key) if scheme.lower() == "bearer" and key else None
        if not user:
            raise HTTPException(401, "invalid access key")
        if not api_throttle.allow(str(user["id"])):
            raise HTTPException(429, "too many requests")
        return user

    def payment_required():
        url = settings.payment_url or f"{settings.base_url}/billing"
        return JSONResponse({"paymentUrl": url}, status_code=402)

    @app.get("/healthz")
    def healthz():
        db.one("SELECT 1")
        return {"ok": True}

    @app.get("/v1/me")
    def me(user=Depends(api_user)):
        if not user["active"]:
            return payment_required()
        return {"email": user["email"], "aiConfigured": bool(settings.llm_api_key)}

    @app.post("/v1/decide")
    async def api_decide(msg: DecideRequest, user=Depends(api_user)):
        if not user["active"]:
            return payment_required()
        async with httpx.AsyncClient(transport=transport) as client:
            try:
                return await run_flow(user, msg, client)
            except llm.LlmError as e:
                return JSONResponse({"detail": str(e)}, status_code=503)

    # ---- Web UI

    def login_view(request: Request, error: str = "", status: int = 200):
        return render(
            request,
            "login.html",
            {"error": error, "configured": bool(settings.oidc_client_id)},
            status_code=status,
        )

    def cookie_options() -> dict:
        return {"httponly": True, "samesite": "lax", "secure": settings.secure_cookies}

    @app.get("/login")
    def login_page(request: Request):
        return login_view(request)

    @app.get("/language")
    def set_language(lang: str = i18n.DEFAULT_LANG, next: str = "/"):
        lang = lang if lang in i18n.SUPPORTED else i18n.DEFAULT_LANG
        safe_next = next if next.startswith("/") and not next.startswith("//") and "://" not in next else "/"
        response = RedirectResponse(safe_next, status_code=303)
        response.set_cookie("lang", lang, max_age=365 * 24 * 3600, path="/", httponly=False, samesite="lax")
        return response

    @app.get("/auth/login")
    async def sso_start(request: Request):
        lang = current_lang(request)
        if not settings.oidc_client_id:
            return login_view(request, i18n.t(lang, "Single sign-on is not set up on the server yet."), 503)
        if not login_throttle.allow(client_ip(request)):
            return login_view(request, i18n.t(lang, "Too many attempts. Try again in 15 minutes."), 429)
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        try:
            url = await oidc.authorize_url(state, nonce, verifier)
        except OidcError as e:
            return login_view(request, i18n.t(lang, "Sign-in is unavailable: {e}", e=e), 502)
        db.start_login(state, verifier, nonce)
        response = RedirectResponse(url, status_code=303)
        # Ties the attempt to this browser, so nobody can be signed in with someone else's link.
        response.set_cookie("sso_state", state, max_age=LOGIN_SECONDS, path="/auth", **cookie_options())
        return response

    @app.get("/auth/callback")
    async def sso_callback(request: Request, code: str = "", state: str = "", error: str = ""):
        lang = current_lang(request)

        def fail(message: str, status: int):
            response = login_view(request, message, status)
            response.delete_cookie("sso_state", path="/auth")
            return response

        cookie = request.cookies.get("sso_state", "")
        if not state or not hmac.compare_digest(cookie.encode(), state.encode()):
            return fail(
                i18n.t(
                    lang,
                    "That sign-in attempt expired or started in another browser. Try again.",
                ),
                400,
            )
        pending = db.take_login(state)
        if not pending:
            return fail(i18n.t(lang, "That sign-in attempt expired. Try again."), 400)
        if error or not code:
            return fail(i18n.t(lang, "Sign-in was cancelled or refused."), 403)
        try:
            claims = await oidc.sign_in(code, pending["verifier"], pending["nonce"])
        except OidcError as e:
            return fail(i18n.t(lang, "Sign-in failed: {e}", e=e), 502)
        groups = claims.get("groups")
        if not allowed_groups.intersection(groups if isinstance(groups, list) else []):
            return fail(i18n.t(lang, "Your account has no access to this app. Ask the administrator."), 403)
        email = str(claims.get("email") or claims.get("preferred_username") or claims["sub"])[:200]
        user_id = db.sign_in_user(str(claims["sub"])[:300], email, lang)
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(
            "session", db.create_session(user_id), max_age=SESSION_SECONDS, **cookie_options()
        )
        response.delete_cookie("sso_state", path="/auth")
        return response

    @app.post("/logout")
    async def logout(data=Depends(checked_form)):
        db.run("DELETE FROM sessions WHERE hash = ?", data[0]["session_hash"])
        response = RedirectResponse("/login", status_code=303)
        response.delete_cookie("session")
        return response

    @app.get("/")
    def home(request: Request, saved: bool = False, user=Depends(current_user)):
        message = i18n.t(current_lang(request), "Saved.") if saved else ""
        return dashboard(request, user, message=message)

    @app.post("/flow/auto-send")
    async def set_auto_send(request: Request, data=Depends(checked_form)):
        """Flips exactly one auto_send flag. Immediate, no LLM call, no agent involvement."""
        user, form = data
        target = str(form.get("target", ""))
        enabled = form.get("enabled") == "on"
        flow = db.flow(user["id"])
        if target == "otherwise":
            flow.otherwise.auto_send = enabled
        else:
            branch = next((b for b in flow.branches if b.id == target), None)
            if branch is None:
                return dashboard(
                    request,
                    user,
                    status=404,
                    error=i18n.t(current_lang(request), "That rule no longer exists."),
                )
            branch.auto_send = enabled
        try:
            flow = Flow.model_validate(flow.model_dump())
        except ValidationError as e:
            msg = i18n.t(current_lang(request), "Not saved. {msg}", msg=e.errors()[0]["msg"])
            return dashboard(request, user, status=422, error=msg)
        db.save_flow(user["id"], flow)
        return RedirectResponse("/?saved=true", status_code=303)

    @app.post("/flow/delete-branch")
    async def delete_branch(request: Request, data=Depends(checked_form)):
        """Removes exactly one rule. Immediate, no LLM call, no agent involvement."""
        user, form = data
        target = str(form.get("target", ""))
        flow = db.flow(user["id"])
        before = len(flow.branches)
        flow.branches = [b for b in flow.branches if b.id != target]
        if len(flow.branches) == before:
            return dashboard(
                request,
                user,
                status=404,
                error=i18n.t(current_lang(request), "That rule no longer exists."),
            )
        db.save_flow(user["id"], flow)
        return RedirectResponse("/?saved=true", status_code=303)

    @app.post("/flow/chat")
    async def flow_chat(request: Request, data=Depends(checked_form)):
        """Conversational editing. The agent can never see or set auto_send; see agent.py."""
        user, form = data
        lang = current_lang(request)
        message = str(form.get("message", "")).strip()
        if not message:
            return dashboard(request, user, status=422, error=i18n.t(lang, "Type a message for the agent."))
        if not settings.llm_api_key:
            return dashboard(
                request, user, status=503, chat_error=i18n.t(lang, "AI is not configured on the server")
            )
        if not db.can_use_ai(user["id"]):
            return dashboard(
                request,
                user,
                status=503,
                chat_error=i18n.t(lang, "insufficient funds, top up your balance"),
            )
        if not db.take_llm_call(user["id"], settings.llm_daily_limit):
            return dashboard(request, user, status=503, chat_error=i18n.t(lang, "daily AI limit reached"))
        async with httpx.AsyncClient(transport=transport) as client:
            try:
                narration, updated_flow, usage = await agent.run_turn(
                    client, settings, db.flow(user["id"]), message
                )
            except llm.LlmError as e:
                return dashboard(request, user, status=503, chat_error=str(e))
        db.charge_usage(user["id"], llm.cost_cents(usage, settings))
        db.save_flow(user["id"], updated_flow)
        return dashboard(request, user, chat_message=message, chat_reply=narration)

    @app.post("/test")
    async def try_message(request: Request, data=Depends(checked_form)):
        user, form = data
        try:
            msg = DecideRequest(
                platform=str(form.get("platform", "timocom")),
                text=str(form.get("text", "")),
                isFirst="is_first" in form,
            )
        except ValidationError:
            return dashboard(
                request, user, status=422, error=i18n.t(current_lang(request), "Type a message to test.")
            )
        async with httpx.AsyncClient(transport=transport) as client:
            try:
                result, error = await run_flow(user, msg, client), ""
            except llm.LlmError as e:
                result, error = None, str(e)
        return dashboard(request, user, test_input=msg, test_result=result, test_error=error)

    @app.post("/api-key")
    async def new_api_key(request: Request, data=Depends(checked_form)):
        user, _ = data
        return dashboard(request, user, new_key=db.create_api_key(user["id"]))

    @app.get("/billing")
    def billing(request: Request, user=Depends(current_user)):
        balance = db.balance(user["id"])
        return render(
            request,
            "billing.html",
            {
                "user": user,
                "payment_url": settings.payment_url,
                "balance_pln": balance["balance_cents"] / 100,
                "monthly_charge_pln": monthly_rate_pln(balance),
            },
        )

    # ---- admin (hardcoded to ADMIN_EMAIL, set in docker-compose.yml)

    def require_admin(user):
        if not is_admin(user):
            raise HTTPException(403, "admin only")
        return user

    @app.get("/admin")
    def admin_page(request: Request, user=Depends(current_user)):
        require_admin(user)
        return render(
            request,
            "admin.html",
            {
                "user": user,
                "accounts": db.all_accounts(),
                "default_monthly_charge_pln": settings.monthly_charge_pln,
            },
        )

    @app.post("/admin/deposit")
    async def admin_deposit(data=Depends(checked_form)):
        user, form = data
        require_admin(user)
        db.deposit(int(form["user_id"]), round(float(form["amount_pln"]) * 100))
        return RedirectResponse("/admin", status_code=303)

    @app.post("/admin/overdraft")
    async def admin_overdraft(data=Depends(checked_form)):
        user, form = data
        require_admin(user)
        db.set_allow_negative(int(form["user_id"]), form.get("allow") == "on")
        return RedirectResponse("/admin", status_code=303)

    @app.post("/admin/discount")
    async def admin_discount(data=Depends(checked_form)):
        user, form = data
        require_admin(user)
        raw = str(form.get("monthly_charge_pln", "")).strip()
        db.set_monthly_charge(int(form["user_id"]), round(float(raw) * 100) if raw else None)
        return RedirectResponse("/admin", status_code=303)

    return app
