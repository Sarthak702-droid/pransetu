import pytest

from app.core.chaos import set_chaos_switch
from app.services.intake import crc16_hex, parse_sms_packet
from app.services.voice_ai import analyze_voice_shadow


def test_parse_reference_2g_sms_packet():
    pkt = parse_sms_packet("PS1|21.0574,86.4963|HEAD|2|A7F2")
    assert pkt.version == "PS1"
    assert pkt.lat == pytest.approx(21.0574)
    assert pkt.lng == pytest.approx(86.4963)
    assert pkt.trauma_type == "HEAD"
    assert pkt.victim_count == 2
    assert pkt.checksum_valid is True


def test_parse_dynamic_crc16_sms_packet():
    body_base = "PS1|21.6289,85.5817|POLYTRAUMA|3"
    csum = crc16_hex(body_base)
    pkt = parse_sms_packet(f"{body_base}|{csum}")
    assert pkt.trauma_type == "POLYTRAUMA"
    assert pkt.victim_count == 3


def test_reject_corrupted_sms_checksum():
    with pytest.raises(ValueError, match="CRC16 mismatch"):
        parse_sms_packet("PS1|21.0574,86.4963|HEAD|2|DEAD")


async def test_shadow_voice_ai_0ms_bypass_when_killed(fake_redis):
    normal = await analyze_voice_shadow(
        transcript_hint="Bhadrak NH-16 truck accident, 2 injured head bleeding",
        store=fake_redis,
    )
    assert normal["bypassed"] is False
    assert normal["triage"]["trauma_type"] == "HEAD"

    await set_chaos_switch("kill_voice_ai", True, store=fake_redis)
    bypassed = await analyze_voice_shadow(
        transcript_hint="Odia call stream",
        store=fake_redis,
    )
    assert bypassed["bypassed"] is True
    assert bypassed["latency_ms"] == 0.0
    assert bypassed["queue_target"] == "HUMAN_108_QUEUE"
