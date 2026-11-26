"""Offline regression tests for the RevLink vehicle bridge."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deps/ledfx"))

from ledfx.revlink_bridge import RevLinkBridge


class RevLinkBridgeTests(unittest.TestCase):

    def setUp(self):
        self.now = 100.0
        self.published = []

        self.bridge = RevLinkBridge(
            publish=lambda data: self.published.append(dict(data)),
            clock=lambda: self.now,
        )

    def send(self, **overrides):
        message = {
            "protocol": "skidfx-ecu",
            "version": 1,
            "type": "telemetry",
            "seq": 100,
            "uptime_ms": 5000,
            "source": "Holley_CAN1",
            "rpm": 900.0,
            "rpm_valid": True,
            "rpm_age_ms": 30,
            "tps_percent": 7.8,
            "tps_valid": True,
            "tps_age_ms": 30,
            "speed_mph": None,
            "speed_valid": False,
            "speed_age_ms": 30,
            "ecu_data": "RECEIVING",
            "demo": False,
        }

        message.update(overrides)

        data = (json.dumps(message) + "\n").encode()
        return self.bridge.feed(data)

    def test_rpm_tps_reach_existing_fields(self):
        self.send()
        values = self.published[-1]

        self.assertEqual(values["engine_rpm"], 900.0)
        self.assertEqual(values["throttle_percent"], 7.8)
        self.assertIsNone(values["vehicle_speed_kmh"])

    def test_native_speed_converts_to_ledfx_kmh(self):
        self.send(
            speed_mph=42.0,
            speed_valid=True,
            speed_age_ms=25,
        )

        # RevLink preserves mph; LedFx consumes km/h.
        self.assertEqual(self.bridge.extra["speed_mph"], 42.0)
        self.assertAlmostEqual(
            self.published[-1]["vehicle_speed_kmh"],
            42.0 * 1.609344,
        )

    def test_battery_voltage_reaches_inspect_data(self):
        self.send(extra={
            "battery_voltage_v": {
                "value": 14.42,
                "valid": True,
                "age_ms": 35,
            },
        })
        self.assertEqual(
            self.published[-1]["ecu_voltage"], 14.42
        )

    def test_zero_rpm_is_valid(self):
        self.send(rpm=0)
        self.assertEqual(
            self.published[-1]["engine_rpm"], 0.0
        )
        self.assertTrue(self.bridge.ecu_receiving)

    def test_timeout_clears_measurements(self):
        self.send()
        self.now += 0.80
        self.bridge.tick()

        self.assertIsNone(
            self.published[-1]["engine_rpm"]
        )
        self.assertFalse(self.bridge.ecu_receiving)

    def test_short_gap_preserves_reading(self):
        self.send()
        before = len(self.published)

        self.now += 0.30
        self.bridge.tick()

        self.assertEqual(len(self.published), before)

    def test_ecu_no_fresh_data(self):
        self.send()
        self.send(ecu_data="NO_FRESH_DATA")

        self.assertIsNone(
            self.published[-1]["engine_rpm"]
        )

    def test_invalid_speed_never_becomes_zero(self):
        self.send(speed_kmh=0, speed_valid=False)

        self.assertIsNone(
            self.published[-1]["vehicle_speed_kmh"]
        )

    def test_disconnect_clears_and_resets(self):
        self.send()
        self.bridge.disconnect()

        self.assertFalse(self.bridge.ecu_receiving)
        self.assertIsNone(
            self.published[-1]["engine_rpm"]
        )
        self.assertEqual(self.bridge.parser.rejected, 0)

    def test_optional_sensors_preserved(self):
        self.send(extra={
            "oil_pressure_psi": {
                "value": 286.18,
                "valid": True,
                "age_ms": 40,
            },
            "battery_voltage_v": {
                "value": 14.54,
                "valid": True,
                "age_ms": 40,
            },
        })

        self.assertEqual(
            self.bridge.extra["oil_pressure_psi"], 286.18
        )
        self.assertEqual(
            self.bridge.extra["battery_voltage_v"], 14.54
        )

    def test_demo_does_not_publish_live_data(self):
        self.send(demo=True)

        self.assertFalse(self.bridge.ecu_receiving)
        self.assertIsNone(
            self.published[-1]["engine_rpm"]
        )


if __name__ == "__main__":
    unittest.main()
