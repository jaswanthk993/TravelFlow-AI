from fastapi import APIRouter

from app.api.v1.system import router as system_router
from app.api.v1.travellers import router as travellers_router

api_router = APIRouter()
api_router.include_router(system_router)
api_router.include_router(travellers_router)
