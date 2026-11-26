import { useState, useEffect } from 'react'
import { Slider, Input, TextField, Typography, useTheme, Box } from '@mui/material'
import useStyles from './BladeSlider.styles'
import { BladeSliderInnerProps, BladeSliderProps } from './BladeSlider.props'

const BladeSliderInner = ({
  schema = undefined,
  model = undefined,
  model_id = '',
  step = undefined,
  onChange = undefined,
  textfield = undefined,
  style = undefined,
  disabled = undefined,
  marks = undefined,
  hideDesc = undefined,
  full = undefined,
  // Vehicle-only: type full numbers before saving them.
  commitOnBlur = false
}: BladeSliderInnerProps & { commitOnBlur?: boolean }) => {
  const classes = useStyles()
  const theme = useTheme()

  const computedValue =
    model_id && typeof model[model_id] === 'number'
      ? model[model_id]
      : typeof schema.default === 'number'
        ? schema.default
        : 1

  const [value, setValue] = useState(computedValue)

  const handleSliderChange = (_event: any, newValue: any) => {
    if (newValue !== value) {
      setValue(newValue)
    }
  }

  const handleInputChange = (event: any) => {
    if (commitOnBlur) {
      // Keep the user's draft local while typing 750 (not 7, 75, 750 updates).
      // The original stock slider still commits immediately unless opted in.
      const draft = event.target.value
      setValue(draft === '' ? '' : Number(draft))
      return
    }
    if (value !== event.target.value) {
      setValue(event.target.value === '' ? '' : Number(event.target.value))
      if (event.target.value < schema.minimum) {
        setValue(schema.minimum)
      } else if (event.target.value > schema.maximum) {
        setValue(schema.maximum)
      }
      onChange(model_id, Number(event.target.value))
    }
  }
  const handleBlur = () => {
    if (commitOnBlur) {
      // Clearing the whole field is an intermediate edit, not a request for 0.
      // Blank/invalid entries revert; only the final validated value is saved.
      const numeric = value === '' ? computedValue : Number(value)
      const next = Number.isFinite(numeric)
        ? Math.max(schema.minimum ?? 0, Math.min(schema.maximum, numeric))
        : computedValue
      setValue(next)
      if (next !== computedValue) onChange(model_id, next)
      return
    }
    if (value < schema.minimum) {
      setValue(schema.minimum)
    } else if (value > schema.maximum) {
      setValue(schema.maximum)
    }
  }
  const handleTextChange = (event: any) => {
    if (value < schema.minimum) {
      setValue(schema.minimum)
    } else if (value > schema.maximum) {
      setValue(schema.maximum)
    }
    onChange(model_id, Number(event.target.value))
  }

  useEffect(() => {
    setValue(computedValue)
  }, [computedValue])

  return typeof schema.maximum === 'number' && !textfield ? (
    <>
      <div style={{ width: '100%' }}>
        <Slider
          aria-labelledby="input-slider"
          valueLabelDisplay="auto"
          disabled={disabled}
          step={step || (schema.maximum > 1 ? 0.1 : 0.01)}
          valueLabelFormat={
            model_id === 'delay_ms'
              ? `${typeof value === 'number' ? value : 0}\xa0ms`
              : `${typeof value === 'number' ? value : 0}`
          }
          min={schema.minimum || 0}
          max={schema.maximum}
          value={typeof value === 'number' ? value : 0}
          onChange={handleSliderChange}
          className={`slider-${full ? 'full' : 'half'}`}
          onChangeCommitted={(e, b) => onChange(model_id, b)}
          style={{
            color: '#aaa',
            ...style,
            width: '100%',
            marginBottom: 0.5,
            marginTop: 0.5
          }}
        />
        {!hideDesc && schema.description ? (
          <Typography variant="body2" className="MuiFormHelperText-root">
            {schema.description}{' '}
          </Typography>
        ) : null}
      </div>
      <Input
        disableUnderline
        disabled={disabled}
        className={classes.input}
        style={{
          minWidth: model_id === 'delay_ms' ? 90 : 75,
          textAlign: 'right',
          paddingTop: 0,
          backgroundColor: theme.palette.divider,
          height: 32
        }}
        value={value}
        margin="dense"
        onChange={handleInputChange}
        onBlur={handleBlur}
        onKeyDown={commitOnBlur ? (event) => {
          if (event.key === 'Enter') event.currentTarget.blur()
        } : undefined}
        endAdornment={model_id === 'delay_ms' ? 'ms\xa0' : null}
        inputProps={{
          step: step || (schema.maximum > 1 ? 0.1 : 0.01),
          min: schema.minimum || 0,
          max: schema.maximum,
          type: 'number',
          'aria-labelledby': 'input-slider'
        }}
      />
    </>
  ) : schema.enum && !textfield ? (
    <Slider
      aria-labelledby="input-slider"
      valueLabelDisplay="auto"
      disabled={disabled}
      marks={marks.map((m: any, i: number) => ({
        value: m,
        label: i === 0 || i === marks.length - 1 ? m : ''
      }))}
      step={null}
      min={marks[0]}
      max={marks[marks.length - 1]}
      value={typeof value === 'number' ? value : 0}
      onChange={handleSliderChange}
      onChangeCommitted={(e, b) => onChange(model_id, b)}
      style={{ ...style, width: '100%' }}
    />
  ) : (
    <TextField
      disabled={disabled}
      variant="standard"
      slotProps={{
        input: {
          disableUnderline: true,
          endAdornment: model_id === 'delay_ms' ? 'ms' : null
        }
      }}
      type="number"
      value={value}
      onChange={handleTextChange}
      helperText={!hideDesc && schema.description}
      style={{
        ...style,
        width: '100%',
        backgroundColor: theme.palette.background.paper,
        margin: 0
      }}
    />
  )
}

/**
 * ## Number
 * ### render as `input fields` or `sliders`
 * Renders slider if:
 *
 *  - schema.maximum && !textfield
 *  - schema.enum && !textfield
 */
const BladeSlider = ({
  variant = 'outlined',
  schema = {
    title: 'Slide me'
  },
  model = undefined,
  model_id = '',
  step = undefined,
  onChange = undefined,
  marks = undefined,
  index = undefined,
  required = false,
  textfield = false,
  disabled = false,
  hideDesc = false,
  style = {},
  full = false,
  commitOnBlur = false
}: BladeSliderProps & { commitOnBlur?: boolean }) => {
  const classes = useStyles()
  const theme = useTheme()
  return variant === 'outlined' ? (
    <Box
      className={`${classes.wrapper} step-effect-${index}`}
      sx={[
        {
          ...style,
          border: '1px solid',
          borderColor: theme.palette.divider,

          '& > label': {
            backgroundColor: theme.palette.background.paper
          },

          '& .MuiSliderValueLabel > span': {
            backgroundColor: theme.palette.background.paper
          }
        },
        full
          ? {
              width: '100%'
            }
          : {
              width: style.width
            }
      ]}
    >
      <label
        style={{
          color: disabled ? theme.palette.text.disabled : theme.palette.text.primary
        }}
        className="MuiFormLabel-root"
      >
        {schema.title}
        {required ? '*' : ''}
      </label>
      <BladeSliderInner
        style={style}
        schema={schema}
        model={model}
        model_id={model_id}
        disabled={disabled}
        step={step}
        onChange={onChange}
        textfield={textfield}
        marks={marks}
        hideDesc={hideDesc}
        commitOnBlur={commitOnBlur}
      />
    </Box>
  ) : (
    <BladeSliderInner
      style={style}
      step={step}
      schema={schema}
      model={model}
      model_id={model_id}
      onChange={onChange}
      disabled={disabled}
      textfield={textfield}
      marks={marks}
      hideDesc={hideDesc}
      commitOnBlur={commitOnBlur}
    />
  )
}

export default BladeSlider
