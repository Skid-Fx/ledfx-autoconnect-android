// Step 249 - Vehicle tuning controls reuse the original LedFx BladeSlider.
// This component is used only by RPM, SPEED, and TPS. Stock LedFx effects are untouched.
import BladeSlider from '../components/Number/BladeSlider'

type Props = {
  label: string
  value: number
  minimum: number
  maximum: number
  step: number
  disabled: boolean
  unit: string
  onCommit: (value: number) => void
}

const VehicleTuningSlider = ({
  label, value, minimum, maximum, step, disabled, unit, onCommit
}: Props) => {
  // A fixed 100% TPS maximum needs its thumb on the RIGHT; a fixed 0 km/h
  // SPEED minimum needs its thumb on the LEFT. Use a display range for these
  // controls, but never allow editing their actual fixed values.
  const fixed = !Number.isFinite(minimum) || !Number.isFinite(maximum) || maximum <= minimum
  const lower = Number.isFinite(minimum) ? minimum : 0
  const upper = Number.isFinite(maximum) ? Math.max(lower, maximum) : lower
  const displayMinimum = fixed ? 0 : lower
  const displayMaximum = fixed ? Math.max(100, upper, 1) : upper
  const safeValue = Number.isFinite(value)
    ? Math.max(lower, Math.min(upper, value))
    : lower

  // Keep units in the outlined legend only. The stock numeric input has no
  // extra unit label on its right-hand side.
  const normalizedUnit = unit.trim().toLowerCase()
  const hasUnit = label.toLowerCase().includes(normalizedUnit)
  const suffix = normalizedUnit === 'km/h' || normalizedUnit === '%'
    ? ` (${unit})`
    : ` ${unit}`
  const title = hasUnit || !unit.trim() ? label : `${label}${suffix}`

  const commit = (_field: string, nextValue: unknown) => {
    if (disabled || fixed) return
    const parsed = typeof nextValue === 'number' ? nextValue : Number(nextValue)
    if (!Number.isFinite(parsed)) return
    // The backend validates dependent Min/Max/Trigger limits as well. Clamp
    // here for immediate UI safety if the user types an out-of-range value.
    const clamped = Math.max(lower, Math.min(upper, parsed))
    const snapped = step > 0
      ? lower + Math.round((clamped - lower) / step) * step
      : clamped
    const valid = Math.max(lower, Math.min(upper, snapped))
    if (valid !== safeValue) onCommit(valid)
  }

  return (
    <BladeSlider
      full
      hideDesc
      commitOnBlur
      schema={{
        title,
        minimum: displayMinimum,
        maximum: displayMaximum,
        default: safeValue
      }}
      model={{ vehicle_tuning_value: safeValue }}
      model_id="vehicle_tuning_value"
      step={step}
      disabled={disabled || fixed}
      onChange={commit}
      style={{ width: '100%' }}
    />
  )
}

export default VehicleTuningSlider
