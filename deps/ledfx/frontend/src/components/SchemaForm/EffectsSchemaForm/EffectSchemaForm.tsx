import { styled } from '@mui/material/styles'
import BladeBoolean from '../components/Boolean/BladeBoolean'
import BladeSelect from '../components/String/BladeSelect'
import BladeSlider from '../components/Number/BladeSlider'
import VehicleTuningSlider from './VehicleTuningSlider'
import GradientPickerWrapper from '../components/GradientPicker/GradientPicker.wrapper'
import { EffectSchemaFormProps } from './EffectSchemaForm.props'
import useStore from '../../../store/useStore'
import VirtualPickerSchemaForm from '../components/VirtualPicker/VirtualPickerSchemaForm'

const PREFIX = 'EffectSchemaForm'

const classes = {
  bladeSchemaForm: `${PREFIX}-bladeSchemaForm`
}

const Root = styled('div')({
  [`&.${classes.bladeSchemaForm}`]: {
    display: 'flex',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    '& *': {
      boxSizing: 'border-box'
    }
  }
})

const EffectSchemaForm = ({
  schemaProperties,
  model,
  virtId,
  handleEffectConfig,
  descriptions,
  selectedType
}: EffectSchemaFormProps) => {
  const blenderAutomagic = useStore((state) => state.uiPersist.blenderAutomagic)
  // STEP 233: apply custom ordering ONLY to our three Vehicle effects.
  const vehicleDemoField: Record<string, string> = {
    vehicle_rpm: 'demo_rpm',
    vehicle_speed: 'demo_speed_kmh',
    vehicle_tps: 'demo_throttle_percent'
  }
  const demoField = vehicleDemoField[selectedType || '']
  // STEP 235: Vehicle tuning lock. Stock LedFx effects are untouched.
  const vehicleLocked = Boolean(demoField && model?.settings_locked)
  // STEP 238: approved Vehicle tuning — lock exactly four sliders,
  // never other switches, colors, smoothing, or manual Demo slider.
  const tuningKeys: Record<string, string[]> = {
    vehicle_rpm: ['redline_rpm','strobe_rpm','idle_rpm','strobe_hz'],
    vehicle_speed: ['max_speed_kmh','strobe_speed_kmh','vehicle_fixed_min_speed','strobe_hz'],
    vehicle_tps: ['max_throttle_percent','strobe_throttle_percent','min_throttle_percent','strobe_hz']
  }
  const tuning = tuningKeys[selectedType || ''] || []
  // STEP 280: reserved processing controls remain visible but locked.
  const neutralVehicleKeys = [
    'blur', 'smoothing', 'mirror', 'flip', 'gradient_roll'
  ]
  const canEditVehicleField = (id: string) =>
    !neutralVehicleKeys.includes(id) &&
    !(vehicleLocked && tuning.includes(id))
  const triggers: Record<string,string> = {
    vehicle_rpm: 'strobe_rpm',
    vehicle_speed: 'strobe_speed_kmh',
    vehicle_tps: 'strobe_throttle_percent'
  }
  const maxKeys: Record<string,string> = {
    vehicle_rpm: 'redline_rpm',
    vehicle_speed: 'max_speed_kmh',
    vehicle_tps: 'max_throttle_percent'
  }
  const minKeys: Record<string,string> = {
    vehicle_rpm: 'idle_rpm',
    vehicle_tps: 'min_throttle_percent'
  }
  const boundsFor = (id: string): [number, number, number] => {
    const idle = Number(model?.idle_rpm ?? 750)
    const maxRpm = Number(model?.redline_rpm ?? 6500)
    const maxSpeed = Number(model?.max_speed_kmh ?? 160)
    const tpsMin = Number(model?.min_throttle_percent ?? 0)
    if (id === 'redline_rpm') return [Math.max(1500, idle + 100), 12000, 100]
    if (id === 'idle_rpm') return [0, Math.min(1500, maxRpm - 100), 50]
    if (id === 'strobe_rpm') return [idle + 100, maxRpm, 50]
    if (id === 'max_speed_kmh') return [10, 200, 1]
    if (id === 'strobe_speed_kmh') return [0, maxSpeed, 1]
    if (id === 'vehicle_fixed_min_speed') return [0, 0, 1]
    if (id === 'max_throttle_percent') return [100, 100, 1]
    if (id === 'min_throttle_percent') return [0, 20, 1]
    if (id === 'strobe_throttle_percent') return [tpsMin + 10, 100, 1]
    return [1, 20, 0.5]
  }
  const commitTuning = (id: string, value: number) => {
    if (vehicleLocked || !handleEffectConfig) return
    const patch: Record<string, unknown> = { [id]: value }
    const trigger = triggers[selectedType || '']
    if (trigger && (id === maxKeys[selectedType || ''] || id === minKeys[selectedType || ''])) {
      const newMin = id === 'idle_rpm' ? value : id === 'min_throttle_percent'
        ? value : selectedType === 'vehicle_rpm' ? Number(model?.idle_rpm ?? 750)
        : selectedType === 'vehicle_tps' ? Number(model?.min_throttle_percent ?? 0) : 0
      const newMax = id === 'redline_rpm' || id === 'max_speed_kmh' ? value
        : selectedType === 'vehicle_rpm' ? Number(model?.redline_rpm ?? 6500)
        : selectedType === 'vehicle_speed' ? Number(model?.max_speed_kmh ?? 160) : 100
      const triggerMin = selectedType === 'vehicle_rpm' ? newMin + 100
        : selectedType === 'vehicle_tps' ? newMin + 10 : 0
      const currentTrigger = Number(model?.[trigger] ?? triggerMin)
      const clamped = Math.max(triggerMin, Math.min(newMax, currentTrigger))
      if (currentTrigger !== clamped) patch[trigger] = clamped
    }
    return handleEffectConfig(patch)
  }
  const updateVehicleField = (id: string, value: unknown) => {
    if (!canEditVehicleField(id) || !handleEffectConfig) return
    return handleEffectConfig({ [id]: value })
  }
  const visibleProperties = schemaProperties && demoField
    ? [...schemaProperties, ...(selectedType === 'vehicle_speed' ? [{ id: 'vehicle_fixed_min_speed', type: 'number', title: 'Min SPEED' }] : [])]
        .filter((s: any) => s.id !== demoField || model?.demo_mode === true)
        .sort((a: any, b: any) => {
          const rank = (s: any) => {
            const vehicleOrder = selectedType === 'vehicle_rpm'
              ? ['redline_rpm','strobe_rpm','idle_rpm','strobe_hz']
              : selectedType === 'vehicle_speed'
                ? ['max_speed_kmh','strobe_speed_kmh','vehicle_fixed_min_speed','strobe_hz']
                : ['max_throttle_percent','strobe_throttle_percent','min_throttle_percent','strobe_hz']
            const order = ['settings_locked','demo_mode','strobe_enabled',demoField,
              'gradient','strobe_color','background_color',...vehicleOrder,
              'blur','smoothing','mirror','flip','gradient_roll']
            const index = order.indexOf(s.id)
            return index < 0 ? 100 : index
          }
          return rank(a) - rank(b)
        })
    : schemaProperties
  return (
    <Root className={classes.bladeSchemaForm} style={demoField ? {
      // STEP 242: Vehicle-only two-column settings layout.
      display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
      columnGap: '12px', rowGap: '12px', alignItems: 'start'
    } : undefined}>
      {schemaProperties &&
        model &&
        // STEP 280: Hide only Advanced in Vehicle settings.
        // Keep legacy backend config values compatible, but do not show these
        // irrelevant controls for RPM, SPEED or TPS. All stock effects unaffected.
        visibleProperties
          .filter((s: any) => !demoField || ![
            'advanced'
          ].includes(String(s.id).toLowerCase()))
          .map((s: any, i: number) => {
          // Wrap only locked Vehicle controls, so mouse/touch cannot change
          // sliders, switches, colors, or gradient. Demo controls still work.
          const renderField = () => {
          if (demoField && tuning.includes(s.id)) {
            const [minimum, maximum, step] = boundsFor(s.id)
            const isFixed = s.id === 'vehicle_fixed_min_speed' || s.id === 'max_throttle_percent'
            const inactiveTrigger = s.id === triggers[selectedType || ''] && !model?.strobe_enabled
            const labels: Record<string,string> = {
              redline_rpm:'Max RPM',strobe_rpm:'Redline',idle_rpm:'Idle RPM',
              max_speed_kmh:'Max SPEED',strobe_speed_kmh:'Speed Limit',vehicle_fixed_min_speed:'Min SPEED',
              max_throttle_percent:'Max TPS',strobe_throttle_percent:'Strobe Trigger',
              min_throttle_percent:'Min TPS',strobe_hz:'Strobe Hz'
            }
            const value = isFixed ? (s.id === 'max_throttle_percent' ? 100 : 0)
              : Number(model?.[s.id] ?? minimum)
            return <VehicleTuningSlider key={s.id} label={labels[s.id] || s.title || s.id}
              value={value} minimum={minimum} maximum={maximum} step={step}
              disabled={Boolean(vehicleLocked || isFixed || inactiveTrigger)}
              unit={selectedType === 'vehicle_rpm' && s.id !== 'strobe_hz' ? 'RPM'
                : selectedType === 'vehicle_speed' && s.id !== 'strobe_hz' ? 'km/h'
                : selectedType === 'vehicle_tps' && s.id !== 'strobe_hz' ? '%' : 'Hz'}
              onCommit={(value) => commitTuning(s.id, value)} />
          }
          switch (s.type) {
            case 'boolean':
              return (
                <BladeBoolean
                  key={i}
                  index={i}
                  model={model}
                  model_id={s.id}
                  schema={demoField && s.id === 'settings_locked'
                    ? { ...s, title: 'Vehicle Settings Locked' } : s}
                  hideDesc={descriptions !== 'Show'}
                  onClick={(model_id: string, value: any) => {
                    return updateVehicleField(model_id, value)
                  }}
                />
              )
            case 'string':
              {
                const complex = ['mask', 'foreground', 'background']
                if (
                  (selectedType === 'blender' && complex.includes(s.id)) ||
                  (selectedType === 'radial' && s.id === 'source_virtual')
                )
                  return (
                    <VirtualPickerSchemaForm
                      title={s.title}
                      id={s.id}
                      model={model}
                      hide={selectedType === 'blender' && blenderAutomagic}
                      handleEffectConfig={handleEffectConfig}
                    />
                  )
              }
              return (
                <BladeSelect
                  model={model}
                  schema={s}
                  wrapperStyle={{ width: '49%' }}
                  model_id={s.id}
                  key={i}
                  index={i}
                  hideDesc={descriptions === 'Hide'}
                  onChange={(model_id: string, value: any) => {
                    return updateVehicleField(model_id, value)
                  }}
                />
              )

            case 'number':
              return (
                <BladeSlider
                  commitOnBlur={Boolean(demoField)}
                  key={i}
                  index={i}
                  hideDesc={descriptions !== 'Show'}
                  model_id={s.id}
                  model={model}
                  schema={s}
                  onChange={(model_id: string, value: any) => {
                    return updateVehicleField(model_id, value)
                  }}
                />
              )

            case 'integer':
              return (
                <BladeSlider
                  commitOnBlur={Boolean(demoField)}
                  step={1}
                  key={i}
                  index={i}
                  hideDesc={descriptions !== 'Show'}
                  model_id={s.id}
                  model={model}
                  schema={s}
                  style={{ margin: '0.5rem 0' }}
                  onChange={(model_id: string, value: any) => {
                    return updateVehicleField(model_id, value)
                  }}
                />
              )
            case 'color':
              return (
                <GradientPickerWrapper
                  pickerBgColor={model[s.id]}
                  key={i}
                  index={i}
                  title={s.id}
                  hideDesc={descriptions === 'Hide'}
                  virtId={virtId}
                  wrapperStyle={{ width: demoField ? '100%' : '49%' }}
                  isGradient={s.gradient}
                />
              )
            case 'virtual':
              return (
                <VirtualPickerSchemaForm
                  title={s.title}
                  id={s.id}
                  model={model}
                  hide={blenderAutomagic}
                  handleEffectConfig={handleEffectConfig}
                />
              )
            default:
              return (
                <>
                  Unsupported type:--
                  {s.type}
                </>
              )
          }
          }
          // Only Vehicle effects use grouped grid rows. All four tuning sliders
          // retain their own disabled logic; other controls stay fully usable.
          if (!demoField) return renderField()
          const halfWidth = ['demo_mode', 'strobe_enabled', 'strobe_color', 'background_color'].includes(s.id)
          const content = renderField()
          return (
            <div key={s.id} style={{ gridColumn: halfWidth ? 'span 1' : '1 / -1', minWidth: 0, width: '100%' }}>
              {canEditVehicleField(s.id) ? content : (
                <div style={{ pointerEvents: 'none', opacity: 0.45 }} aria-disabled="true"
                     title="Unlock settings to adjust this control">{content}</div>
              )}
            </div>
          )
        })}
    </Root>
  )
}

export default EffectSchemaForm
