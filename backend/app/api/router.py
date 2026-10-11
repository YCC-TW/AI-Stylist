from fastapi import APIRouter

from app.api.routes.ai_recommendations import router as ai_recommendations_router
from app.api.routes.clothing_items import router as clothing_items_router
from app.api.routes.health import router as health_router
from app.api.routes.profile import router as profile_router
from app.api.routes.recommendations import router as recommendations_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(clothing_items_router)
api_router.include_router(profile_router)
api_router.include_router(recommendations_router)
api_router.include_router(ai_recommendations_router)
