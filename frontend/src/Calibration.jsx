import { useMemo, useState } from 'react'
import { ScanLine, LoaderCircle } from 'lucide-react'
import { Modal } from './common'
import { Geometry } from './ScanOptions'

const thresholds = [
  ['ttc_s', 'TTC limit (s)', 1.5, 0.2, 5],
  ['clearance_m', 'Contact distance (m)', 2, 0.5, 5],
  ['pet_s', 'PET limit (s)', 1.5, 0.1, 5],
  ['zone_m', 'Zone radius (m)', 1, 0.25, 4],
  ['delay_s', 'Minimum delay (s)', 3, 1, 60],
]
export default function Calibration({ clip, index, report, submit, close }) {
  const initial = report?.settings || clip.practiceCalibration
  const [points, setPoints] = useState(initial ? [...initial.corners, initial.centre] : [])
  const [method, setMethod] = useState(initial?.ambulance || 'off')
  const [checked, setChecked] = useState(!!clip.practiceCalibration)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const ids = useMemo(
    () =>
      Array.from(
        new Set(
          clip.frames.flatMap((f) => f.tracks.filter((t) => t.label !== 'motorcycle').map((t) => t.id)),
        ),
      ).sort((a, b) => a - b),
    [clip],
  )
  async function start(e) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const body = {
      location: form.get('location').trim(),
      width_m: Number(form.get('width_m')),
      depth_m: Number(form.get('depth_m')),
      corners: points.slice(0, 4),
      centre: points[4],
      verified: checked,
      ambulance: method,
      direction: form.get('direction') || 'down',
      track_id: method === 'manual' ? Number(form.get('track_id')) : null,
    }
    thresholds.forEach(([name]) => (body[name] = Number(form.get(name))))
    setBusy(true)
    try {
      await submit(body)
    } catch (err) {
      setBusy(false)
      setError(err.message)
    }
  }
  return (
    <Modal title="Calibrate and scan" close={close} locked={busy}>
      {busy && (
        <div className="empty" role="status">
          <LoaderCircle className="animate-spin" />
          Checking timing and paths locally…
        </div>
      )}
      <form className={busy ? 'hidden' : 'grid gap-4'} onSubmit={start}>
        <p>
          {clip.practiceCalibration
            ? 'The practice scene includes a measured rectangle and scripted ambulance #7.'
            : 'Mark a measured rectangle on flat road and its independently surveyed centre. Use a fixed camera. Leave this step until you have measurements.'}
        </p>
        <Geometry
          clip={clip}
          index={index}
          points={points}
          setPoints={(pts) => {
            setPoints(pts)
            setChecked(false)
          }}
          survey
        />
        <label className="field">
          Location or camera ID
          <input
            required
            name="location"
            maxLength={48}
            placeholder="e.g. Campus gate"
            defaultValue={initial?.location || clip.camera?.camera}
          />
        </label>
        <div className="survey-grid">
          <label className="field">
            Width (m)
            <input
              required
              type="number"
              name="width_m"
              min={3}
              max={150}
              step="any"
              defaultValue={initial?.width_m}
            />
          </label>
          <label className="field">
            Depth (m)
            <input
              required
              type="number"
              name="depth_m"
              min={3}
              max={150}
              step="any"
              defaultValue={initial?.depth_m}
            />
          </label>
        </div>
        <label className="field">
          Ambulance awareness
          <select value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="off">Off</option>
            <option value="manual">Use a known track</option>
            {!clip.synthetic && <option value="model">Detect paramedic vehicles locally</option>}
          </select>
        </label>
        {method !== 'off' && (
          <div className="survey-grid">
            {method === 'manual' && (
              <label className="field">
                Ambulance track
                <select name="track_id" required defaultValue={initial?.track_id || ''}>
                  <option value="">Select ID</option>
                  {ids.map((id) => (
                    <option key={id} value={id}>
                      #{id}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="field">
              Road direction
              <select name="direction" defaultValue={initial?.direction || 'down'}>
                {['down', 'up', 'left', 'right'].map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
          </div>
        )}
        <details>
          <summary>Experimental thresholds</summary>
          <div className="survey-grid mt-3">
            {thresholds.map(([name, label, value, min, max]) => (
              <label key={name} className="field">
                {label}
                <input
                  name={name}
                  required
                  type="number"
                  min={min}
                  max={max}
                  step="any"
                  defaultValue={initial?.[name] ?? value}
                />
              </label>
            ))}
          </div>
          <p className="mt-3">
            The PET zone is a circle around the measured centre. All limits are exploratory.
          </p>
        </details>
        <label className="check-line">
          <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
          {clip.practiceCalibration
            ? 'Use the scripted survey and clock for this exercise.'
            : 'I checked the road measurements, fixed camera and original playback timing.'}
        </label>
        {error && (
          <div role="alert" className="error">
            {error}
          </div>
        )}
        <button className="button primary" disabled={points.length !== 5 || !checked}>
          <ScanLine />
          Run safety scan
        </button>
        <p>Rescanning replaces this recording’s safety report. Violation reviews remain separate.</p>
      </form>
    </Modal>
  )
}
