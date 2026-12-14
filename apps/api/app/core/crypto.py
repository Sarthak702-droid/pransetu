import base64
import hashlib
import hmac
import io
import json
from datetime import datetime, timezone
from typing import Any

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.config import get_settings


def sign_payload(payload: dict[str, Any]) -> str:
    settings = get_settings()
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(
        settings.rah_veer_signing_key.encode("utf-8"),
        canonical,
        hashlib.sha256,
    ).hexdigest()


def verify_signature(payload: dict[str, Any], signature: str) -> bool:
    expected = sign_payload(payload)
    return hmac.compare_digest(expected, signature)


def build_qr_png_base64(content: str) -> str:
    img = qrcode.make(content)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def generate_rah_veer_pdf_bytes(
    receipt_id: str,
    incident_code: str,
    responder_name: str,
    responder_phone: str,
    hospital_name: str,
    district: str,
    signature: str,
    qr_payload: dict[str, Any],
) -> bytes:
    """Generate a signed PDF certificate for the ₹25,000 Rah-Veer Good Samaritan reward."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    pdf.setFillColorRGB(0.043, 0.071, 0.129)
    pdf.rect(0, height - 110, width, 110, fill=1, stroke=0)

    pdf.setFillColorRGB(0.0, 0.831, 0.714)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(42, height - 52, "PRANASETU — ODISHA GOLDEN HOUR GRID")
    pdf.setFillColorRGB(0.961, 0.651, 0.137)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(42, height - 76, "OFFICIAL RAH-VEER (GOOD SAMARITAN) ₹25,000 REWARD RECEIPT")

    pdf.setFillColorRGB(0.06, 0.09, 0.16)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(42, height - 150, f"Receipt ID: {receipt_id}")
    pdf.setFont("Helvetica", 11)
    lines = [
        f"Incident Case Code: {incident_code}",
        f"District: {district}, Odisha",
        f"Verified Responder / Good Samaritan: {responder_name}",
        f"Registered Mobile: {responder_phone}",
        f"Receiving Trauma Hospital: {hospital_name}",
        "Statutory Reward Eligible: INR 25,000 (MoRTH Rah-Veer Scheme + Good Samaritan Immunity)",
        f"Issued At (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"HMAC-SHA256 Proof: {signature[:48]}...",
    ]
    y = height - 180
    for line in lines:
        pdf.drawString(42, y, line)
        y -= 24

    qr_img = qrcode.make(json.dumps({"payload": qr_payload, "sig": signature}))
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    pdf.drawImage(ImageReader(qr_buf), width - 190, height - 360, width=140, height=140)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(width - 188, height - 375, "Scan to Verify Cryptographic Proof")

    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(
        42,
        64,
        "Protected under Section 134A Motor Vehicles Act (Good Samaritan Legal Immunity). Offline-verifiable cryptographic receipt.",
    )
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def generate_offline_edar_pdf_bytes(
    edar_id: str,
    incident_code: str,
    district: str,
    police_station: str,
    sla_stage: str,
    payload: dict[str, Any],
    signature: str,
) -> bytes:
    """Generate signed offline e-DAR + PM-RAHAT admission packet when NIC govt server is down."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    pdf.setFillColorRGB(0.043, 0.071, 0.129)
    pdf.rect(0, height - 105, width, 105, fill=1, stroke=0)
    pdf.setFillColorRGB(1.0, 0.30, 0.31)
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawString(42, height - 48, "PRANASETU OFFLINE e-DAR & PM-RAHAT SIGNED PACKET")
    pdf.setFillColorRGB(0.961, 0.651, 0.137)
    pdf.setFont("Helvetica", 10)
    pdf.drawString(42, height - 72, "CIRCUIT BREAKER ACTIVE: QUEUED IN TRANSACTIONAL OUTBOX FOR AUTO-SYNC")

    pdf.setFillColorRGB(0.06, 0.09, 0.16)
    pdf.setFont("Helvetica", 11)
    lines = [
        f"e-DAR Draft ID: {edar_id}",
        f"Incident Case: {incident_code} ({district})",
        f"Police Station Jurisdiction: {police_station}",
        f"Current Escalation Stage: {sla_stage}",
        f"Hospital Locked: {payload.get('hospital_name', 'N/A')}",
        f"PM-RAHAT Cashless Cover: INR {payload.get('pm_rahat_amount_inr', 150000):,}",
        f"Crash Coordinates: {payload.get('lat')}, {payload.get('lng')}",
        f"Offline Cryptographic Digest: {signature[:52]}...",
    ]
    y = height - 145
    for line in lines:
        pdf.drawString(42, y, line)
        y -= 24

    qr_img = qrcode.make(json.dumps({"edar_id": edar_id, "incident": incident_code, "sig": signature}))
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    pdf.drawImage(ImageReader(qr_buf), width - 190, height - 335, width=140, height=140)
    pdf.showPage()
    pdf.save()
    return buf.getvalue()
