"""Local-only AI settings API for the web dashboard."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...config import (
    JadeConfig,
    default_config_path,
    load_config_document,
    set_setting,
    write_config_document,
)
from ...logging_setup import get_logger
from ...security import KeyManager, KeyStoreError

log = get_logger("jade.web.settings")

router = APIRouter()

PROVIDER_MODELS = {
    "openai": ["gpt-4o-mini", "gpt-4o", "o3-mini"],
    "openrouter": ["openai/gpt-4o-mini", "anthropic/claude-3.5-haiku", "google/gemini-flash-1.5"],
    "groq": ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"],
    "anthropic": ["claude-3-5-haiku-latest"],
    "deepseek": ["deepseek-chat"],
    "nvidia": ["meta/llama3-8b-instruct"],
    "glm": ["glm-4-flash", "Ling-3.1-flash"],
    "kimi": ["moonshot-v1-8k"],
    "qwen": ["qwen-plus"],
    "mistral": ["mistral-small-latest"],
    "google": ["gemini-2.0-flash"],
    "ant_ling": ["Ling-3.1-flash", "Ling-3.0-flash", "Ling-3.0-tiny"],
    "ollama": ["qwen2.5:1.5b", "llama3.2:3b"],
    "custom": ["default"],
}

MODEL_KEY_NAMES = {
    "openai": "OPENAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "groq": "GROQ_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "glm": "GLM_API_KEY",
    "kimi": "KIMI_API_KEY",
    "qwen": "QWEN_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "google": "GOOGLE_API_KEY",
    "ant_ling": "ANT_LING_API_KEY",
    "custom": "CUSTOM_OPENAI_API_KEY",
}


class KeyIn(BaseModel):
    provider: str
    key: str = Field(max_length=512)


class SelectionIn(BaseModel):
    provider: str
    model: str | None = None


def _manager() -> KeyManager:
    cfg = JadeConfig.load()
    return KeyManager(config_dir=Path(cfg.keystore_path).parent)


class IncomeIn(BaseModel):
    annual_income: float


@router.get("/api/settings/income")
def income_setting() -> dict:
    return {"annual_income": JadeConfig.load().annual_income}


@router.put("/api/settings/income")
def save_income(body: IncomeIn) -> dict:
    if body.annual_income < 0:
        raise HTTPException(status_code=400, detail="Income cannot be negative")
    data = load_config_document()
    set_setting(data, "user.annual_income", str(body.annual_income))
    write_config_document(default_config_path(), data)
    return {"status": "ok", "annual_income": body.annual_income}


@router.get("/api/settings/ai")
def ai_settings() -> dict:
    cfg = JadeConfig.load()
    configured = set(_manager().list_keys())
    providers = [
        {
            "name": name,
            "key_name": key,
            "configured": key in configured or (name == "ollama"),
            "models": PROVIDER_MODELS.get(name, []),
        }
        for name, key in {**MODEL_KEY_NAMES, "ollama": "OLLAMA_API_KEY"}.items()
    ]
    return {
        "providers": providers,
        "provider": cfg.ai_provider,
        "model": cfg.ai_model,
    }


@router.post("/api/settings/ai/key")
def save_key(body: KeyIn) -> dict:
    key_name = MODEL_KEY_NAMES.get(body.provider)
    if key_name is None:
        raise HTTPException(status_code=400, detail="Unknown provider")
    if not body.key.strip():
        raise HTTPException(status_code=400, detail="API key is required")
    try:
        backend = _manager().set(key_name, body.key.strip())
    except KeyStoreError as exc:
        log.warning("settings.key_store_locked", error=str(exc))
        raise HTTPException(status_code=400, detail="Key store is locked") from exc
    return {"status": "ok", "provider": body.provider, "backend": backend}


@router.delete("/api/settings/ai/key/{provider}")
def delete_key(provider: str) -> dict:
    key_name = MODEL_KEY_NAMES.get(provider)
    if key_name is None:
        raise HTTPException(status_code=400, detail="Unknown provider")
    try:
        _manager().delete(key_name)
    except KeyStoreError as exc:
        log.warning("settings.key_store_locked", error=str(exc))
        raise HTTPException(status_code=400, detail="Key store is locked") from exc
    return {"status": "ok", "provider": provider}


@router.put("/api/settings/ai/selection")
def save_selection(body: SelectionIn) -> dict:
    if body.provider not in PROVIDER_MODELS:
        raise HTTPException(status_code=400, detail="Unknown provider")
    model = body.model or PROVIDER_MODELS[body.provider][0]
    data = load_config_document()
    set_setting(data, "ai.provider", body.provider)
    set_setting(data, "ai.model", model)
    from ...config import default_config_path

    write_config_document(default_config_path(), data)
    return {"status": "ok", "provider": body.provider, "model": model}
