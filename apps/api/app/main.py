from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.ws import ws_manager
from app.db.redis_client import redis_store
from app.db.seed import seed_database
from app.db.session import AsyncSessionLocal, init_db
from app.routers import shift, admin, tracking, auth, chaos, hospitals, incidents, intake, police, rakshak
from app.services.outbox import process_outbox_batch

scheduler = AsyncIOScheduler()


async def _scheduled_outbox_tick() -> None:
    async with AsyncSessionLocal() as db:
        from app.services.edar_sla import tick_sla
        from app.services.hospital_truth import tick_hospital_truth
        await tick_hospital_truth(db)
        await tick_sla(db)
        await process_outbox_batch(db)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_database(db, redis_store)
        from sqlalchemy import select
        from app.db.models import GovernanceSetting
        for policy in (await db.execute(select(GovernanceSetting))).scalars():
            await redis_store.set_json(policy.key, policy.value)
    scheduler.add_job(_scheduled_outbox_tick, "interval", seconds=20, id="outbox_worker", replace_existing=True)
    from app.services.rakshak import tick_rakshak_fallbacks
    async def volunteer_tick():
        async with AsyncSessionLocal() as db: await tick_rakshak_fallbacks(db)
    scheduler.add_job(volunteer_tick, "interval", seconds=5, id="rakshak_fallbacks", replace_existing=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)
    await redis_store.close()


settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.core.access import AccessMiddleware
app.add_middleware(AccessMiddleware)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(shift.router)
app.include_router(tracking.router)
app.include_router(intake.router)
app.include_router(incidents.router)
app.include_router(hospitals.router)
app.include_router(rakshak.router)
app.include_router(police.router)
app.include_router(chaos.router)
from app.services.govt_gateway import create_mock_govt
app.mount("/api/mock-govt", create_mock_govt())


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "pranasetu-api"}


@app.websocket("/ws/live")
@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    import asyncio
    from app.core.auth import decode_role_token
    from fastapi import HTTPException
    await websocket.accept()
    try:
        credentials = await asyncio.wait_for(websocket.receive_json(), timeout=5)
        actor = decode_role_token(credentials.get("token", ""))
        websocket.state.actor = actor
        ws_manager.active_connections.append(websocket)
        while True:
            await websocket.receive_text()
    except (HTTPException, ValueError, asyncio.TimeoutError):
        await websocket.close(code=4401)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket)
