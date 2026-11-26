import Checkbox from '@mui/material/Checkbox'
import { useEffect, useRef, useState } from 'react'
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Collapse,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  TextField,
  Typography
} from '@mui/material'
import BluetoothIcon from '@mui/icons-material/Bluetooth'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import EditIcon from '@mui/icons-material/Edit'
import DeleteIcon from '@mui/icons-material/Delete'
import DataUsageIcon from '@mui/icons-material/DataUsage'
import { Ledfx } from '../../api/ledfx'

// Bluetooth adapters are sensor inputs, not WLED output devices.
interface SavedBluetoothDevice {
  name: string
  address: string
  source: string
  protocol?: 'elm327' | 'revlink'
  selected?: boolean
}

const BluetoothSavedDevices = () => {
  const [devices, setDevices] = useState<SavedBluetoothDevice[]>([])
  const [selectingVehicle, setSelectingVehicle] = useState(false)
  const [selectionError, setSelectionError] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)
  // STEP 233: independent link/ECU statuses for the active adapter.
  const [liveStatus, setLiveStatus] = useState<{
    address: string | null
    state: string
    running: boolean
    bluetooth_connected: boolean
    ecu_responding: boolean
  } | null>(null)

  useEffect(() => {
    if (devices.length === 0) return
    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const poll = async () => {
      try {
        const response = await Ledfx(
          `/api/vehicle_live?refresh=${Date.now()}`, 'GET', undefined, false
        )
        if (active && response?.status === 'success') {
          setLiveStatus(response.data ?? null)
        }
      } catch {
        if (active) setLiveStatus(null)
      } finally {
        if (active) timer = setTimeout(() => { void poll() }, 1500)
      }
    }
    void poll()
    return () => {
      active = false
      if (timer !== undefined) clearTimeout(timer)
    }
  }, [devices.length])

  // Edit and delete use separate confirmation dialogs.
  const [editing, setEditing] = useState<SavedBluetoothDevice | null>(null)
  const [deleting, setDeleting] = useState<SavedBluetoothDevice | null>(null)
  const [editName, setEditName] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  // STEP 227: Live Inspect Data reads the persistent worker's published data.
  // Closing the dialog stops UI polling only, not the Bluetooth worker.
  const [inspecting, setInspecting] = useState<SavedBluetoothDevice | null>(null)
  const [inspectLoading, setInspectLoading] = useState(false)
  // Changing this ID invalidates pending responses when the dialog closes.
  const inspectRequestId = useRef(0)
  const [, setInspectError] = useState('')
  const [inspectEcu, setInspectEcu] = useState(false)
  const [inspectConnected, setInspectConnected] = useState(false)
  const [inspectValues, setInspectValues] = useState<{
    engine_rpm: number | null
    throttle_percent: number | null
    vehicle_speed_kmh: number | null
    ecu_voltage: number | null
  } | null>(null)

  // STEP 310: Save one manually selected vehicle data source.
  // Selection does not open or close any Bluetooth socket yet.
  const selectVehicle = async (address: string) => {
    if (selectingVehicle) return

    setSelectingVehicle(true)
    setSelectionError('')

    try {
      const response = await Ledfx(
        '/api/bluetooth_devices',
        'PUT',
        { action: 'select', address },
        false
      )

      if (response?.status !== 'success') {
        throw new Error('Could not save selected vehicle.')
      }

      setDevices((current) =>
        current.map((device) => ({
          ...device,
          selected:
            device.address.toUpperCase() === address.toUpperCase()
        }))
      )
    } catch (error) {
      setSelectionError(
        error instanceof Error
          ? error.message
          : 'Vehicle selection failed.'
      )
    } finally {
      setSelectingVehicle(false)
    }
  }

  const closeInspection = () => {
    // Never wait for a Bluetooth/ECU request to finish before closing.
    inspectRequestId.current += 1
    setInspecting(null)
    setInspectLoading(false)
  }

  const openInspection = (device: SavedBluetoothDevice) => {
    inspectRequestId.current += 1
    setInspectLoading(false)
    setInspecting(device)
    setInspectValues(null)
    setInspectEcu(false)
    setInspectConnected(false)
    setInspectError('')
  }

  // Begin the shared connection once; read fresh snapshots while this dialog is open.
  // Requests never overlap, and late responses cannot change a closed/reopened dialog.
  useEffect(() => {
    if (!inspecting) return

    let active = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const requestId = ++inspectRequestId.current
    const address = inspecting.address

    // Use the saved protocol. Older RevLink entries may not have
    // a protocol field, so recognize the original advertised name.
    const protocol =
      inspecting.protocol === 'revlink'
        ? 'revlink'
        : inspecting.protocol === 'elm327'
          ? 'elm327'
          : inspecting.name.trim().toLowerCase() === 'skidfx_revlink'
            ? 'revlink'
            : 'elm327'

    const valid = () => active && requestId === inspectRequestId.current

    const poll = async () => {
      try {
        const response = await Ledfx(
          `/api/vehicle_live?refresh=${Date.now()}`,
          'GET',
          undefined,
          false
        )
        if (!valid()) return
        if (response?.status !== 'success') {
          throw new Error('Live vehicle status unavailable')
        }
        const data = response.data
        if (data?.address !== address) {
          setInspectError('A different Bluetooth adapter is currently in use.')
          return
        }
        setInspectValues(data?.measurements ?? null)
        setInspectEcu(data?.ecu_responding === true)
        setInspectConnected(data?.bluetooth_connected === true)
        setInspectError(data?.error ? String(data.error) : '')
      } catch {
        if (valid()) {
          setInspectConnected(false)
          setInspectError('Live vehicle status unavailable. Retrying...')
        }
      } finally {
        if (valid()) timer = setTimeout(() => { void poll() }, 1000)
      }
    }

    const begin = async () => {
      setInspectLoading(true)
      try {
        const response = await Ledfx(
          '/api/vehicle_live',
          'POST',
          { action: 'start', address, protocol },
          false
        )
        if (!valid()) return
        if (response?.status !== 'success') {
          throw new Error('Could not start live vehicle monitoring')
        }
        setInspectLoading(false)
        await poll()
      } catch (error) {
        if (!valid()) return
        setInspectLoading(false)
        setInspectError(
          error instanceof Error ? error.message : 'Could not start live vehicle monitoring.'
        )
      }
    }

    void begin()
    return () => {
      active = false
      inspectRequestId.current += 1
      if (timer !== undefined) clearTimeout(timer)
    }
  }, [inspecting])

  const isRevLinkInspect =
    inspecting?.protocol === 'revlink' ||
    (inspecting?.protocol == null &&
      inspecting?.name.trim().toLowerCase() === 'skidfx_revlink')

  const formatReading = (value: number | null | undefined, units: string, digits = 0) =>
    typeof value === 'number' && Number.isFinite(value)
      ? `${value.toFixed(digits)} ${units}`
      : 'Unavailable'

  // Retrieve saved adapters without initiating a Bluetooth connection.
  const loadDevices = async () => {
    const response = await Ledfx(
      `/api/bluetooth_devices?refresh=${Date.now()}`,
      'GET',
      undefined,
      false
    )

    if (
      response?.status !== 'success' ||
      !Array.isArray(response.data?.saved_devices)
    ) {
      throw new Error('Could not retrieve saved Bluetooth adapters.')
    }

    return response.data.saved_devices as SavedBluetoothDevice[]
  }

  useEffect(() => {
    let active = true

    void loadDevices()
      .then((saved) => {
        if (active) {
          setDevices(saved)
          setError('')
        }
      })
      .catch(() => {
        if (active) setError('Could not load saved Bluetooth devices.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  // Refresh the displayed cards after an API operation.
  const refreshDevices = async () => {
    const saved = await loadDevices()
    setDevices(saved)
    setError('')
  }

  // The Add dialog lives in a different part of the page.
  // Refresh our cards when it announces a successful Bluetooth add.
  useEffect(() => {
    let active = true

    const onBluetoothChanged = () => {
      void loadDevices()
        .then((saved) => {
          if (active) {
            setDevices(saved)
            setError('')
          }
        })
        .catch(() => {
          if (active) {
            setError('Could not refresh saved Bluetooth devices.')
          }
        })
    }

    window.addEventListener(
      'skidfx-bluetooth-devices-changed',
      onBluetoothChanged
    )

    return () => {
      active = false
      window.removeEventListener(
        'skidfx-bluetooth-devices-changed',
        onBluetoothChanged
      )
    }
  }, [])

  // Rename a saved adapter without changing its MAC address.
  const handleEdit = async () => {
    if (!editing || !editName.trim() || busy) return

    setBusy(true)
    setActionError('')

    try {
      const response = await Ledfx(
        '/api/bluetooth_devices',
        'PUT',
        {
          action: 'edit',
          name: editName.trim(),
          address: editing.address,
          source: editing.source
        },
        false
      )

      if (response?.status !== 'success') {
        setActionError(
          response?.payload?.reason ||
          'Could not update Bluetooth device.'
        )
        return
      }

      const saved = await loadDevices()
      const updatedDevice = saved.find(
        (device) => device.address === editing.address
      )

      if (!updatedDevice || updatedDevice.name !== editName.trim()) {
        setActionError('Bluetooth rename was not confirmed by the server.')
        return
      }

      setDevices(saved)
      setError('')
      setEditing(null)
      setExpanded(null)
    } catch {
      setActionError('Could not update Bluetooth device.')
    } finally {
      setBusy(false)
    }
  }

  // Remove only the saved LedFx adapter record.
  // This does not unpair the device from Android.
  const handleDelete = async () => {
    if (!deleting || busy) return

    setBusy(true)
    setActionError('')

    try {
      const response = await Ledfx(
        '/api/bluetooth_devices',
        'DELETE',
        { data: { address: deleting.address } },
        false
      )

      if (response?.status !== 'success') {
        setActionError(
          response?.payload?.reason ||
          'Could not delete Bluetooth device.'
        )
        return
      }

      const saved = await loadDevices()

      if (saved.some((device) => device.address === deleting.address)) {
        setActionError('Bluetooth deletion was not confirmed by the server.')
        return
      }

      setDevices(saved)
      setError('')
      setDeleting(null)
      setExpanded(null)
    } catch {
      setActionError('Could not delete Bluetooth device.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Box sx={{ width: '100%', maxWidth: 1100, px: 2, mt: 3, mb: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Typography variant="h6">
          <BluetoothIcon sx={{ verticalAlign: 'middle', mr: 1 }} />
          Bluetooth Devices
        </Typography>
        <Button
          size="small"
          disabled={busy || loading}
          onClick={() => {
            void refreshDevices().catch(() => {
              setError('Could not refresh saved Bluetooth devices.')
            })
          }}
        >
          REFRESH
        </Button>
      </Box>

      {loading ? (
        <CircularProgress size={24} />
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : devices.length === 0 ? (
        <Typography color="text.secondary">
          No Bluetooth adapters saved. Use the + button to add one.
        </Typography>
      ) : (
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: {
              xs: 'repeat(2, minmax(0, 1fr))',
              sm: 'repeat(3, minmax(0, 1fr))',
              md: 'repeat(4, minmax(0, 1fr))'
            },
            gap: 1.5,
            width: '100%'
          }}
        >
          {devices.map((device) => {
            const isExpanded = expanded === device.address

            // STEP 365: Only the matching adapter can show
            // an active Bluetooth or ECU data connection.
            const statusMatches =
              liveStatus?.address?.toUpperCase() ===
              device.address.toUpperCase()

            const bluetoothConnected =
              statusMatches && liveStatus?.bluetooth_connected === true

            const ecuConnected =
              statusMatches && liveStatus?.ecu_responding === true

            return (
              <Card
                key={device.address}
                sx={{
                  minWidth: 0,
                  borderRadius: 3,
                  bgcolor: 'background.paper',
                  alignSelf: 'start'
                }}
              >
                <CardContent
                  sx={{
                    p: 1.5,
                    '&:last-child': { pb: 1.5 }
                  }}
                >
                  <Box
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      mb: 1
                    }}
                  >
                    {/* STEP 371: Right-aligned Active selection. */}
                    <Box
                      sx={{
                        display: 'flex',
                        alignItems: 'center',
                        minWidth: 0,
                        ml: 2,
                        mr: 0.5
                      }}
                    >
                      <Checkbox
                        size="small"
                        checked={device.selected === true}
                        disabled={selectingVehicle}
                        onChange={() => {
                          // Active devices cannot be unchecked.
                          // Select another adapter to switch vehicles.
                          if (!device.selected) {
                            void selectVehicle(device.address)
                          }
                        }}
                        inputProps={{
                          'aria-label': `Active vehicle: ${device.name}`
                        }}
                        sx={{ p: 0.5 }}
                      />

                      <Typography variant="caption" noWrap>
                        Active
                      </Typography>
                    </Box>

                    <IconButton
                      size="small"
                      aria-label={'Options for ' + device.name}
                      aria-expanded={isExpanded}
                      onClick={() =>
                        setExpanded(isExpanded ? null : device.address)
                      }
                    >
                      <ExpandMoreIcon
                        sx={{
                          transform: isExpanded
                            ? 'rotate(180deg)'
                            : 'rotate(0deg)',
                          transition: 'transform 0.2s'
                        }}
                      />
                    </IconButton>
                  </Box>

                  <Typography
                    variant="subtitle1"
                    fontWeight={600}
                    noWrap
                    title={device.name}
                  >
                    {device.name}
                  </Typography>

                  <Typography
                    variant="caption"
                    color="text.secondary"
                    sx={{
                      display: 'block',
                      overflowWrap: 'anywhere',
                      fontSize: '0.7rem'
                    }}
                  >
                    {device.address}
                  </Typography>

                  {selectionError && (
                    <Alert severity="error" sx={{ mt: 1 }}>
                      {selectionError}
                    </Alert>
                  )}

                  {/* STEP 365: Compact, independent connection indicators. */}
                  <Box
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 4,
                      mt: 0.75,
                      mb: 0.25
                    }}
                  >
                    {/* Bluetooth socket connection */}
                    <Box
                      role="img"
                      aria-label={
                        bluetoothConnected
                          ? 'Bluetooth connected'
                          : 'Bluetooth disconnected'
                      }
                      sx={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        gap: 0.25
                      }}
                    >
                      <BluetoothIcon
                        sx={{
                          fontSize: 31,
                          color: bluetoothConnected
                            ? '#22c55e'
                            : '#ffffff'
                        }}
                      />
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ fontSize: '0.65rem' }}
                      >
                        Bluetooth
                      </Typography>
                    </Box>

                    {/* Check Engine symbol: fresh ECU data received */}
                    <Box
                      role="img"
                      aria-label={
                        ecuConnected
                          ? 'ECU data receiving'
                          : 'ECU data unavailable'
                      }
                      sx={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        gap: 0.25
                      }}
                    >
                      <Box
                        component="svg"
                        viewBox="0 0 100 100"
                        aria-hidden="true"
                        sx={{
                          width: 31,
                          height: 31,
                          color: ecuConnected
                            ? '#22c55e'
                            : '#ffffff',
                          fill: 'none',
                          stroke: 'currentColor',
                          strokeWidth: 8,
                          strokeLinecap: 'round',
                          strokeLinejoin: 'round'
                        }}
                      >
                        {/* ECU microchip housing */}
                        <rect
                          x="23"
                          y="23"
                          width="54"
                          height="54"
                          rx="4"
                        />

                        {/* Three pins on each side */}
                        <path d="M34 7 V23 M50 7 V23 M66 7 V23" />
                        <path d="M34 77 V93 M50 77 V93 M66 77 V93" />
                        <path d="M7 34 H23 M7 50 H23 M7 66 H23" />
                        <path d="M77 34 H93 M77 50 H93 M77 66 H93" />

                        {/* Inner chip */}
                        <rect
                          x="35"
                          y="35"
                          width="30"
                          height="30"
                          rx="2"
                          strokeWidth="6"
                        />

                        {/* Lightning bolt */}
                        <path
                          d="M54 39 L44 52 H53 L47 62
                             L58 49 H49 Z"
                          fill="currentColor"
                          stroke="none"
                        />
                      </Box>
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ fontSize: '0.65rem' }}
                      >
                        ECU
                      </Typography>
                    </Box>
                  </Box>

                  <Collapse in={isExpanded} timeout="auto" unmountOnExit>
                    <Box
                      sx={{
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 0.5,
                        mt: 1.5
                      }}
                    >
                      <Button
                        size="small"
                        startIcon={<DataUsageIcon />}
                        disabled={!device.selected || selectingVehicle}
                        onClick={() => openInspection(device)}
                      >
                        INSPECT DATA
                      </Button>

                      {!device.selected && (
                        <Typography
                          variant="caption"
                          color="text.secondary"
                        >
                          Select this vehicle to inspect live data.
                        </Typography>
                      )}

                      <Button
                        size="small"
                        startIcon={<EditIcon />}
                        onClick={() => {
                          setActionError('')
                          setEditName(device.name)
                          setEditing(device)
                        }}
                      >
                        EDIT
                      </Button>

                      <Button
                        size="small"
                        startIcon={<DeleteIcon />}
                        onClick={() => {
                          setActionError('')
                          setDeleting(device)
                        }}
                      >
                        DELETE
                      </Button>
                    </Box>
                  </Collapse>
                </CardContent>
              </Card>
            )
          })}
        </Box>
      )}

      {/* STEP 227: Live Inspect Data with independent CLOSE action. */}
      <Dialog
        open={inspecting !== null}
        onClose={closeInspection}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>Inspect Data</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 0.5 }}>
            {inspecting?.name}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {inspecting?.address}
          </Typography>
          <Typography variant="body2" sx={{ mt: 1.5, mb: 1.5 }}>
            {inspectLoading
              ? 'Starting live Bluetooth monitoring...'
              : `Bluetooth: ${inspectConnected ? 'Connected' : 'Not Connected'} | ECU data: ${inspectEcu ? 'Receiving' : 'No data'}`}
          </Typography>
          {([
            [isRevLinkInspect ? 'Engine RPM' : 'Engine RPM (010C)',
              formatReading(inspectValues?.engine_rpm, 'RPM')],
            [isRevLinkInspect ? 'Throttle Position' : 'Throttle position (0111)',
              formatReading(inspectValues?.throttle_percent, '%', 1)],
            [isRevLinkInspect ? 'Vehicle Speed' : 'Vehicle speed (010D)',
              formatReading(inspectValues?.vehicle_speed_kmh, 'km/h')],
            [isRevLinkInspect ? 'Battery Voltage' : 'ECU voltage (0142)',
              formatReading(inspectValues?.ecu_voltage, 'V', 2)]
          ] as [string, string][]).map(([label, value]) => (
            <Box key={label} sx={{ display: 'flex', justifyContent: 'space-between', gap: 2, py: 0.7 }}>
              <Typography variant="body2">{label}</Typography>
              <Typography variant="body2" sx={{ fontWeight: 600, textAlign: 'right' }}>
                {value}
              </Typography>
            </Box>
          ))}

          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
            Live measurements refresh automatically while this window is open. Unavailable means no recent valid ECU reading.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={closeInspection}>
            CLOSE
          </Button>
          {/* The shared worker continues after CLOSE; no separate READ DATA request is needed. */}
        </DialogActions>
      </Dialog>

      {/* Rename dialog: Bluetooth address remains unchanged. */}
      <Dialog
        open={editing !== null}
        onClose={() => { if (!busy) setEditing(null) }}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>Edit Bluetooth Device</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            fullWidth
            margin="dense"
            label="Device name"
            value={editName}
            onChange={(event) => setEditName(event.target.value)}
            inputProps={{ maxLength: 100 }}
          />

          <Typography variant="caption" color="text.secondary">
            {editing?.address}
          </Typography>

          {actionError && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {actionError}
            </Alert>
          )}
        </DialogContent>

        <DialogActions>
          <Button
            disabled={busy}
            onClick={() => setEditing(null)}
          >
            CANCEL
          </Button>
          <Button
            disabled={busy || !editName.trim()}
            onClick={() => void handleEdit()}
          >
            SAVE
          </Button>
        </DialogActions>
      </Dialog>

      {/* Confirm removal before changing the saved configuration. */}
      <Dialog
        open={deleting !== null}
        onClose={() => { if (!busy) setDeleting(null) }}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>Delete Bluetooth Device?</DialogTitle>

        <DialogContent>
          <Typography>
            Remove {deleting?.name} from LedFx?
          </Typography>

          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ mt: 1 }}
          >
            This will not unpair the device from Android.
          </Typography>

          {actionError && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {actionError}
            </Alert>
          )}
        </DialogContent>

        <DialogActions>
          <Button
            disabled={busy}
            onClick={() => setDeleting(null)}
          >
            CANCEL
          </Button>
          <Button
            color="error"
            disabled={busy}
            onClick={() => void handleDelete()}
          >
            DELETE
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

export default BluetoothSavedDevices
