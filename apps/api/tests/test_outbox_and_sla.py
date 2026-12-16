from app.core.chaos import set_chaos_switch
from app.core.crypto import generate_offline_edar_pdf_bytes, generate_rah_veer_pdf_bytes, sign_payload, verify_signature
from app.db.models import Hospital, Incident, OutboxEvent
from app.services.edar_sla import apply_sla_hours, ensure_edar_draft_and_outbox
from app.services.outbox import process_outbox_batch


async def test_outbox_circuit_breaker_and_recovery(seeded_env):
    db, store = seeded_env
    hosp = await db.get(Hospital, "HOSP-BHD-PVT1")
    inc = Incident(
        id="INC-OUTBOX-1",
        case_code="PS-TEST-001",
        source="PHONE_MEMS",
        district="Bhadrak",
        lat=21.0574,
        lng=86.4963,
        trauma_type="HEAD",
        locked_hospital_id=hosp.id,
        pm_rahat_admitted=True,
    )
    db.add(inc)
    await db.flush()

    # Kill Govt e-DAR server before admitting
    await set_chaos_switch("kill_edar_server", True, store=store)
    edar = await ensure_edar_draft_and_outbox(db, inc, hosp, store=store)
    await db.commit()

    res_down = await process_outbox_batch(db, store=store)
    assert res_down["circuit"] == "OPEN"
    assert res_down["deferred"] == 1

    # Verify offline PDF+QR can still be generated while govt server is down
    pdf_bytes = generate_offline_edar_pdf_bytes(
        edar_id=edar.id,
        incident_code=inc.case_code,
        district=edar.district,
        police_station=edar.police_station,
        sla_stage=edar.sla_stage,
        payload=edar.draft_payload,
        signature=edar.offline_pdf_hash,
    )
    assert pdf_bytes.startswith(b"%PDF")

    # Fast-forward SLA: 0h IIC -> 12h SDPO -> 18h SP
    assert edar.sla_stage == "IIC_0H"
    apply_sla_hours(edar, 12.0)
    assert edar.sla_stage == "SDPO_12H"
    apply_sla_hours(edar, 6.0)
    assert edar.sla_stage == "SP_18H"

    # Restore e-DAR server -> Outbox automatically drains to SYNCED
    await set_chaos_switch("kill_edar_server", False, store=store)
    res_up = await process_outbox_batch(db, store=store)
    assert res_up["circuit"] == "CLOSED"
    assert res_up["synced"] == 1

    outbox_row = (await db.get(OutboxEvent, (await db.execute(OutboxEvent.__table__.select())).first().id))
    assert outbox_row.status == "SANDBOX_SIMULATED"


def test_rah_veer_hmac_and_pdf_generation():
    payload = {"incident_id": "INC-1", "responder_name": "Subrat Mohanty", "reward_amount_inr": 25000}
    sig = sign_payload(payload)
    assert verify_signature(payload, sig) is True
    assert verify_signature({**payload, "reward_amount_inr": 50000}, sig) is False

    pdf = generate_rah_veer_pdf_bytes(
        receipt_id="RV-001",
        incident_code="PS-001",
        responder_name="Subrat Mohanty",
        responder_phone="+919437000101",
        hospital_name="Salandi Multi-Specialty Trauma ER",
        district="Bhadrak",
        signature=sig,
        qr_payload=payload,
    )
    assert pdf.startswith(b"%PDF")
