from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from .config import Settings, get_settings
from .models import RegionState, RegionStateUpdate
from .modbus_controller import ModbusCommunicationError, ModbusController
from .regions import get_region_by_id, get_regions


BASE_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@lru_cache
def _build_controller(host: str, port: int, coil_offset: int, coil_count: int) -> ModbusController:
    return ModbusController(
        host=host,
        port=port,
        coil_offset=coil_offset,
        coil_count=coil_count,
    )


def get_modbus_controller(settings: Settings = Depends(get_settings)) -> ModbusController:
    return _build_controller(
        settings.modbus_host,
        settings.modbus_port,
        settings.coil_offset,
        settings.coil_count,
    )


app = FastAPI(title="France LED Map Controller", version="1.0.0")

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
async def root(request: Request, settings: Settings = Depends(get_settings)):
    """Serve the single page application."""

    region_metadata = [region.model_dump() for region in get_regions()]

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "poll_interval": settings.poll_interval_ms,
            "regions": region_metadata,
        },
    )


@app.get("/api/regions", response_model=List[RegionState])
async def list_regions(controller: ModbusController = Depends(get_modbus_controller)) -> List[RegionState]:
    try:
        coil_states = controller.read_states()
    except ModbusCommunicationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    region_states: List[RegionState] = []
    for region in get_regions():
        state = coil_states[region.coil] if region.coil < len(coil_states) else False
        region_states.append(
            RegionState(
                id=region.id,
                name=region.name,
                coil=region.coil,
                state=state,
                x=region.x,
                y=region.y,
            )
        )

    return region_states


@app.get("/api/regions/{region_id}", response_model=RegionState)
async def get_region_state(region_id: int, controller: ModbusController = Depends(get_modbus_controller)) -> RegionState:
    try:
        region = get_region_by_id(region_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        coil_states = controller.read_states()
    except ModbusCommunicationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    state = coil_states[region.coil] if region.coil < len(coil_states) else False
    return RegionState(
        id=region.id,
        name=region.name,
        coil=region.coil,
        state=state,
        x=region.x,
        y=region.y,
    )


@app.post("/api/regions/all", response_model=List[RegionState])
async def set_all_regions(
    payload: RegionStateUpdate,
    controller: ModbusController = Depends(get_modbus_controller),
) -> List[RegionState]:
    try:
        controller.write_states([payload.state] * controller.coil_count)
        coil_states = controller.read_states()
    except ModbusCommunicationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    region_states: List[RegionState] = []
    for region in get_regions():
        state = coil_states[region.coil] if region.coil < len(coil_states) else False
        region_states.append(
            RegionState(
                id=region.id,
                name=region.name,
                coil=region.coil,
                state=state,
                x=region.x,
                y=region.y,
            )
        )

    return region_states


@app.post("/api/regions/{region_id}", response_model=RegionState)
async def set_region_state(
    region_id: int,
    payload: RegionStateUpdate,
    controller: ModbusController = Depends(get_modbus_controller),
) -> RegionState:
    try:
        region = get_region_by_id(region_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        controller.write_state(region.coil, payload.state)
        coil_states = controller.read_states()
    except ModbusCommunicationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    state = coil_states[region.coil] if region.coil < len(coil_states) else False
    return RegionState(
        id=region.id,
        name=region.name,
        coil=region.coil,
        state=state,
        x=region.x,
        y=region.y,
    )


@app.post("/api/regions/{region_id}/toggle", response_model=RegionState)
async def toggle_region_state(
    region_id: int,
    controller: ModbusController = Depends(get_modbus_controller),
) -> RegionState:
    try:
        region = get_region_by_id(region_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        coil_states = controller.read_states()
        new_value = not coil_states[region.coil]
        controller.write_state(region.coil, new_value)
        coil_states = controller.read_states()
    except ModbusCommunicationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return RegionState(
        id=region.id,
        name=region.name,
        coil=region.coil,
        state=coil_states[region.coil],
        x=region.x,
        y=region.y,
    )
