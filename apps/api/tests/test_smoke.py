from sqlalchemy import select
from app.db.models import Hospital
from app.db.seed import sync_hospital_ttl
from app.services.hospital_truth import select_best_hospital
from test_mvp_workflow import client, login


async def test_health(client):
    response = await client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'


async def test_sensor_intake(client):
    response = await client.post('/api/v1/intake/sensor', json={'g_force': 5.4})
    assert response.status_code == 200
    assert response.json()['incident_id']
    assert (await client.post('/api/v1/intake/sensor', json={'g_force': 1.2})).status_code == 422


async def test_closed_hospital_skip(seeded_env):
    db, store = seeded_env
    hospital = await db.get(Hospital, 'HOSP-BHD-DHH')
    hospital.icu_beds_available = 0
    hospital.anesthetist_on_duty = False
    await sync_hospital_ttl(hospital, store)
    result = await select_best_hospital(db, 21.0574, 86.4963, 'HEAD', 7, store)
    assert result['selected'] is None or result['selected']['hospital_id'] != hospital.id


async def test_chaos_alias_and_authorization(client):
    assert (await client.post('/api/v1/chaos/kill_ai', json={'enabled': True})).status_code == 401
    headers = await login(client, 'DISPATCHER')
    response = await client.post('/api/v1/chaos/kill_ai', headers=headers, json={'enabled': True})
    assert response.status_code == 200
    assert response.json()['switches']['kill_voice_ai'] is True
    assert (await client.post('/api/v1/chaos/unknown', headers=headers, json={'enabled': True})).status_code == 400


async def test_all_unready_hospitals_escalate(seeded_env):
    db, store = seeded_env
    for hospital in (await db.execute(select(Hospital))).scalars():
        hospital.icu_beds_available = 0
        hospital.anesthetist_on_duty = False
        await sync_hospital_ttl(hospital, store)
    result = await select_best_hospital(db, 21.0574, 86.4963, 'HEAD', 7, store)
    assert result['selected'] is None
    assert result['status'] == 'NO_SAFE_HOSPITAL_ESCALATE'
