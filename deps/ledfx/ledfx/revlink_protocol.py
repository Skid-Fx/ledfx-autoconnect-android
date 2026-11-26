"""SkidFx RevLink JSON Lines v1 parsing.

Transport-independent: no Android, Bluetooth, or LedFx imports.
Bluetooth RFCOMM is a byte stream, not a message stream.
"""

import json
import math

PROTOCOL = "skidfx-ecu"
VERSION = 1
MAX_LINE = 8192
MAX_AGE_MS = 500

SIGNALS = {
    "rpm": "engine_rpm",
    "tps_percent": "throttle_percent",
}

EXTRA_SIGNALS = (
    "oil_pressure_psi",
    "coolant_temp_f",
    "fuel_pressure_psi",
    "battery_voltage_v",
    "map_pressure_kpa",
)


def _number(value):
    """Accept finite JSON numbers, never booleans or numeric strings."""
    if type(value) not in (int, float):
        return None
    if not math.isfinite(value):
        return None
    return float(value)


def _valid_measurement(value, valid, age):
    """Invalid, absent, or expired readings must become None."""
    number = _number(value)
    age = _number(age)

    if valid is not True or number is None or age is None:
        return None
    if age < 0 or age > MAX_AGE_MS:
        return None

    return number


def parse_message(line):
    """Parse one complete RevLink v1 JSON record.

    Returns a validated event or None for unsupported/bad records.
    """
    try:
        message = json.loads(line)
    except (ValueError, UnicodeError, TypeError):
        return None

    if not isinstance(message, dict):
        return None

    if (
        message.get("protocol") != PROTOCOL
        or type(message.get("version")) is not int
        or message["version"] != VERSION
    ):
        return None

    kind = message.get("type")
    if kind not in ("hello", "status", "telemetry"):
        return None

    seq = message.get("seq")
    if type(seq) is not int or seq < 0:
        return None

    uptime = message.get("uptime_ms")
    if type(uptime) is not int or uptime < 0:
        return None

    event = {
        "type": kind,
        "seq": seq,
        "uptime_ms": uptime,
        "source": str(message.get("source", ""))[:100],
        "demo": message.get("demo") is True,
    }

    if kind == "hello":
        event["device"] = str(message.get("device", ""))[:100]
        event["firmware"] = str(message.get("firmware", ""))[:100]
        return event

    event["ecu_data"] = (
        "RECEIVING"
        if message.get("ecu_data") == "RECEIVING"
        else "NO_FRESH_DATA"
    )

    if kind == "status":
        event["can_state"] = str(message.get("can_state", ""))[:40]
        return event

    # Simulated values must never activate live vehicle effects.
    if event["demo"]:
        return None

    measurements = {}

    # RevLink uses tps_valid/tps_age_ms, not tps_percent_valid.
    # Match the actual JSON Lines v1 firmware protocol.
    for source_key, target_key in SIGNALS.items():
        prefix = "tps" if source_key == "tps_percent" else source_key
        measurements[target_key] = _valid_measurement(
            message.get(source_key),
            message.get(prefix + "_valid"),
            message.get(prefix + "_age_ms"),
        )

    # RevLink v0.3.6 preserves the raw Holley speed value.
    # Its mph unit claim still requires a nonzero ECU comparison.
    # Do not enable speed effects until the units are verified.
    event["speed_mph"] = _valid_measurement(
        message.get("speed_mph"),
        message.get("speed_valid"),
        message.get("speed_age_ms"),
    )

    # The common LedFx effect interface uses km/h.
    # Keep SPEED unavailable pending unit verification.
    # RevLink transmits native Holley speed in mph.
    # Convert only for LedFx, which consumes km/h.
    # Invalid or stale readings remain None.
    measurements["vehicle_speed_kmh"] = (
        event["speed_mph"] * 1.609344
        if event["speed_mph"] is not None
        else None
    )

    event["measurements"] = measurements

    # Retain optional measurements for future automotive products.
    # Existing LedFx effects will only consume the core measurements.
    extras = message.get("extra")
    if not isinstance(extras, dict):
        extras = {}

    event["extra"] = {}

    for name in EXTRA_SIGNALS:
        item = extras.get(name)
        if not isinstance(item, dict):
            continue
        event["extra"][name] = _valid_measurement(
            item.get("value"),
            item.get("valid"),
            item.get("age_ms"),
        )

    event["has_fresh_data"] = (
        event["ecu_data"] == "RECEIVING"
        and any(value is not None for value in measurements.values())
    )

    return event


class RevLinkStreamParser:
    """Incrementally frame newline-terminated JSON records."""

    def __init__(self):
        self.buffer = bytearray()
        self.discarding = False
        self.rejected = 0

    def feed(self, data):
        """Return complete validated events from incoming bytes."""
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("Expected Bluetooth bytes")

        events = []

        for byte in data:
            if self.discarding:
                if byte == 10:
                    self.discarding = False
                continue

            if byte == 10:
                raw = bytes(self.buffer).rstrip(b"\r")
                self.buffer.clear()

                if not raw:
                    continue

                try:
                    line = raw.decode("utf-8")
                    event = parse_message(line)
                except UnicodeError:
                    event = None

                if event is None:
                    self.rejected += 1
                else:
                    events.append(event)

            elif len(self.buffer) >= MAX_LINE:
                self.buffer.clear()
                self.discarding = True
                self.rejected += 1

            else:
                self.buffer.append(byte)

        return events
