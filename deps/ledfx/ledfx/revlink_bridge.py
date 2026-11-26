"""Connect validated SkidFx RevLink telemetry to LedFx vehicle data.

The Bluetooth transport supplies byte chunks through feed().
This module never opens sockets or sends commands to SkidFx RevLink.

The existing VEEPEAK/ELM327 implementation is not changed.
"""

import time

from ledfx.revlink_protocol import RevLinkStreamParser


EMPTY = {
    "engine_rpm": None,
    "throttle_percent": None,
    "vehicle_speed_kmh": None,
    "ecu_voltage": None,
}


class RevLinkBridge:
    """Validate streaming telemetry and publish live vehicle readings."""

    def __init__(self, publish, clock=None, stale_seconds=0.75):
        self.publish = publish
        self.clock = clock or time.monotonic
        self.stale_seconds = stale_seconds
        self.parser = RevLinkStreamParser()

        self.last_telemetry = None
        self.ecu_receiving = False
        self.device = None
        self.firmware = None
        self.extra = {}

        self.publish(dict(EMPTY))

    def clear(self):
        """Invalidate measurements without disconnecting Bluetooth."""
        self.ecu_receiving = False
        self.last_telemetry = None
        self.extra = {}
        self.publish(dict(EMPTY))

    def feed(self, data):
        """Consume any number of Bluetooth bytes and process full records."""
        events = self.parser.feed(data)

        for event in events:
            kind = event["type"]

            if kind == "hello":
                # A new connection or firmware session invalidates old data.
                self.clear()
                self.device = event.get("device")
                self.firmware = event.get("firmware")

            elif kind == "status":
                # Status is not proof that RPM/TPS are fresh.
                if event["ecu_data"] != "RECEIVING":
                    self.clear()

            elif kind == "telemetry":
                values = event["measurements"]

                if (
                    event["ecu_data"] == "RECEIVING"
                    and event["has_fresh_data"]
                ):
                    # Explicitly clear invalid signals, including SPEED.
                    # Never substitute zero for missing readings.
                    self.publish({
                        "engine_rpm": values.get("engine_rpm"),
                        "throttle_percent": values.get("throttle_percent"),
                        "vehicle_speed_kmh": values.get(
                            "vehicle_speed_kmh"
                        ),
                        # RevLink battery voltage is transmitted in V.
                        # This common field is also used by Inspect Data.
                        "ecu_voltage": event.get(
                            "extra", {}
                        ).get("battery_voltage_v"),
                    })

                    # Retain the native Holley measurements for future
                    # diagnostics without converting their units.
                    self.extra = dict(event.get("extra", {}))
                    self.extra["speed_mph"] = event.get("speed_mph")
                    self.ecu_receiving = True
                    self.last_telemetry = self.clock()

                else:
                    self.clear()

        return events

    def tick(self):
        """Expire old values even while Bluetooth remains connected."""
        if self.last_telemetry is None:
            return

        if self.clock() - self.last_telemetry > self.stale_seconds:
            self.clear()

    def disconnect(self):
        """Discard buffered data and invalidate everything on link loss."""
        self.clear()
        self.parser = RevLinkStreamParser()
        self.device = None
        self.firmware = None
