"""Standalone RevLink protocol regression tests."""

import importlib.util
import json
from pathlib import Path
import unittest

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "deps/ledfx/ledfx/revlink_protocol.py"
)

spec = importlib.util.spec_from_file_location(
    "revlink_protocol", SOURCE
)
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)


def packet(**changes):
    message = {
        "protocol": "skidfx-ecu",
        "version": 1,
        "type": "telemetry",
        "seq": 1771,
        "uptime_ms": 89974,
        "source": "Holley_CAN1",
        "rpm": 906.18,
        "rpm_valid": True,
        "rpm_age_ms": 38,
        "tps_percent": 7.79,
        "tps_valid": True,
        "tps_age_ms": 45,
        "speed_mph": None,
        "speed_valid": False,
        "speed_age_ms": 36,
        "ecu_data": "RECEIVING",
        "demo": False,
    }
    message.update(changes)
    return (json.dumps(message) + "\n").encode()


class RevLinkTests(unittest.TestCase):

    def test_fragmented_reads(self):
        parser = protocol.RevLinkStreamParser()
        data = packet()
        self.assertEqual(parser.feed(data[:17]), [])
        result = parser.feed(data[17:])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["measurements"]["engine_rpm"], 906.18)

    def test_multiple_records(self):
        parser = protocol.RevLinkStreamParser()
        self.assertEqual(len(parser.feed(packet() + packet(seq=1772))), 2)

    def test_valid_engine_off_zero(self):
        event = protocol.parse_message(
            packet(rpm=0).decode().strip()
        )
        self.assertEqual(event["measurements"]["engine_rpm"], 0.0)
        self.assertTrue(event["has_fresh_data"])

    def test_unverified_speed(self):
        event = protocol.parse_message(packet().decode().strip())
        self.assertIsNone(event["measurements"]["vehicle_speed_kmh"])

    def test_native_speed_preserved_and_converted(self):
        event = protocol.parse_message(
            packet(
                speed_mph=35.5,
                speed_valid=True,
                speed_age_ms=30,
            ).decode().strip()
        )
        self.assertEqual(event["speed_mph"], 35.5)
        self.assertAlmostEqual(
            event["measurements"]["vehicle_speed_kmh"],
            35.5 * 1.609344,
        )

    def test_valid_mph_converts_to_kmh(self):
        event = protocol.parse_message(
            packet(
                speed_mph=60.0,
                speed_valid=True,
                speed_age_ms=30,
            ).decode().strip()
        )
        self.assertAlmostEqual(
            event["measurements"]["vehicle_speed_kmh"],
            96.56064,
            places=5,
        )

    def test_invalid_mph_does_not_publish_speed(self):
        event = protocol.parse_message(
            packet(
                speed_mph=60.0,
                speed_valid=False,
                speed_age_ms=30,
            ).decode().strip()
        )
        self.assertIsNone(
            event["measurements"]["vehicle_speed_kmh"]
        )

    def test_stale_native_speed_rejected(self):
        event = protocol.parse_message(
            packet(
                speed_mph=35.5,
                speed_valid=True,
                speed_age_ms=900,
            ).decode().strip()
        )
        self.assertIsNone(event["speed_mph"])

    def test_native_optional_measurements(self):
        event = protocol.parse_message(
            packet(extra={
                "coolant_temp_f": {
                    "value": 178.0,
                    "valid": True,
                    "age_ms": 30,
                },
                "map_pressure_kpa": {
                    "value": 100.3,
                    "valid": True,
                    "age_ms": 30,
                },
            }).decode().strip()
        )
        self.assertEqual(
            event["extra"]["coolant_temp_f"], 178.0
        )
        self.assertEqual(
            event["extra"]["map_pressure_kpa"], 100.3
        )

    def test_stale_reading(self):
        event = protocol.parse_message(
            packet(rpm_age_ms=800).decode().strip()
        )
        self.assertIsNone(event["measurements"]["engine_rpm"])

    def test_demo_rejected(self):
        self.assertIsNone(
            protocol.parse_message(packet(demo=True).decode().strip())
        )

    def test_wrong_version(self):
        self.assertIsNone(
            protocol.parse_message(packet(version=2).decode().strip())
        )

    def test_malformed_line_recovery(self):
        parser = protocol.RevLinkStreamParser()
        result = parser.feed(b'not-json\n' + packet())
        self.assertEqual(parser.rejected, 1)
        self.assertEqual(len(result), 1)

    def test_oversized_line_recovery(self):
        parser = protocol.RevLinkStreamParser()
        parser.feed(b"x" * 9000)
        result = parser.feed(b"\n" + packet())
        self.assertEqual(parser.rejected, 1)
        self.assertEqual(len(result), 1)

    def test_optional_extra(self):
        event = protocol.parse_message(
            packet(extra={
                "oil_pressure_psi": {
                    "value": 286.18,
                    "valid": True,
                    "age_ms": 45,
                }
            }).decode().strip()
        )
        self.assertEqual(event["extra"]["oil_pressure_psi"], 286.18)

    def test_invalid_extra(self):
        event = protocol.parse_message(
            packet(extra={
                "fuel_pressure_psi": {
                    "value": 400,
                    "valid": False,
                    "age_ms": 20,
                }
            }).decode().strip()
        )
        self.assertIsNone(event["extra"]["fuel_pressure_psi"])

    def test_hello_and_status(self):
        base = {
            "protocol": "skidfx-ecu",
            "version": 1,
            "seq": 1,
            "uptime_ms": 1000,
        }

        hello = dict(base, type="hello", device="SkidFx_RevLink")
        status = dict(base, type="status", ecu_data="NO_FRESH_DATA")

        self.assertEqual(
            protocol.parse_message(json.dumps(hello))["device"],
            "SkidFx_RevLink",
        )
        self.assertEqual(
            protocol.parse_message(json.dumps(status))["ecu_data"],
            "NO_FRESH_DATA",
        )


if __name__ == "__main__":
    unittest.main()
