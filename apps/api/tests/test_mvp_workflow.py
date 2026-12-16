from datetime import datetime, timedelta, timezone
import httpx
import pytest
from sqlalchemy import select
from app.core.chaos import set_chaos_switch
from app.db.models import Hospital, IncidentTimelineEvent, OutboxEvent, EdarRecord
from app.db.redis_client import redis_store
from app.db.session import get_db
from app.main import app
from app.services.hospital_truth import select_best_hospital
from app.services.rakshak import tick_rakshak_fallbacks
from app.services.edar_sla import tick_sla
from app.services.outbox import process_outbox_batch

@pytest.fixture
async def client(seeded_env, monkeypatch):
    db, store = seeded_env
    async def session(): yield db
    app.dependency_overrides[get_db] = session
    monkeypatch.setattr(redis_store, "_client", await store.get_client())
    await set_chaos_switch("kill_4g", True, store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()

async def login(client, role="STATE_ADMIN", **scope):
    response = await client.post("/api/v1/auth/demo-session", json={"role":role,"pin":"1080",**scope})
    assert response.status_code == 200, response.text
    return {"Authorization":f"Bearer {response.json()['access_token']}"}

async def crash(client):
    res=await client.post("/api/v1/intake/web-sos",json={"lat":21.0574,"lng":86.4963})
    assert res.status_code==200,res.text
    return res.json()

async def test_auth_rejects_unsigned_headers_and_enforces_roles(client):
    assert (await client.get("/api/v1/incidents",headers={"x-prana-role":"STATE_ADMIN"})).status_code==401
    assert (await client.post("/api/v1/auth/demo-session",json={"role":"STATE_ADMIN","pin":"bad"})).status_code==401
    maintainer=await login(client,"MAINTAINER")
    assert (await client.get("/api/v1/incidents",headers=maintainer)).status_code==403
    view=await client.get("/api/v1/admin/overview",headers=maintainer)
    assert view.status_code==200 and view.json()["hospitals"]==[]
    police=await login(client,"POLICE")
    assert (await client.post("/api/v1/chaos",headers=police,json={"switch":"kill_4g","enabled":False})).status_code==403

async def test_public_tracking_and_hospital_scope(client):
    public=await crash(client)
    assert "rakshak_pings" not in public
    tracking=await client.get(f"/api/v1/track/{public['tracking_token']}")
    assert tracking.status_code==200 and tracking.json()["case_code"]==public["case_code"]
    assert (await client.get("/api/v1/track/not-a-signed-token")).status_code==401
    wrong_er=await login(client,"HOSPITAL_ER",facility_id="HOSP-CTC-SCB")
    assert (await client.get("/api/v1/incidents",headers=wrong_er)).json()["incidents"]==[]
    assert (await client.post(f"/api/v1/incidents/{public['incident_id']}/admit",headers=wrong_er)).status_code==403
    assert (await client.post("/api/v1/hospitals/HOSP-BHD-DHH/ivr-confirm",headers=wrong_er)).status_code==403

async def test_full_handover_outage_verification_workflow(client, seeded_env):
    db,store=seeded_env
    admin=await login(client)
    public=await crash(client); iid=public["incident_id"]
    incident=(await client.get(f"/api/v1/incidents/{iid}",headers=admin)).json()
    token=incident["rakshak_pings"][0]["token"]
    assert (await client.post("/api/v1/rakshak/claim",json={"token":token})).status_code==200
    assert (await client.post("/api/v1/rakshak/claim",json={"token":incident["rakshak_pings"][1]["token"]})).status_code==409
    handover=(await client.post("/api/v1/rakshak/handover",json={"token":token})).json()
    hospital=await login(client,"HOSPITAL_ER",facility_id=incident["hospital"]["id"])
    await set_chaos_switch("kill_edar_server",True,store)
    admission=await client.post(f"/api/v1/incidents/{iid}/admit",headers=hospital)
    assert admission.status_code==200,admission.text
    edar_id=admission.json()["edar_id"]
    issue=await client.post(f"/api/v1/incidents/{iid}/rah-veer",headers=hospital,json={"handover_token":handover["handover_text"]})
    assert issue.status_code==200,issue.text
    duplicate=await client.post(f"/api/v1/incidents/{iid}/rah-veer",headers=hospital,json={"handover_token":handover["handover_text"]})
    assert duplicate.json()["receipt_id"]==issue.json()["receipt_id"]
    assert (await client.get(issue.json()["pdf_url"],headers=hospital)).content.startswith(b"%PDF")
    assert (await client.get(f"/api/v1/rakshak/token/{token}")).status_code==410
    police=await login(client,"POLICE")
    assert (await client.get(f"/api/v1/police/edar/{edar_id}/offline-pdf",headers=police)).content.startswith(b"%PDF")
    verify=await client.post(f"/api/v1/police/edar/{edar_id}/verify",headers=police)
    assert verify.status_code==200 and verify.json()["tms_payout_status"]=="QUEUED"
    await set_chaos_switch("kill_edar_server",False,store)
    result=await process_outbox_batch(db,store)
    assert result["synced"]==2
    edar=await db.get(EdarRecord,edar_id)
    assert edar.tms_payout_status=="LOCKED_10_DAY"

async def test_all_stale_hospitals_do_not_become_ready(seeded_env):
    db,store=seeded_env
    await set_chaos_switch("kill_4g",True,store)
    for hosp in (await db.execute(select(Hospital))).scalars(): await store.delete(f"hosp:status:{hosp.id}")
    route=await select_best_hospital(db,21.0574,86.4963,store=store)
    assert route["selected"] is None and route["auto_ivr_triggered"]

async def test_no_available_ambulance_is_never_double_dispatched(client,seeded_env):
    from app.db.models import AmbulanceUnit
    db,_=seeded_env
    for unit in (await db.execute(select(AmbulanceUnit))).scalars(): unit.status="ENROUTE"
    await db.commit()
    assert (await crash(client))["ambulance"] is None

async def test_volunteer_30s_and_45s_ladders_are_idempotent(client,seeded_env):
    db,store=seeded_env
    incident=await crash(client);key=f"rakshak:pings:{incident['incident_id']}"
    state=await store.get_json(key);started=state["started_at"]
    await tick_rakshak_fallbacks(db,store,now=started+31)
    after=await store.get_json(key)
    assert after["sms_sent"] and all(p["channel"]=="SMS_IVR_SIMULATOR" for p in after["pings"])
    await tick_rakshak_fallbacks(db,store,now=started+46)
    after=await store.get_json(key)
    assert after["cascaded"] and after["radius_m"]==5000
    before=len((await db.execute(select(IncidentTimelineEvent))).scalars().all())
    await tick_rakshak_fallbacks(db,store,now=started+50)
    assert len((await db.execute(select(IncidentTimelineEvent))).scalars().all())==before

async def test_offline_vitals_replay_deduplicates(client,seeded_env):
    db,_=seeded_env
    iid=(await crash(client))["incident_id"]
    admin=await login(client)
    body={"mutation_id":"offline-device-test-001","gcs_score":7,"spo2":94}
    for _ in range(2):
        response=await client.post(f"/api/v1/incidents/{iid}/vitals",headers=admin,json=body)
        assert response.status_code==200,response.text
    events=(await db.execute(select(IncidentTimelineEvent).where(IncidentTimelineEvent.incident_id==iid))).scalars().all()
    assert sum("vitals synced" in e.message for e in events)==1

async def test_retry_backoff_and_natural_sla(client,seeded_env):
    db,store=seeded_env
    iid=(await crash(client))["incident_id"]
    admin=await login(client)
    await set_chaos_switch("kill_edar_server",True,store)
    res=await client.post(f"/api/v1/incidents/{iid}/admit",headers=admin)
    event=(await db.execute(select(OutboxEvent).where(OutboxEvent.aggregate_id==iid))).scalars().first()
    first=event.retry_count
    await process_outbox_batch(db,store)
    assert event.retry_count==first
    edar=await db.get(EdarRecord,res.json()["edar_id"])
    edar.sla_started_at=datetime.now(timezone.utc)-timedelta(hours=18,minutes=1)
    await db.commit();await tick_sla(db)
    assert edar.sla_stage=="SP_18H"

@pytest.mark.parametrize("payload",[{"lat":91},{"lng":181},{"victim_count":-1}])
async def test_invalid_sos_contract_rejected(client,payload):
    assert (await client.post("/api/v1/intake/web-sos",json=payload)).status_code==422

async def test_ttl_decay_reroutes_active_case(client,seeded_env):
    from app.services.hospital_truth import tick_hospital_truth
    from app.db.models import Incident
    db,store=seeded_env
    public=await crash(client)
    inc=await db.get(Incident,public["incident_id"])
    original=inc.locked_hospital_id
    await store.delete(f"hosp:status:{original}")
    await tick_hospital_truth(db,store)
    assert inc.locked_hospital_id!=original
    assert any("Readiness expired" in note for note in inc.routing_notes)

async def test_sensor_reconnect_replay_does_not_create_another_incident(client):
    payload={"request_id":"persistent-offline-sensor-1","source":"PHONE_MEMS","g_force":5.4}
    first=await client.post("/api/v1/intake/sensor",json=payload)
    second=await client.post("/api/v1/intake/sensor",json=payload)
    assert first.status_code==second.status_code==200
    assert first.json()["incident_id"]==second.json()["incident_id"]

async def test_crew_gps_cannot_be_updated_by_hospital(client):
    hospital=await login(client,"HOSPITAL_ER")
    response=await client.post("/api/v1/ambulances/AMB-BHD-01/gps",headers=hospital,json={"lat":21.05,"lng":86.49})
    assert response.status_code==403

async def test_zero_login_shift_link_only_updates_its_hospital(client):
    hospital=await login(client,"HOSPITAL_ER")
    response=await client.post("/api/v1/hospitals/HOSP-BHD-PVT1/shift-link",headers=hospital)
    assert response.status_code==200
    token=response.json()["shift_url"].split('/')[-1]
    read=await client.get(f"/api/v1/hospital-shift/{token}")
    assert read.status_code==200 and read.json()["hospital_id"]=="HOSP-BHD-PVT1"
    update=await client.post(f"/api/v1/hospital-shift/{token}",json={"ct_scan_active":True,"blood_bank_active":False,"anesthetist_on_duty":True,"icu_beds_available":2})
    assert update.status_code==200 and not update.json()["hospital"]["blood_bank_active"]
    assert (await client.get(f"/api/v1/track/{token}")).status_code==401
