"""GET /api/models: what the chat picker offers. The rules for a stored choice live here too."""

import logging

from fastapi import APIRouter, HTTPException, Request

from server.config import Config, ModelChoice
from server.integrations.openrouter_catalog import Capabilities, Catalog

router = APIRouter()
log = logging.getLogger(__name__)
_LOGGED: set[tuple[str, str]] = set()  # (id, reason) already logged: every turn reads the list


def _not_offered(model_id: str, reason: str) -> None:
    if (model_id, reason) not in _LOGGED:
        _LOGGED.add((model_id, reason))
        log.info("choice %s not offered: %s", model_id, reason)


def picker_enabled(cfg: Config) -> bool:
    """Only OpenRouter models are listed, and only when the booted route is the vendor one."""
    chat = cfg.models.get("chat")
    status = cfg._routing
    vendor = status is None or status.mode == "vendor"
    return bool(chat and chat.provider == "openrouter" and vendor)


def default_model(cfg: Config, catalog: Catalog) -> Capabilities | None:
    """The configured chat model; one the catalogue lacks is listed with nothing it can do."""
    chat = cfg.models.get("chat")
    if chat is None:
        return None
    return catalog.capabilities(chat.model) or Capabilities(
        id=chat.model, name=chat.model, vision=False, tools=False, efforts=(),
        default_effort=None, can_turn_off=False, zdr_ok=False, max_completion_tokens=None,
    )  # fmt: skip


def offered_models(cfg: Config, catalog: Catalog) -> list[Capabilities]:
    """The default first, then each configured choice the catalogue knows that takes tools (and,
    with zdr on the chat model, has a zero-data-retention endpoint). Only the default when the
    picker is off."""
    default = default_model(cfg, catalog)
    if default is None:
        return []
    if not picker_enabled(cfg):
        return [default]
    chat = cfg.models["chat"]
    kept = [default]
    for model_id in chat.choices:
        cap = catalog.capabilities(model_id)
        if cap is None or cap.id == default.id:
            continue
        if not cap.tools:
            _not_offered(model_id, "the model takes no tools")
        elif chat.zdr and not cap.zdr_ok:
            _not_offered(model_id, "no zero-data-retention endpoint with tools")
        else:
            kept.append(cap)
    return kept


def effective_choice(cfg: Config, catalog: Catalog, stored: ModelChoice) -> ModelChoice:
    """What the turn uses: a stored model that is no longer offered, or an effort its model does
    not list, is the default again. With the picker off nothing stored applies."""
    if not picker_enabled(cfg):
        return ModelChoice(None, None)
    offered = {c.id: c for c in offered_models(cfg, catalog)}
    model = stored.model if stored.model in offered else None
    default = default_model(cfg, catalog)
    chosen = offered.get(model) or default
    effort = stored.effort if chosen and stored.effort in chosen.efforts else None
    return ModelChoice(model, effort)


def requested_choice(
    cfg: Config, catalog: Catalog, stored: ModelChoice, model: str | None, effort: str | None
) -> ModelChoice | None:  # called inside the turn claim, with the choice stored at that moment
    """What to store for a request that names a model or effort, or None when it names neither
    or the picker is off (then both fields are ignored). A switch to another model with no
    effort goes back to that model's default; the same model again keeps the level."""
    if not picker_enabled(cfg) or (model is None and effort is None):
        return None
    offered = {c.id: c for c in offered_models(cfg, catalog)}
    if model is not None and model not in offered:
        raise HTTPException(422, "That model is not offered.")
    current = effective_choice(cfg, catalog, stored)
    default = default_model(cfg, catalog)
    chosen_id = model if model is not None else current.model
    chosen = offered.get(chosen_id) or default
    if effort is not None and effort not in chosen.efforts:
        raise HTTPException(422, "That model does not take this thinking level.")
    switched = chosen.id != (offered.get(current.model) or default).id
    kept = effort if effort is not None else None if switched else current.effort
    return ModelChoice(chosen_id, kept)


@router.get("/models")
def list_models(request: Request):
    cfg, catalog = request.state.cfg, request.app.state.catalog
    chat = cfg.models.get("chat")
    return {
        "default": {"model": chat and chat.model, "effort": chat and chat.reasoning},
        "models": [
            {
                "id": c.id, "name": c.name, "vision": c.vision, "efforts": list(c.efforts),
                "default_effort": c.default_effort, "can_turn_off": c.can_turn_off,
            }
            for c in offered_models(cfg, catalog)
        ],
        "enabled": picker_enabled(cfg),
    }  # fmt: skip
