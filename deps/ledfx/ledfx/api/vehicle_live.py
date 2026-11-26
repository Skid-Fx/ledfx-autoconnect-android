"""Nonblocking REST control and snapshot API for the shared live OBD-II service."""
from ledfx.api import RestEndpoint
from ledfx.vehicle_live import worker


class VehicleLiveEndpoint(RestEndpoint):
    ENDPOINT_PATH = '/api/vehicle_live'

    async def get(self, request):
        return await self.request_success(data=worker.status())

    async def post(self, request):
        try:
            payload = await request.json()
        except (ValueError, TypeError):
            return await self.invalid_request('Invalid JSON object')
        if not isinstance(payload, dict):
            return await self.invalid_request('Expected JSON object')
        action = payload.get('action')
        if action == 'stop':
            result = worker.stop()
        elif action == 'start':
            try:
                # Existing callers default to ELM327.
                # RevLink explicitly requests JSON Lines v1 reception.
                protocol = payload.get('protocol', 'elm327')
                result = worker.start(
                    payload.get('address'),
                    protocol=protocol,
                )
            except (ValueError, RuntimeError) as exc:
                return await self.invalid_request(str(exc))
        else:
            return await self.invalid_request('Expected action start or stop')
        return await self.request_success(data=result)
