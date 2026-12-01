from fastapi import APIRouter

from app.api.v1.budget_maps import router as budget_maps_router
from app.api.v1.disruptions import router as disruptions_router
from app.api.v1.orchestrator import router as orchestrator_router
from app.api.v1.replanning import router as replanning_router
from app.api.v1.system import router as system_router
from app.api.v1.travellers import router as travellers_router
from app.api.v1.trips import router as trips_router

api_router = APIRouter()
api_router.include_router(system_router)
api_router.include_router(travellers_router)
api_router.include_router(trips_router)
api_router.include_router(budget_maps_router)
api_router.include_router(orchestrator_router)
api_router.include_router(disruptions_router)
api_router.include_router(replanning_router)
