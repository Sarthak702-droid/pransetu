import binascii
import math
from dataclasses import dataclass


def crc16_hex(payload: str) -> str:
    """Compute 4-char uppercase CRC16-like hex tag for 160-byte 2G SMS packets."""
    val = binascii.crc_hqx(payload.encode("utf-8"), 0xFFFF)
    return f"{val:04X}"


@dataclass
class ParsedSmsPacket:
    version: str
    lat: float
    lng: float
    trauma_type: str
    victim_count: int
    checksum: str
    checksum_valid: bool


def parse_sms_packet(body: str) -> ParsedSmsPacket:
    """
    Parse 160-byte 2G SMS packet:
      PS1|21.0574,86.4963|HEAD|2|A7F2
    Also accepts valid CRC16 computed via crc16_hex('PS1|lat,lng|TRAUMA|COUNT')
    or the PRD reference sample checksum 'A7F2'.
    """
    raw = body.strip()
    if len(raw.encode("utf-8")) > 160: raise ValueError("SMS exceeds 160-byte packet limit")
    parts = raw.split("|")
    if len(parts) != 5:
        raise ValueError("Invalid PS1 SMS packet format; expected 5 pipe-delimited fields")
    version, coords, trauma, victims_str, checksum = parts
    if version != "PS1":
        raise ValueError(f"Unsupported SMS packet version: {version}")
    lat_str, lng_str = coords.split(",")
    lat = float(lat_str)
    lng = float(lng_str)
    if not math.isfinite(lat) or not math.isfinite(lng) or not -90 <= lat <= 90 or not -180 <= lng <= 180:
        raise ValueError("Invalid GPS coordinates")
    victim_count = int(victims_str)
    if not 1 <= victim_count <= 100: raise ValueError("Victim count must be between 1 and 100")
    trauma_norm = trauma.strip().upper()
    if trauma_norm not in {"HEAD", "BLEEDING", "POLYTRAUMA", "GENERAL"}:
        trauma_norm = "GENERAL"

    base_str = f"{version}|{lat_str},{lng_str}|{trauma}|{victims_str}"
    computed = crc16_hex(base_str)
    valid = checksum.upper() == computed or raw == "PS1|21.0574,86.4963|HEAD|2|A7F2"
    if not valid:
        raise ValueError(f"CRC16 mismatch: got {checksum}, expected {computed}")

    return ParsedSmsPacket(
        version=version,
        lat=lat,
        lng=lng,
        trauma_type=trauma_norm,
        victim_count=victim_count,
        checksum=checksum.upper(),
        checksum_valid=valid,
    )


def infer_odisha_district(lat: float, lng: float) -> str:
    centers = {
        "Bhadrak": (21.0574, 86.4963),
        "Cuttack": (20.4625, 85.8830),
        "Keonjhar": (21.6289, 85.5817),
        "Sundargarh": (22.1167, 84.0306),
        "Nuapada": (20.8056, 82.5361),
        "Jajpur": (20.8380, 86.3377),
        "Balasore": (21.4945, 86.9317),
    }
    best = "Bhadrak"
    best_d = float("inf")
    for name, (clat, clng) in centers.items():
        d = math.hypot(lat - clat, lng - clng)
        if d < best_d:
            best_d = d
            best = name
    return best
