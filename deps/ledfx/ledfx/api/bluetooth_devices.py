"""Bluetooth sensor discovery API for LedFx AutoConnect.

Bluetooth OBD-II and CAN adapters are sensor inputs, not LED output
devices. Keep them separate from the existing LedFx device registry.
"""

from ledfx.api import RestEndpoint

def _selected_address(sensors):
    """Return the first explicitly selected saved adapter."""
    return next(
        (
            str(s["address"]).upper()
            for s in sensors
            if isinstance(s, dict)
            and s.get("selected") is True
            and s.get("address")
        ),
        None,
    )


def _normalize_selection(sensors, preferred=None):
    """Ensure exactly one selection when saved adapters exist."""
    addresses = [
        str(s["address"]).upper()
        for s in sensors
        if isinstance(s, dict) and s.get("address")
    ]

    if not addresses:
        return None

    current = _selected_address(sensors)

    if preferred in addresses:
        winner = preferred
    elif current in addresses:
        winner = current
    else:
        winner = addresses[0]

    for sensor in sensors:
        if not isinstance(sensor, dict):
            continue
        if str(sensor.get("address", "")).upper() == winner:
            sensor["selected"] = True
        else:
            sensor.pop("selected", None)

    return winner


def _replacement_after_delete(sensors, deleted):
    """Next displayed adapter, or previous if deleting the last."""
    addresses = [
        str(s["address"]).upper()
        for s in sensors
        if isinstance(s, dict) and s.get("address")
    ]

    if deleted not in addresses:
        return None

    current = _selected_address(sensors)
    remaining = [a for a in addresses if a != deleted]

    if not remaining:
        return None

    if current in remaining:
        return current

    if current is None:
        return remaining[0]

    index = addresses.index(deleted)
    return remaining[min(index, len(remaining) - 1)]




class BluetoothDevicesEndpoint(RestEndpoint):
    """Provide Bluetooth sensor discovery information to the frontend."""

    ENDPOINT_PATH = "/api/bluetooth_devices"

    def _schedule_vehicle_switch(self):
        """Apply saved selection using the existing worker."""
        sensors = self._ledfx.config.get("bluetooth_sensors", [])
        # STEP 315: Apply a saved selection without restarting LedFx.
        # The existing worker owns the only Bluetooth socket.
        # Never block the HTTP request waiting for an Android socket.
        import asyncio
        import logging

        vehicle_log = logging.getLogger(__name__)

        previous_task = getattr(
            self._ledfx,
            "_skidfx_vehicle_switch_task",
            None,
        )
        if previous_task is not None and not previous_task.done():
            previous_task.cancel()

        selected_sensor = next(
            (
                sensor for sensor in sensors
                if isinstance(sensor, dict)
                and sensor.get("selected") is True
            ),
            None,
        )

        async def apply_vehicle_selection():
            try:
                from ledfx.vehicle_live import worker

                if selected_sensor is None:
                    worker.stop()
                    vehicle_log.info(
                        "SkidFx vehicle input disabled"
                    )
                    return

                address = selected_sensor["address"]
                protocol = selected_sensor.get("protocol")

                if protocol is None:
                    name = str(
                        selected_sensor.get("name", "")
                    ).strip().lower()

                    protocol = (
                        "revlink"
                        if name == "skidfx_revlink"
                        and selected_sensor.get("source") == "paired"
                        else "elm327"
                    )

                # An already-running connection to the same device
                # needs no interruption.
                current = worker.status()
                if (
                    current.get("running")
                    and current.get("address") == address
                    and current.get("protocol") == protocol
                ):
                    return

                # Disconnect the old adapter before trying the new one.
                worker.stop()

                # worker.stop() returns immediately. The Android
                # Bluetooth thread may need time to close its socket.
                # worker.start() rejects overlapping worker threads.
                for attempt in range(100):
                    await asyncio.sleep(0.2)
                    try:
                        worker.start(
                            address,
                            protocol=protocol,
                        )
                    except RuntimeError as exc:
                        if "still stopping or using another adapter" in str(exc):
                            continue
                        raise
                    else:
                        vehicle_log.info(
                            "SkidFx vehicle selected: %s (%s)",
                            selected_sensor.get("name"),
                            protocol,
                        )
                        return

                vehicle_log.error(
                    "SkidFx vehicle switch timed out: %s",
                    address,
                )

            except asyncio.CancelledError:
                raise
            except Exception:
                # Vehicle Bluetooth is optional. Errors must
                # never interrupt the web UI or WLED output.
                vehicle_log.exception(
                    "SkidFx vehicle switch failed"
                )

        self._ledfx._skidfx_vehicle_switch_task = (
            asyncio.create_task(apply_vehicle_selection())
        )

    async def get(self):
        """List paired Android Bluetooth devices without starting a scan."""
        import asyncio

        try:
            from android_bluetooth import get_paired_devices

            # Android Bluetooth calls run outside the LedFx event loop.
            result = await asyncio.to_thread(get_paired_devices)

        except ImportError:
            result = {
                "devices": [],
                "error": "Android Bluetooth interface is unavailable.",
            }

        devices = result.get("devices", [])
        error = result.get("error")
        permission_required = result.get("permission_required", False)

        if error:
            message = error
        elif not devices:
            message = "No paired Bluetooth devices found."
        else:
            message = f"{len(devices)} paired Bluetooth device(s) found."

        # SkidFx: Include saved Bluetooth sensor inputs separately
        # from paired Android devices and WLED lighting outputs.
        saved_devices = [
            dict(sensor)
            for sensor in self._ledfx.config.get("bluetooth_sensors", [])
            if isinstance(sensor, dict)
        ]

        return await self.request_success(
            data={
                "devices": devices,
                "saved_devices": saved_devices,
                "scanning": False,
                "supported": not bool(error),
                "permission_required": permission_required,
                "message": message,
            }
        )

    async def post(self):
        """Ask Android to display its Bluetooth permission prompt."""
        import asyncio

        try:
            from android_bluetooth import request_bluetooth_permission

            requested = await asyncio.to_thread(
                request_bluetooth_permission
            )
        except ImportError:
            return await self.request_success(
                data={
                    "requested": False,
                    "message": "Android Bluetooth interface is unavailable.",
                }
            )

        return await self.request_success(
            data={
                "requested": requested,
                "message": (
                    "Bluetooth permission request sent."
                    if requested
                    else "Could not request Bluetooth permission."
                ),
            }
        )

    async def put(self, request):
        """Save a Bluetooth sensor without creating an LED output device."""
        import re

        from ledfx.config import save_config

        try:
            data = await request.json()
        except (ValueError, TypeError):
            return await self.invalid_request("Invalid Bluetooth device data.")

        if not isinstance(data, dict):
            return await self.invalid_request("Expected a Bluetooth device object.")

        name = data.get("name")
        address = data.get("address")
        source = data.get("source", "paired")

        # STEP 309: Select exactly one saved Bluetooth vehicle source.
        # Selection is independent of Bluetooth connection status.
        # A missing address clears the selection (Vehicle data disabled).
        if data.get("action") == "select":
            sensors = self._ledfx.config.setdefault(
                "bluetooth_sensors", []
            )

            selected_address = data.get("address")

            if selected_address is None:
                return await self.invalid_request(
                    "Select another saved device to change the active vehicle."
                )

            if selected_address is not None:
                if not isinstance(selected_address, str):
                    return await self.invalid_request(
                        "Invalid Bluetooth address."
                    )

                selected_address = selected_address.strip().upper()

                if not re.fullmatch(
                    r"[0-9A-F]{2}(?::[0-9A-F]{2}){5}",
                    selected_address,
                ):
                    return await self.invalid_request(
                        "Invalid Bluetooth address."
                    )

                if not any(
                    isinstance(sensor, dict)
                    and str(sensor.get("address", "")).upper()
                    == selected_address
                    for sensor in sensors
                ):
                    return await self.invalid_request(
                        "Selected Bluetooth device is not saved."
                    )

            # Keep a complete copy so failed config saves can
            # restore the original selection and other settings.
            previous = [
                dict(sensor) if isinstance(sensor, dict) else sensor
                for sensor in sensors
            ]

            for sensor in sensors:
                if not isinstance(sensor, dict):
                    continue

                if (
                    selected_address is not None
                    and str(sensor.get("address", "")).upper()
                    == selected_address
                ):
                    sensor["selected"] = True
                else:
                    sensor.pop("selected", None)

            try:
                save_config(
                    self._ledfx.config,
                    self._ledfx.config_dir,
                )
            except Exception:
                sensors[:] = previous
                raise

            self._schedule_vehicle_switch()

            return await self.request_success(
                data={
                    "selected_address": selected_address,
                    "message": (
                        "Vehicle data source selected."
                        if selected_address is not None
                        else "Vehicle data source disabled."
                    ),
                }
            )

        if not isinstance(name, str) or not name.strip():
            return await self.invalid_request("Bluetooth device name is required.")

        if not isinstance(address, str):
            return await self.invalid_request("Bluetooth address is required.")

        address = address.strip().upper()

        if not re.fullmatch(r"[0-9A-F]{2}(?::[0-9A-F]{2}){5}", address):
            return await self.invalid_request("Invalid Bluetooth MAC address.")

        if source not in ("paired", "ble"):
            return await self.invalid_request("Unsupported Bluetooth source.")

        sensors = self._ledfx.config.setdefault("bluetooth_sensors", [])

        # SkidFx: edit an existing saved Bluetooth sensor.
        # The MAC address identifies the adapter and cannot be changed.
        if data.get("action") == "edit":
            existing = next(
                (
                    sensor for sensor in sensors
                    if isinstance(sensor, dict)
                    and str(sensor.get("address", "")).upper() == address
                ),
                None,
            )

            if existing is None:
                return await self.invalid_request(
                    "Bluetooth device not found."
                )

            old_name = existing.get("name")
            existing["name"] = name.strip()[:100]

            try:
                save_config(self._ledfx.config, self._ledfx.config_dir)
            except Exception:
                existing["name"] = old_name
                raise

            return await self.request_success(
                data={
                    "device": dict(existing),
                    "message": "Bluetooth device updated successfully.",
                }
            )

        if any(
            isinstance(sensor, dict)
            and str(sensor.get("address", "")).upper() == address
            for sensor in sensors
        ):
            return await self.invalid_request("Bluetooth device already added.")

        # SkidFx Step 305:
        # Identify RevLink by its Bluetooth advertised name.
        # Device names remain editable without changing protocol.
        #
        # "source" describes Android discovery (paired/ble).
        # "protocol" describes the actual data format.
        #
        # Only the verified RevLink name selects JSON Lines v1.
        # Existing OBD-II adapters retain ELM327 behavior.
        protocol = (
            "revlink"
            if source == "paired"
            and name.strip().lower() == "skidfx_revlink"
            else "elm327"
        )

        sensor = {
            "name": name.strip()[:100],
            "address": address,
            "source": source,
            "protocol": protocol,
        }

        previous = [
            dict(s) if isinstance(s, dict) else s
            for s in sensors
        ]
        previous_active = _selected_address(sensors)

        sensors.append(sensor)

        # STEP 364: Newly added devices become Active immediately.
        # Existing adapters are deselected, never deleted.
        new_active = _normalize_selection(sensors, address)

        try:
            save_config(self._ledfx.config, self._ledfx.config_dir)
        except Exception:
            sensors[:] = previous
            raise

        if new_active != previous_active:
            self._schedule_vehicle_switch()

        return await self.request_success(
            data={
                "device": sensor,
                "message": "Bluetooth device saved successfully.",
            }
        )

    async def delete(self, request):
        """Remove a saved Bluetooth adapter, not its Android pairing."""
        # SkidFx: delete a saved Bluetooth sensor.
        import re

        from ledfx.config import save_config

        try:
            data = await request.json()
        except (ValueError, TypeError):
            return await self.invalid_request(
                "Invalid Bluetooth delete request."
            )

        if not isinstance(data, dict):
            return await self.invalid_request(
                "Expected Bluetooth device data."
            )

        address = data.get("address")

        if not isinstance(address, str):
            return await self.invalid_request(
                "Bluetooth address is required."
            )

        address = address.strip().upper()

        if not re.fullmatch(
            r"[0-9A-F]{2}(?::[0-9A-F]{2}){5}", address
        ):
            return await self.invalid_request(
                "Invalid Bluetooth MAC address."
            )

        sensors = self._ledfx.config.setdefault(
            "bluetooth_sensors", []
        )

        original_sensors = [
            dict(s) if isinstance(s, dict) else s
            for s in sensors
        ]
        previous_active = _selected_address(sensors)
        replacement = _replacement_after_delete(sensors, address)

        sensors[:] = [
            sensor for sensor in sensors
            if not (
                isinstance(sensor, dict)
                and str(sensor.get("address", "")).upper() == address
            )
        ]

        if len(sensors) == len(original_sensors):
            return await self.invalid_request(
                "Bluetooth device not found."
            )

        new_active = _normalize_selection(sensors, replacement)

        try:
            save_config(self._ledfx.config, self._ledfx.config_dir)
        except Exception:
            sensors[:] = original_sensors
            raise

        if new_active != previous_active:
            self._schedule_vehicle_switch()

        return await self.request_success(
            data={
                "message": "Bluetooth device deleted successfully.",
            }
        )
