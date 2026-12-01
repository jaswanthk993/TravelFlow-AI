from datetime import datetime
from typing import Dict, List
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    database_connected: bool
    database_dialect: str
    model_provider: str
    timestamp: datetime


class ModuleStatusItem(BaseModel):
    key: str
    name: str
    phase: int
    status: str
    description: str


class SystemStatusResponse(BaseModel):
    app_name: str
    phase_completed: int
    database_dialect: str
    table_count: int
    table_names: List[str]
    record_counts: Dict[str, int]
    synthetic_dataset_ready: bool
    modules: List[ModuleStatusItem]
