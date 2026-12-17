import { useState } from 'react'
import { Flag, ScanLine, Undo2 } from 'lucide-react'

const prompts = [
  'Choose one corner of the traffic light.',
  'Choose the opposite corner.',
  'Mark one end of the stop line.',
  'Mark the other end of the line.',
  'Check the light, line and travel direction.',
]
const clamp = (v) => Math.min(1, Math.max(0, v))

export function Geometry({ clip, index, points, setPoints, survey = false }) {
  const steps = survey
    ? [
        'Mark the top left corner.',
        'Mark the top right corner.',
        'Mark the bottom right corner.',
        'Mark the bottom left corner.',
        'Mark the surveyed centre of the rectangle.',
        'Check all five survey points.',
      ]
    : prompts
  const [cursor, setCursor] = useState([0.5, 0.5])
  const [failed, setFailed] = useState(false)
  function place(point) {
    if (points.length < steps.length - 1) setPoints([...points, point])
  }
  const [a, b, c, d] = points
  return (
    <>
      <div className="flex items-center justify-between gap-2">
        <strong aria-live="polite">{steps[points.length]}</strong>
        <button
          type="button"
          className="link"
          disabled={!points.length}
          onClick={() => setPoints(points.slice(0, -1))}
        >
          <Undo2 size={15} />
          Undo
        </button>
      </div>
      <button
        className="geometry"
        aria-label="Mark camera points with arrow keys and Enter"
        type="button"
        style={{ aspectRatio: clip.width + '/' + clip.height }}
        onClick={(e) => {
          if (!e.detail) return place(cursor)
          const rect = e.currentTarget.getBoundingClientRect()
          place([clamp((e.clientX - rect.left) / rect.width), clamp((e.clientY - rect.top) / rect.height)])
        }}
        onKeyDown={(e) => {
          const change = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[
            e.key
          ]
          if (!change) return
          e.preventDefault()
          setCursor(cursor.map((v, i) => clamp(v + change[i] * (e.shiftKey ? 0.05 : 0.005))))
        }}
      >
        <video
          src={'/api/clips/' + clip.name + '/video'}
          muted
          playsInline
          preload="auto"
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = clip.frames[index].time
          }}
          onError={() => setFailed(true)}
        />
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          {survey && (
            <polygon
              points={points
                .slice(0, 4)
                .map(([x, y]) => [x * 100, y * 100].join(','))
                .join(' ')}
              fill="#18dabf24"
              stroke="#15e1c3"
              vectorEffect="non-scaling-stroke"
            />
          )}
          {!survey && b && (
            <rect
              x={100 * Math.min(a[0], b[0])}
              y={100 * Math.min(a[1], b[1])}
              width={100 * Math.abs(b[0] - a[0])}
              height={100 * Math.abs(b[1] - a[1])}
              stroke="#2cf5cc"
              fill="#2cf5cc22"
              vectorEffect="non-scaling-stroke"
            />
          )}
          {!survey && d && (
            <line
              x1={100 * c[0]}
              y1={100 * c[1]}
              x2={100 * d[0]}
              y2={100 * d[1]}
              stroke="#ff6268"
              vectorEffect="non-scaling-stroke"
            />
          )}
        </svg>
        {points.map(([x, y], i) => (
          <span
            key={i}
            style={{
              left: x * 100 + '%',
              top: y * 100 + '%',
              background: i < (survey ? 4 : 2) ? '#13c1a6' : '#e3434c',
            }}
          />
        ))}
        <span className="pointer" style={{ left: cursor[0] * 100 + '%', top: cursor[1] * 100 + '%' }} />
      </button>
      {failed && <p role="alert">Video unavailable. Switch to a browser-compatible clip.</p>}
    </>
  )
}

export function ScanOptions({ clip, index, send }) {
  const [helmet, setHelmet] = useState(!clip.synthetic)
  const [red, setRed] = useState(!!clip.synthetic)
  const [points, setPoints] = useState([])
  const [direction, setDirection] = useState('down')
  return (
    <>
      <p>
        Check the entire recording using its saved tracks. Choose a fixed camera with a clear traffic light
        and stop line for red-light checks.
      </p>
      {!clip.synthetic && (
        <label className="check-line">
          <input type="checkbox" checked={helmet} onChange={() => setHelmet(!helmet)} />
          Check motorcycle helmets
        </label>
      )}
      <label className="check-line">
        <input type="checkbox" checked={red} onChange={() => setRed(!red)} />
        Check red-light crossings
      </label>
      {red && (
        <>
          <Geometry clip={clip} index={index} points={points} setPoints={setPoints} />
          <label className="field">
            Direction of travel on screen
            <select value={direction} onChange={(e) => setDirection(e.target.value)}>
              {['down', 'up', 'left', 'right'].map((v) => (
                <option key={v} value={v}>
                  {v[0].toUpperCase() + v.slice(1)}
                </option>
              ))}
            </select>
          </label>
        </>
      )}
      <button
        className="button primary"
        disabled={(!helmet && !red) || (red && points.length !== 4)}
        onClick={() =>
          send('scan', {
            helmet,
            signal: red ? { signal: points.slice(0, 2), line: points.slice(2), direction } : null,
          })
        }
      >
        <ScanLine />
        Start scan
      </button>
    </>
  )
}

export function ManualFlag({ clip, index, send }) {
  const tracks = clip.frames[index].tracks
  const [id, setId] = useState(tracks[0].id)
  const bike = tracks.find((t) => t.id === id).label === 'motorcycle'
  const [kind, setKind] = useState(bike ? 'helmet' : 'red_light')
  return (
    <>
      <p>Only flag a potential issue you observed. The queue records this as a manual report.</p>
      <label className="field">
        Vehicle on frame {index}
        <select
          value={id}
          onChange={(e) => {
            const tid = Number(e.target.value)
            setId(tid)
            setKind(tracks.find((t) => t.id === tid).label === 'motorcycle' ? 'helmet' : 'red_light')
          }}
        >
          {tracks.map((t) => (
            <option key={t.id} value={t.id}>
              #{t.id} · {t.label}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        Reason
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {bike && <option value="helmet">Possible missing helmet</option>}
          <option value="red_light">Possible red-light crossing</option>
        </select>
      </label>
      <button className="button primary" onClick={() => send('flag', { frame: index, track_id: id, kind })}>
        <Flag />
        Add to review queue
      </button>
    </>
  )
}
