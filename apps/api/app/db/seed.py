from datetime import datetime, timezone
from geoalchemy2.elements import WKTElement
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import AmbulanceUnit, Hospital, RakshakResponder
from app.db.redis_client import RedisStore, redis_store

SEED_HOSPITALS = [
    # Bhadrak NH-16 Corridor (Core Demo Zone)
    {
        "id": "HOSP-BHD-DHH",
        "name": "DHH Bhadrak Trauma Center",
        "district": "Bhadrak",
        "tier": "DHH",
        "lat": 21.0592,
        "lng": 86.5155,
        "mappls_eloc": "BHD101",
        "phone": "+916784250100",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 4,
        "er_load_pct": 45,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000142",
        "crew_rating_avg": 3.4,
    },
    {
        "id": "HOSP-BHD-PVT1",
        "name": "Salandi Multi-Specialty Trauma ER (Empanelled)",
        "district": "Bhadrak",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 21.0845,
        "lng": 86.5480,
        "mappls_eloc": "BHD204",
        "phone": "+916784250204",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 8,
        "er_load_pct": 25,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000881",
        "crew_rating_avg": 4.8,
    },
    {
        "id": "HOSP-BHD-PVT2",
        "name": "Kalinga Care Neuro & Ortho Hospital, Bhadrak",
        "district": "Bhadrak",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 21.0310,
        "lng": 86.4620,
        "mappls_eloc": "BHD309",
        "phone": "+916784250309",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 5,
        "er_load_pct": 35,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000899",
        "crew_rating_avg": 4.6,
    },
    {
        "id": "HOSP-BHD-SDH",
        "name": "SDH Chandbali Stabilization Unit",
        "district": "Bhadrak",
        "tier": "DHH",
        "lat": 20.7741,
        "lng": 86.7405,
        "mappls_eloc": "BHD410",
        "phone": "+916786220112",
        "ct_scan_active": False,
        "blood_bank_active": True,
        "anesthetist_on_duty": False,
        "icu_beds_available": 1,
        "er_load_pct": 60,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000190",
        "crew_rating_avg": 3.2,
    },
    # Cuttack / Bhubaneswar Coastal Tertiary Hub
    {
        "id": "HOSP-CTC-SCB",
        "name": "SCB Medical College & Trauma ICU, Cuttack",
        "district": "Cuttack",
        "tier": "MEDICAL_COLLEGE",
        "lat": 20.4718,
        "lng": 85.8907,
        "mappls_eloc": "CTC001",
        "phone": "+916712414355",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 18,
        "er_load_pct": 70,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000001",
        "crew_rating_avg": 4.5,
    },
    {
        "id": "HOSP-CTC-ASH",
        "name": "Ashwini Trauma & Critical Care, Cuttack",
        "district": "Cuttack",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 20.4912,
        "lng": 85.8442,
        "mappls_eloc": "CTC214",
        "phone": "+916712363001",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 10,
        "er_load_pct": 30,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000512",
        "crew_rating_avg": 4.7,
    },
    {
        "id": "HOSP-BLS-DHH",
        "name": "FM Medical College & DHH Balasore",
        "district": "Balasore",
        "tier": "MEDICAL_COLLEGE",
        "lat": 21.4945,
        "lng": 86.9317,
        "mappls_eloc": "BLS101",
        "phone": "+916782262011",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 7,
        "er_load_pct": 50,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000201",
        "crew_rating_avg": 4.2,
    },
    # Mining & Tribal Corridors (Keonjhar, Jajpur, Sundargarh, Nuapada)
    {
        "id": "HOSP-KEJ-DHH",
        "name": "DD Medical College & DHH Keonjhar",
        "district": "Keonjhar",
        "tier": "MEDICAL_COLLEGE",
        "lat": 21.6289,
        "lng": 85.5817,
        "mappls_eloc": "KEJ101",
        "phone": "+916766255410",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 6,
        "er_load_pct": 48,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000305",
        "crew_rating_avg": 4.1,
    },
    {
        "id": "HOSP-KEJ-PVT",
        "name": "Joda Tata Steel Mining Trauma Hospital",
        "district": "Keonjhar",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 22.0125,
        "lng": 85.4292,
        "mappls_eloc": "KEJ208",
        "phone": "+916767272108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 9,
        "er_load_pct": 20,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000333",
        "crew_rating_avg": 4.8,
    },
    {
        "id": "HOSP-JJP-DHH",
        "name": "DHH Jajpur Road Trauma Wing",
        "district": "Jajpur",
        "tier": "DHH",
        "lat": 20.9472,
        "lng": 86.1268,
        "mappls_eloc": "JJP102",
        "phone": "+916728222108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": False,
        "icu_beds_available": 2,
        "er_load_pct": 65,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000401",
        "crew_rating_avg": 3.5,
    },
    {
        "id": "HOSP-JJP-PVT",
        "name": "Kalinganagar Tata Medica Trauma ER",
        "district": "Jajpur",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 20.9718,
        "lng": 86.0285,
        "mappls_eloc": "JJP219",
        "phone": "+916726242108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 11,
        "er_load_pct": 22,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000422",
        "crew_rating_avg": 4.9,
    },
    {
        "id": "HOSP-SNG-IGH",
        "name": "Ispat General Hospital (IGH), Rourkela",
        "district": "Sundargarh",
        "tier": "PRIVATE_EMPANELLED",
        "lat": 22.2564,
        "lng": 84.8536,
        "mappls_eloc": "SNG101",
        "phone": "+916612640108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 14,
        "er_load_pct": 30,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000601",
        "crew_rating_avg": 4.7,
    },
    {
        "id": "HOSP-SNG-DHH",
        "name": "DHH Sundargarh NTPC Medical College",
        "district": "Sundargarh",
        "tier": "MEDICAL_COLLEGE",
        "lat": 22.1167,
        "lng": 84.0306,
        "mappls_eloc": "SNG204",
        "phone": "+916622272108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 5,
        "er_load_pct": 40,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000615",
        "crew_rating_avg": 4.2,
    },
    {
        "id": "HOSP-NPD-DHH",
        "name": "DHH Nuapada Tribal Stabilization ICU",
        "district": "Nuapada",
        "tier": "DHH",
        "lat": 20.8056,
        "lng": 82.5361,
        "mappls_eloc": "NPD101",
        "phone": "+916678223108",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 3,
        "er_load_pct": 42,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000701",
        "crew_rating_avg": 4.0,
    },
    {
        "id": "HOSP-BBS-AIIMS",
        "name": "AIIMS Bhubaneswar Apex Trauma Center",
        "district": "Khordha",
        "tier": "MEDICAL_COLLEGE",
        "lat": 20.2314,
        "lng": 85.7751,
        "mappls_eloc": "BBS001",
        "phone": "+916742476789",
        "ct_scan_active": True,
        "blood_bank_active": True,
        "anesthetist_on_duty": True,
        "icu_beds_available": 20,
        "er_load_pct": 55,
        "pm_rahat_empanelled": True,
        "abdm_hfr_id": "IN2110000010",
        "crew_rating_avg": 4.9,
    },
]

# 25 Odisha Rakshak Volunteers (First 5 within 2 km of Bhadrak NH-16 crash spot 21.0574, 86.4963)
SEED_RAKSHAKS = [
    ("RAK-01", "Subrat Mohanty", "+919437000101", "Bhadrak", "NH-16 Charampa", 21.0595, 86.4981, "RAKSHAK"),
    ("RAK-02", "Priyadarshini Nayak", "+919437000102", "Bhadrak", "NH-16 Gelpur", 21.0532, 86.4910, "RAKSHAK"),
    ("RAK-03", "Bikram Keshari Jena", "+919437000103", "Bhadrak", "NH-16 Bypass", 21.0630, 86.5020, "JUNIOR_RAKSHAK"),
    ("RAK-04", "Satyajit Rout", "+919437000104", "Bhadrak", "Dahanigadia", 21.0510, 86.5045, "RAKSHAK"),
    ("RAK-05", "Rashmita Das", "+919437000105", "Bhadrak", "Bonth Chhak", 21.0662, 86.4892, "RAKSHAK"),
    ("RAK-06", "Manas Ranjan Panda", "+919437000106", "Bhadrak", "Randia 3.5km", 21.0840, 86.5120, "RAKSHAK"),
    ("RAK-07", "Alok Kumar Sahoo", "+919437000107", "Bhadrak", "Asurali 4.2km", 21.0280, 86.4710, "JUNIOR_RAKSHAK"),
    ("RAK-08", "Truptimayee Swain", "+919437000108", "Bhadrak", "Puruna Bazar", 21.0560, 86.5290, "RAKSHAK"),
    ("RAK-09", "Debasis Behera", "+919437000109", "Bhadrak", "Bhadrak Station", 21.0710, 86.5190, "RAKSHAK"),
    ("RAK-10", "Chandan Mallick", "+919437000110", "Bhadrak", "Kuans", 21.0440, 86.5140, "JUNIOR_RAKSHAK"),
    ("RAK-11", "Sushanta Parida", "+919437000111", "Cuttack", "Manguli NH-16", 20.5140, 85.9180, "RAKSHAK"),
    ("RAK-12", "Lopamudra Tripathy", "+919437000112", "Cuttack", "OMP Square", 20.4640, 85.8990, "RAKSHAK"),
    ("RAK-13", "Prasant Biswal", "+919437000113", "Cuttack", "Phulnakhara", 20.3820, 85.8620, "RAKSHAK"),
    ("RAK-14", "Rakesh Mahanta", "+919437000114", "Keonjhar", "NH-49 Rimuli", 21.8420, 85.5680, "RAKSHAK"),
    ("RAK-15", "Anjali Munda", "+919437000115", "Keonjhar", "Joda Mining Gate", 22.0160, 85.4350, "JUNIOR_RAKSHAK"),
    ("RAK-16", "Hemant Majhi", "+919437000116", "Keonjhar", "Ghatgaon NH-20", 21.4040, 85.8990, "RAKSHAK"),
    ("RAK-17", "Niranjan Soren", "+919437000117", "Sundargarh", "Rajgangpur SH-10", 22.1920, 84.5810, "RAKSHAK"),
    ("RAK-18", "Deepika Ekka", "+919437000118", "Sundargarh", "Vedvyas Chowk", 22.2440, 84.7880, "RAKSHAK"),
    ("RAK-19", "Kailash Oram", "+919437000119", "Sundargarh", "Bonai Ghat", 21.8160, 84.9590, "JUNIOR_RAKSHAK"),
    ("RAK-20", "Jitendra Sabar", "+919437000120", "Nuapada", "NH-353 Khariar", 20.2890, 82.7670, "RAKSHAK"),
    ("RAK-21", "Sunita Majhi", "+919437000121", "Nuapada", "Jonk Bridge", 20.8080, 82.5410, "RAKSHAK"),
    ("RAK-22", "Bhabani Sankar", "+919437000122", "Nuapada", "Komna Ghat", 20.5140, 82.6620, "JUNIOR_RAKSHAK"),
    ("RAK-23", "Soumya Ranjan Kar", "+919437000123", "Jajpur", "Panikoili NH-16", 20.9220, 86.2150, "RAKSHAK"),
    ("RAK-24", "Tapaswini Pati", "+919437000124", "Jajpur", "Chandikhole", 20.7010, 86.1220, "RAKSHAK"),
    ("RAK-25", "Gourav Senapati", "+919437000125", "Balasore", "Soro NH-16", 21.2880, 86.6910, "RAKSHAK"),
]

SEED_AMBULANCES = [
    ("AMB-BHD-01", "OD-108-BHD-01", "Bhadrak", "1080", 21.0450, 86.4820),
    ("AMB-BHD-02", "OD-108-BHD-02", "Bhadrak", "1080", 21.0780, 86.5210),
    ("AMB-CTC-01", "OD-108-CTC-01", "Cuttack", "1080", 20.4810, 85.8820),
    ("AMB-KEJ-01", "OD-108-KEJ-01", "Keonjhar", "1080", 21.6410, 85.5910),
    ("AMB-SNG-01", "OD-108-SNG-01", "Sundargarh", "1080", 22.2310, 84.8410),
    ("AMB-NPD-01", "OD-108-NPD-01", "Nuapada", "1080", 20.7990, 82.5320),
]


async def sync_hospital_ttl(
    hospital: Hospital, store: RedisStore = redis_store, ttl: int | None = None
) -> None:
    settings = get_settings()
    ttl_sec = ttl if ttl is not None else settings.hospital_ttl_seconds
    await store.set_json(
        f"hosp:status:{hospital.id}",
        {
            "hospital_id": hospital.id,
            "ct_scan_active": hospital.ct_scan_active,
            "blood_bank_active": hospital.blood_bank_active,
            "anesthetist_on_duty": hospital.anesthetist_on_duty,
            "icu_beds_available": hospital.icu_beds_available,
            "er_load_pct": hospital.er_load_pct,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        ex=ttl_sec,
    )


async def seed_database(db: AsyncSession, store: RedisStore = redis_store) -> dict[str, int]:
    """Idempotently seed Odisha hospitals, Rakshaks, ambulances, and 6h Redis TTLs."""
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    hospitals_added = 0
    for h_data in SEED_HOSPITALS:
        existing = await db.get(Hospital, h_data["id"])
        if not existing:
            point = WKTElement(f"POINT({h_data['lng']} {h_data['lat']})", srid=4326) if is_pg else None
            hosp = Hospital(**h_data, location=point)
            db.add(hosp)
            hospitals_added += 1
        else:
            hosp = existing
        await sync_hospital_ttl(hosp, store)

    rakshaks_added = 0
    for r_id, name, phone, district, zone, lat, lng, tier in SEED_RAKSHAKS:
        existing_r = await db.get(RakshakResponder, r_id)
        if not existing_r:
            point = WKTElement(f"POINT({lng} {lat})", srid=4326) if is_pg else None
            db.add(
                RakshakResponder(
                    id=r_id,
                    full_name=name,
                    phone=phone,
                    district=district,
                    zone=zone,
                    lat=lat,
                    lng=lng,
                    location=point,
                    is_active=True,
                    whatsapp_opt_in=True,
                    trained_tier=tier,
                )
            )
            rakshaks_added += 1

    ambs_added = 0
    for a_id, call_sign, district, pin, lat, lng in SEED_AMBULANCES:
        res = await db.execute(select(AmbulanceUnit).where(AmbulanceUnit.id == a_id))
        if not res.scalar_one_or_none():
            db.add(
                AmbulanceUnit(
                    id=a_id,
                    call_sign=call_sign,
                    district=district,
                    device_pin=pin,
                    lat=lat,
                    lng=lng,
                    status="AVAILABLE",
                )
            )
            ambs_added += 1

    await db.commit()
    return {
        "hospitals_added": hospitals_added,
        "rakshaks_added": rakshaks_added,
        "ambulances_added": ambs_added,
    }
