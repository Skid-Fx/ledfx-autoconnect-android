"""Thread-safe, source-agnostic vehicle measurements for LedFx effects.

The Bluetooth worker (or future Holley CAN worker) calls publish().
Effects read snapshot() without blocking I/O. Missing/stale data is None.
"""
import threading
import time

_FIELDS = ('engine_rpm', 'throttle_percent', 'vehicle_speed_kmh', 'ecu_voltage')
_lock = threading.Lock()
_values = {name: None for name in _FIELDS}
_timestamps = {name: 0.0 for name in _FIELDS}


def publish(values):
    """Update only supplied fields; None explicitly marks unavailable."""
    if not isinstance(values, dict):
        raise TypeError('Vehicle data must be a dictionary')
    now = time.monotonic()
    with _lock:
        for name in _FIELDS:
            if name not in values:
                continue
            value = values[name]
            if value is not None:
                try:
                    value = float(value)
                    if not (float('-inf') < value < float('inf')):
                        value = None
                except (ValueError, TypeError, OverflowError):
                    value = None
            _values[name] = value
            _timestamps[name] = now


def snapshot(max_age=3.0):
    """Never return measurements older than max_age seconds."""
    now = time.monotonic()
    with _lock:
        return {
            key: (_values[key] if now - _timestamps[key] <= max_age else None)
            for key in _FIELDS
        }
