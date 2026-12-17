import { useEffect, useMemo, useState } from 'react'
import axios from 'axios'
import {
  Ambulance,
  ChevronRight,
  Clock3,
  CloudRain,
  Film,
  Focus,
  LoaderCircle,
  MapPin,
  Route,
  ScanLine,
  ShieldCheck,
  Timer,
  TriangleAlert,
} from 'lucide-react'
import { classes, clock } from './common'
import Calibration from './Calibration'
import './safety.css'

const types = {
  ttc: ['Projected contact', 'TTC', '#dc403c', TriangleAlert],
  pet: ['Short crossing gap', 'PET', '#ba6806', Timer],
  delay: ['Possible ambulance delay', 'Delay', '#2672cc', Ambulance],
}
const endpoint = '/api/safety/'
function message(e) {
  const detail = e.response?.data?.detail
  return Array.isArray(detail) ? detail.map((d) => d.msg).join(' ') : detail || e.message
}

function pathsFor(clip) {
  const tracks = new Map()
  const paths = []
  clip.frames.forEach((f, i) =>
    f.tracks.forEach((t) => {
      let path = tracks.get(t.id)
      if (!path || path.last !== i - 1) {
        path = { id: t.id, label: t.label, points: [] }
        tracks.set(t.id, path)
        paths.push(path)
      }
      path.last = i
      const [x, , right, y] = t.box
      path.points.push([(x + right) / 2, y])
    }),
  )
  return paths.filter((p) => p.points.length >= 2)
}

function MapPanel({ clip, index, report, library, focus, setFocus }) {
  const [paths, setPaths] = useState(true)
  const [failed, setFailed] = useState(false)
  const lines = useMemo(() => pathsFor(clip), [clip])
  const w = clip.width,
    h = clip.height
  const points = (pts) => pts.map(([x, y]) => [x * w, y * h].join(',')).join(' ')
  const frame = focus?.frame ?? index
  const clusters = new Map()
  report?.events.forEach((e, i) => {
    const [x, y] = e.point
    const key = Math.floor(x * 12) + '/' + Math.floor(y * 8)
    if (!clusters.has(key)) clusters.set(key, [])
    clusters.get(key).push({ ...e, i })
  })
  return (
    <section className="panel path-panel">
      <div className="panel-head">
        <button className="filename min-w-0" onClick={library}>
          <Film size={18} />
          <strong className="truncate">{clip.name}</strong>
          <ChevronRight size={15} />
        </button>
        <button className="path-toggle" aria-pressed={paths} onClick={() => setPaths(!paths)}>
          <Route size={15} />
          Paths
        </button>
      </div>
      <div className="risk-map" style={{ aspectRatio: w + '/' + h }}>
        <video
          muted
          playsInline
          preload="auto"
          key={frame}
          src={'/api/clips/' + clip.name + '/video'}
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = clip.frames[frame].time + 0.1 / clip.fps
          }}
          onError={() => setFailed(true)}
        />
        {failed && <div className="absolute left-3 top-3 text-white">Video unavailable</div>}
        <svg viewBox={'0 0 ' + w + ' ' + h} aria-label="Vehicle paths and candidate locations">
          {report && (
            <>
              <polygon
                points={points(report.settings.corners)}
                stroke="#c4fcf5"
                fill="#008a8322"
                strokeDasharray="6 5"
                vectorEffect="non-scaling-stroke"
              />
              <polygon
                points={points(report.zone)}
                stroke="#fff"
                fill="#ffc04055"
                vectorEffect="non-scaling-stroke"
              />
            </>
          )}
          {paths &&
            lines.map((p, i) => (
              <polyline
                key={i}
                points={p.points.map((point) => point.join(',')).join(' ')}
                stroke={classes[p.label].line}
                fill="none"
                opacity={!focus || focus.tracks.includes(p.id) ? 0.95 : 0.1}
                strokeWidth={focus?.tracks.includes(p.id) ? 4 : 2}
                vectorEffect="non-scaling-stroke"
              />
            ))}
          {focus &&
            clip.frames[frame].tracks
              .filter((t) => focus.tracks.includes(t.id))
              .map((t) => (
                <rect
                  key={t.id}
                  x={t.box[0]}
                  y={t.box[1]}
                  width={t.box[2] - t.box[0]}
                  height={t.box[3] - t.box[1]}
                  stroke="#fff"
                  strokeWidth={2}
                  fill="#ffffff17"
                  vectorEffect="non-scaling-stroke"
                />
              ))}
        </svg>
        {Array.from(clusters.values()).map((items, i) => {
          const selected = items.findIndex(
            (e) => e.frame === focus?.frame && e.kind === focus?.kind && e.tracks === focus?.tracks,
          )
          const current = items[Math.max(0, selected)]
          const [x, y] = current.point
          return (
            <button
              key={i}
              className="hotspot"
              aria-label={'Area ' + (i + 1) + ', ' + items.length + ' alerts'}
              aria-pressed={selected >= 0}
              style={{ left: x * 100 + '%', top: y * 100 + '%', background: types[current.kind][2] }}
              onClick={() => setFocus(report.events[items[(selected + 1) % items.length].i])}
            >
              {items.length}
            </button>
          )
        })}
        <span className="map-time">
          {clock(clip.frames[frame].time)} · Frame {frame}
        </span>
      </div>
      <div className="path-legend">
        {Object.values(classes).map((c) => (
          <span key={c.title}>
            <i style={{ background: c.color }} />
            {c.title}
          </span>
        ))}
      </div>
    </section>
  )
}

function Timeline({ clip, events, focus, choose }) {
  const bins = Array.from({ length: Math.min(24, clip.frames.length) }, () => [])
  const start = clip.frames[0].time
  const duration = clip.frames.at(-1).time - start + 1 / clip.fps
  const step = duration / bins.length
  for (const event of events)
    bins[Math.min(bins.length - 1, Math.floor((event.time - start) / step))].push(event)
  const peak = Math.max(1, ...bins.map((b) => b.length))
  return (
    <div className="alert-time">
      <div>
        <span>Alerts over video time</span>
        <span>Select a bar to inspect</span>
      </div>
      <div className="alert-bins">
        {bins.map((list, i) => {
          const label =
            clock(start + step * i) +
            ' to ' +
            clock(start + step * (i + 1)) +
            ' · ' +
            list.length +
            ' alerts'
          const current = list.indexOf(focus)
          return (
            <button
              key={i}
              disabled={!list.length}
              title={label}
              aria-label={label}
              aria-pressed={current >= 0}
              onClick={() => choose(list[(current + 1) % list.length])}
            >
              {Object.entries(types).map(([name, info]) => (
                <i
                  key={name}
                  style={{
                    height: (list.filter((e) => e.kind === name).length * 100) / peak + '%',
                    background: info[2],
                  }}
                />
              ))}
            </button>
          )
        })}
      </div>
      <div>
        <span>{clock(start)}</span>
        <span>{clock(start + duration)}</span>
      </div>
    </div>
  )
}

function History() {
  const [rows, setRows] = useState(null)
  const [location, setLocation] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    axios
      .get(endpoint + 'history')
      .then((r) => setRows(r.data))
      .catch((e) => setError(message(e)))
  }, [])
  if (error)
    return (
      <p role="alert" className="error">
        {error}
      </p>
    )
  if (!rows)
    return (
      <div className="empty">
        <LoaderCircle className="animate-spin" />
      </div>
    )
  if (!rows.length)
    return (
      <div className="empty">
        <MapPin />
        <h2>No saved safety scans</h2>
        <p>Run a calibrated scan to start a local history.</p>
      </div>
    )
  const filtered = rows.filter((r) => !location || r.settings.location === location)
  const peak = Math.max(1, ...filtered.map((r) => r.events.length))
  return (
    <div className="lab-body">
      <div className="flex justify-between gap-3 flex-wrap items-center">
        <h2>Alerts by recording</h2>
        <select
          aria-label="Filter by location"
          value={location}
          onChange={(e) => setLocation(e.target.value)}
        >
          <option value="">All locations</option>
          {Array.from(new Set(rows.map((r) => r.settings.location))).map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
      </div>
      <p>
        {filtered.length} recordings · {filtered.reduce((n, r) => n + r.events.length, 0)} alerts. Latest
        scan per recording, ordered by scan date. Counts depend on clip length and settings.
      </p>
      {filtered.map((r, i) => (
        <details className="history-line" key={r.saved + r.name + i}>
          <summary>
            <b>{r.settings.location}</b> · {r.name} · {new Date(r.saved).toLocaleString()} ·{' '}
            {r.events.length} alerts
            <span className="trend-bar">
              {Object.entries(types).map(([kind, info]) => (
                <i
                  key={kind}
                  style={{
                    background: info[2],
                    width: (100 * r.events.filter((e) => e.kind === kind).length) / peak + '%',
                  }}
                />
              ))}
            </span>
          </summary>
          <p>
            {r.synthetic ? 'Synthetic · ' : ''}
            {r.settings.width_m} × {r.settings.depth_m} m · TTC ≤ {r.settings.ttc_s} s · PET ≤{' '}
            {r.settings.pet_s} s · Delay ≥ {r.settings.delay_s} s
          </p>
          {r.events.map((e, j) => (
            <p key={j}>
              {clock(e.time)} · {types[e.kind][0]} · #{e.tracks.join(' and #')} · {e.seconds} s
            </p>
          ))}
        </details>
      ))}
    </div>
  )
}

function Conditions({ clip }) {
  const [condition, setCondition] = useState(clip.camera?.conditions === 'low_light' ? 'low_light' : 'rain')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function compare() {
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult((await axios.post(endpoint + 'compare/' + clip.name, null, { params: { condition } })).data)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="lab-body">
      <h2>Compare visibility settings</h2>
      <p>
        Run the same vehicle detector on paired source frames before and after enhancement. Saved tracks
        stay unchanged.
      </p>
      <div className="flex gap-3 flex-wrap">
        <select
          aria-label="Enhancement"
          disabled={busy}
          value={condition}
          onChange={(e) => {
            setCondition(e.target.value)
            setResult(null)
          }}
        >
          <option value="rain">Rain · denoise and contrast</option>
          <option value="low_light">Low light · brighten shadows</option>
        </select>
        <button className="button primary" disabled={busy} onClick={compare}>
          {busy ? <LoaderCircle className="animate-spin" /> : <CloudRain />}
          {busy ? 'Comparing…' : 'Compare frames'}
        </button>
      </div>
      {error && (
        <div role="alert" className="error">
          {error}
        </div>
      )}
      {result && (
        <>
          <p role="status">
            Detection boxes across {result.samples} paired frames. A higher count can include false
            positives. Accuracy requires labelled data.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Class</th>
                  <th>Original</th>
                  <th>Enhanced</th>
                  <th>Change</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(classes).map(([key, v]) => (
                  <tr key={key}>
                    <td>{v.title}</td>
                    <td>{result.baseline[key]}</td>
                    <td>{result.adapted[key]}</td>
                    <td>{result.adapted[key] - result.baseline[key]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

export default function Safety({ clip, index, library, jump }) {
  const [report, setReport] = useState(null)
  const [settings, setSettings] = useState(false)
  const [error, setError] = useState('')
  const [ready, setReady] = useState(false)
  const [tab, setTab] = useState('Alerts')
  const [focus, setFocus] = useState(null)
  const [kind, setKind] = useState('')
  useEffect(() => {
    axios
      .get(endpoint + 'saved/' + clip.name)
      .then((r) => setReport(r.data))
      .catch((e) => setError(message(e)))
      .finally(() => setReady(true))
  }, [clip.name])
  async function submit(body) {
    try {
      const { data } = await axios.post(endpoint + 'scan/' + clip.name, body)
      setReport(data)
      setSettings(false)
      setFocus(null)
      setTab('Alerts')
      setKind('')
      setError('')
    } catch (e) {
      throw new Error(message(e))
    }
  }
  function select(event) {
    setFocus(event)
    setTab('Alerts')
    setKind('')
  }
  const rows = report?.events.filter((e) => !kind || kind === e.kind) || []
  const tabs = clip.synthetic ? ['Alerts', 'Scan history'] : ['Alerts', 'Road conditions', 'Scan history']
  return (
    <div className="safety review">
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <div className="safety-grid">
        <MapPanel
          clip={clip}
          index={index}
          report={report}
          library={library}
          focus={focus}
          setFocus={select}
        />
        <section className="panel risk-stats">
          <div className="panel-head">
            <h2>Safety checks</h2>
            <ShieldCheck size={20} color="#008c80" />
          </div>
          <div className="risk-info">
            <div className={'survey-state ' + (report ? 'active' : '')}>
              <Focus size={18} />
              <strong>
                {!ready
                  ? 'Checking history…'
                  : report
                    ? report.settings.location
                    : clip.practiceCalibration
                      ? 'Practice survey ready'
                      : 'Calibration required'}
              </strong>
            </div>
            <p>
              {report
                ? report.qualified +
                  ' tracks with continuous movement data · ' +
                  report.visits +
                  ' complete zone visits.'
                : clip.practiceCalibration
                  ? 'Use the supplied road measurements to explore the simulated crossings.'
                  : 'You can inspect vehicle paths now. Timing estimates require measured road geometry and verified timestamps.'}
            </p>
            <div>
              {Object.entries(types).map(([k, [title, , color, Icon]]) => (
                <div key={k} className="risk-count">
                  <Icon size={18} color={color} />
                  {title}
                  <strong>
                    {!report
                      ? '—'
                      : k === 'delay' && report.settings.ambulance === 'off'
                        ? 'Off'
                        : report.events.filter((e) => e.kind === k).length}
                  </strong>
                </div>
              ))}
            </div>
            {report && report.settings.ambulance !== 'off' && (
              <p>
                Ambulance {report.settings.ambulance === 'manual' ? 'track' : 'candidates'} ·{' '}
                {report.ambulances.length ? '#' + report.ambulances.join(', #') : 'No repeated match'}
              </p>
            )}
            <button className="button primary" disabled={!ready} onClick={() => setSettings(true)}>
              <ScanLine />
              {report ? 'Review settings' : 'Calibrate and scan'}
            </button>
          </div>
        </section>
      </div>
      <section className="panel tracks">
        <div className="safety-tabs">
          {tabs.map((label) => (
            <button key={label} aria-pressed={tab === label} onClick={() => setTab(label)}>
              {label}
            </button>
          ))}
        </div>
        {tab === 'Scan history' ? (
          <History />
        ) : tab === 'Road conditions' ? (
          <Conditions clip={clip} />
        ) : !report ? (
          <div className="empty">
            <Clock3 size={26} />
            <h2>Awaiting a calibrated scan</h2>
            <p>
              {clip.synthetic
                ? 'Select Calibrate and scan to start the exercise.'
                : 'Try Road conditions to compare enhancement settings without calibration.'}
            </p>
          </div>
        ) : (
          <>
            <div className="panel-head flex-wrap py-3">
              <h2>
                Potential conflicts <span className="count">{rows.length}</span>
              </h2>
              <select
                aria-label="Filter safety alerts"
                value={kind}
                onChange={(e) => {
                  setKind(e.target.value)
                  setFocus(null)
                }}
              >
                <option value="">All checks</option>
                {Object.entries(types).map(([k, info]) => (
                  <option key={k} value={k}>
                    {info[0]}
                  </option>
                ))}
              </select>
            </div>
            {!!rows.length && <Timeline clip={clip} events={rows} focus={focus} choose={setFocus} />}
            {focus && (
              <div className="focused-alert">
                <strong>
                  {types[focus.kind][0]} · #{focus.tracks.join(' and #')}
                </strong>
                <button className="link" onClick={() => jump(focus.frame)}>
                  Inspect frame {focus.frame}
                  <ChevronRight size={15} />
                </button>
                <button className="link" onClick={() => setFocus(null)}>
                  Clear selection
                </button>
                <span className="w-full">
                  {focus.kind === 'ttc'
                    ? 'The vehicle reference points would reach the contact distance if their velocities stayed constant.'
                    : focus.kind === 'pet'
                      ? 'This is the observed time between the first track leaving the centre zone and the second entering it.'
                      : 'Both vehicles were moving slowly. Check for a traffic light, a queue or a parked vehicle before interpreting the delay.'}
                </span>
              </div>
            )}
            {rows.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Tracks</th>
                      <th>Video time</th>
                      <th>Estimate</th>
                      <th>Frame</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((e, i) => (
                      <tr
                        key={i}
                        className={e === focus ? 'highlight' : ''}
                        onClick={() => {
                          setFocus(e)
                          window.scrollTo(0, 0)
                        }}
                      >
                        <td>
                          <button className="id-link" style={{ color: types[e.kind][2] }}>
                            {types[e.kind][0]}
                          </button>
                        </td>
                        <td>#{e.tracks.join(' and #')}</td>
                        <td>{clock(e.time)}</td>
                        <td>
                          {types[e.kind][1]} · {e.seconds.toFixed(2)} s
                        </td>
                        <td>{e.frame}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="empty">
                <h2>No matching alerts</h2>
                <p>Thresholds and missing observations can affect coverage.</p>
              </div>
            )}
          </>
        )}
      </section>
      <p className="privacy-line">
        <ShieldCheck size={17} />
        Experimental safety alerts are for human inspection. They cannot generate e-challans.
      </p>
      {settings && (
        <Calibration
          clip={clip}
          index={index}
          report={report}
          submit={submit}
          close={() => setSettings(false)}
        />
      )}
    </div>
  )
}
