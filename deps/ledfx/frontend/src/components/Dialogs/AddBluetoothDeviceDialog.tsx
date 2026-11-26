import { useEffect, useState } from 'react'
import { Ledfx } from '../../api/ledfx'
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Typography,
  CircularProgress,
  List,
  ListItemButton,
  ListItemText
} from '@mui/material'

interface BluetoothDevice {
  name: string
  address: string
  source: string
}

interface AddBluetoothDeviceDialogProps {
  open: boolean
  onClose: () => void
}

const AddBluetoothDeviceDialog = ({
  open,
  onClose
}: AddBluetoothDeviceDialogProps) => {
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [refreshCount, setRefreshCount] = useState(0)
  const [permissionRequired, setPermissionRequired] = useState(false)
  const [requestingPermission, setRequestingPermission] = useState(false)
  const [message, setMessage] = useState('')
  const [devices, setDevices] = useState<BluetoothDevice[]>([])
  const [selectedAddress, setSelectedAddress] = useState<string | null>(null)
  const [savedAddresses, setSavedAddresses] = useState<string[]>([])
  const [duplicateAddress, setDuplicateAddress] = useState<string | null>(null)

  // Red highlighting identifies a device already saved in LedFx.
  const selectedAlreadyAdded =
    selectedAddress !== null &&
    (
      savedAddresses.includes(selectedAddress.toUpperCase()) ||
      duplicateAddress === selectedAddress.toUpperCase()
    )

  useEffect(() => {
    if (!open) return

    let active = true
    setLoading(true)
    setMessage('')
    setDevices([])
    setSavedAddresses([])
    setDuplicateAddress(null)
    setSelectedAddress(null)
    setPermissionRequired(false)

    void (async () => {
      try {
        const response = await Ledfx('/api/bluetooth_devices', 'GET')
        if (!active) return

        if (response?.status === 'success') {
          setDevices(response.data?.devices || [])
          setSavedAddresses(
            (response.data?.saved_devices || []).map(
              (device: BluetoothDevice) => device.address.toUpperCase()
            )
          )
          setPermissionRequired(response.data?.permission_required === true)
          setMessage(
            response.data?.message ||
            'No Bluetooth devices available.'
          )
        } else {
          setMessage('Could not retrieve Bluetooth devices.')
        }
      } catch {
        if (active) {
          setMessage('Bluetooth device API is unavailable.')
        }
      } finally {
        if (active) setLoading(false)
      }
    })()

    return () => {
      active = false
    }
  }, [open, refreshCount])

  const requestPermission = async () => {
    setRequestingPermission(true)
    try {
      const response = await Ledfx('/api/bluetooth_devices', 'POST')
      setMessage(
        response?.data?.message ||
        'Check the Android Bluetooth permission prompt.'
      )
    } catch {
      setMessage('Could not request Bluetooth permission.')
    } finally {
      setRequestingPermission(false)
    }
  }

  const saveDevice = async () => {
    const device = devices.find(
      (item) => item.address === selectedAddress
    )

    if (!device || saving || selectedAlreadyAdded) return

    setSaving(true)
    setMessage('')

    try {
      const response = await Ledfx(
        '/api/bluetooth_devices',
        'PUT',
        {
          name: device.name,
          address: device.address,
          source: device.source
        },
        false
      )

      if (response?.status === 'success') {
        // Notify the mounted Devices tab before closing the dialog.
        window.dispatchEvent(new Event('skidfx-bluetooth-devices-changed'))
        onClose()
      } else {
        const reason =
          response?.payload?.reason ||
          response?.data?.message ||
          'Could not save Bluetooth device.'

        if (/already added/i.test(reason)) {
          setDuplicateAddress(device.address.toUpperCase())
        }

        setMessage(reason)
      }
    } catch {
      setMessage('Bluetooth device saving failed.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Add Bluetooth Device</DialogTitle>

      <DialogContent>
        <Typography variant="body2">
          Select a Bluetooth OBD-II or CAN adapter.
        </Typography>

        {loading ? (
          <CircularProgress size={24} sx={{ mt: 2 }} />
        ) : devices.length > 0 ? (
          <List
            sx={{
              maxHeight: 240,
              overflowY: 'auto',
              overscrollBehavior: 'contain'
            }}
          >
            {devices.map((device) => (
              <ListItemButton
                key={device.address}
                selected={selectedAddress === device.address}
                onClick={() => {
                  setSelectedAddress(device.address)
                  setDuplicateAddress(null)
                  setMessage('')
                }}
                sx={
                  selectedAddress === device.address &&
                  (
                    savedAddresses.includes(device.address.toUpperCase()) ||
                    duplicateAddress === device.address.toUpperCase()
                  )
                    ? {
                        bgcolor: 'rgba(211, 47, 47, 0.18)',
                        '&.Mui-selected': {
                          bgcolor: 'rgba(211, 47, 47, 0.24)'
                        },
                        '&.Mui-selected:hover': {
                          bgcolor: 'rgba(211, 47, 47, 0.32)'
                        }
                      }
                    : undefined
                }
              >
                <ListItemText
                  primary={device.name}
                  secondary={`${device.address} (${device.source})`}
                />
              </ListItemButton>
            ))}
          </List>
        ) : (
          <Typography color="text.secondary" sx={{ mt: 2 }}>
            {message}
          </Typography>
        )}

        {selectedAlreadyAdded ? (
          <Typography
            sx={{ mt: 1, fontWeight: 700, color: '#ff5252' }}
          >
            Device already added
          </Typography>
        ) : message && devices.length > 0 ? (
          <Typography color="text.secondary" sx={{ mt: 1 }}>
            {message}
          </Typography>
        ) : null}
      </DialogContent>

      <DialogActions>
        <Button
          onClick={() => setRefreshCount((count) => count + 1)}
          disabled={loading}
        >
          REFRESH DEVICES
        </Button>
        {permissionRequired && (
          <Button
            onClick={() => void requestPermission()}
            disabled={requestingPermission}
          >
            ALLOW BLUETOOTH ACCESS
          </Button>
        )}
        <Button onClick={onClose} disabled={saving}>
          CANCEL
        </Button>
        <Button
          onClick={() => void saveDevice()}
          disabled={!selectedAddress || loading || saving || selectedAlreadyAdded}
        >
          {saving ? 'SAVING...' : 'ADD'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

export default AddBluetoothDeviceDialog
