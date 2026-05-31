from fastapi import APIRouter

from app.settings import get_settings

router = APIRouter()


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "app": "information-digestion-agent",
        "environment": settings.app_env,
        "feishu_enabled": settings.feishu_enabled,
    }
