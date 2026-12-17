import { useEffect, useState } from 'react'
import axios from 'axios'
import {
  ArrowRight,
  Check,
  ChevronRight,
  ClipboardCheck,
  FileCheck2,
  Film,
  Flag,
  LoaderCircle,
  RefreshCw,
  ScanLine,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { clock, Modal } from './common'
import { ManualFlag, ScanOptions } from './ScanOptions'
import './review.css'

const names = { helmet: 'Helmet', red_light: 'Red light' }
const statuses = ['pending', 'deferred', 'approved', 'rejected']
const api = '/api/review'

function message(error) {
  const detail = error.response?.data?.detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(' ')
  return detail || error.message || 'Local review service unavailable.'
}

function Status({ status }) {
  return <span className={'review-status ' + status}>{status}</span>
}

function ReviewEvent({ event, update, inspect, setLocked }) {
  const [plate, setPlate] = useState(event.plate)
  const [note, setNote] = useState('')
  const [result, setResult] = useState(null)
  const [verified, setVerified] = useState(false)
  const [busy, setBusy] = useState('')
  const [failed, setFailed] = useState('')
  const [noPreview, setNoPreview] = useState(false)
  const base = api + '/' + event.id + '/'
  async function submit(action, status) {
    setLocked(true)
    setBusy(action)
    setFailed('')
    try {
      if (action === 'recording') {
        const { data } = await axios.get(base + action)
        return inspect(data, event.frame)
      }
      const { data } = await axios.post(
        base + action,
        action === 'decision'
          ? { version: event.version, status, plate, note, verified }
          : { version: event.version },
      )
      if (action === 'ocr') setResult(data)
      else update(data)
    } catch (error) {
      setFailed(message(error))
    } finally {
      setLocked(false)
      setBusy('')
    }
  }
  function edit(value) {
    setPlate(value)
    setVerified(false)
  }
  const changed = plate !== event.plate || note !== ''
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <Status status={event.status} />
        <strong>Track #{event.track_id}</strong> · Frame {event.frame} · {clock(event.seconds)}
      </div>
      <p className="break-all">{event.name}</p>
      {noPreview ? (
        <p>Metadata only. No masked image available.</p>
      ) : (
        <figure>
          <img
            className="rounded-lg w-full"
            alt="Blurred scene with the tracked vehicle outlined"
            src={base + 'preview'}
            onError={() => setNoPreview(true)}
          />
          <figcaption className="mt-2 text-xs text-slate-500">
            Masked overview · {event.source === 'manual' ? 'Manual report' : 'Automatic scan'}
          </figcaption>
        </figure>
      )}
      <div>
        <p>
          {event.reason}{' '}
          {event.score != null && 'Lowest sample confidence ' + Math.round(event.score * 100) + '%.'}
        </p>
        <button className="link mt-2" disabled={!!busy} onClick={() => submit('recording')}>
          Inspect original in monitor <ArrowRight size={15} />
        </button>
      </div>
      {event.issued ? (
        <section className="receipt">
          <h3>Simulated e-challan · {event.simulation}</h3>
          <strong>
            {event.plate} · {names[event.kind]}
          </strong>
          <p>{new Date(event.issued).toLocaleString()}</p>
          <p>Classroom demonstration only. No fine or legal effect. No information was sent.</p>
        </section>
      ) : (
        <>
          {event.status === 'approved' && (
            <div className="receipt">
              <h3>Approved for simulation · {event.plate}</h3>
              <p>Creating a simulation locks this local record. No fine or notice is sent.</p>
              <button
                className="button primary"
                disabled={!!busy || changed}
                onClick={() => submit('challan')}
              >
                <FileCheck2 />
                Create simulated e-challan
              </button>
            </div>
          )}
          <label className="field">
            Plate number
            <input
              value={plate}
              maxLength={20}
              autoComplete="off"
              placeholder="Leave blank if unclear"
              onChange={(e) => edit(e.target.value.toUpperCase())}
            />
          </label>
          <button className="button" disabled={!!busy} onClick={() => submit('ocr')}>
            {busy === 'ocr' ? <LoaderCircle className="animate-spin" /> : <ScanLine />}Read plate across
            frames
          </button>
          {result && (
            <div role="status">
              <p>
                {result.localized} regions found · {result.readings} candidate reads.{' '}
                {result.suggestion
                  ? 'Check the suggestion against the recording.'
                  : 'No reliable suggestion. Defer if unreadable.'}
              </p>
              {result.suggestion && (
                <button className="link" onClick={() => edit(result.suggestion)}>
                  Use {result.suggestion}
                </button>
              )}
            </div>
          )}
          <label className="field">
            Review note
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows="2"
              maxLength={500}
              placeholder="Reason for this decision"
            />
          </label>
          <label className="check-line">
            <input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} />I
            checked the original recording and verified the event and plate.
          </label>
          <div className="flex gap-2 flex-wrap">
            <button
              className="button primary"
              disabled={!!busy || !verified || !plate.trim()}
              onClick={() => submit('decision', 'approved')}
            >
              <Check />
              Approve
            </button>
            <button
              className="button text-red-700"
              disabled={!!busy}
              onClick={() => submit('decision', 'rejected')}
            >
              Reject
            </button>
            <button className="button" disabled={!!busy} onClick={() => submit('decision', 'deferred')}>
              Defer
            </button>
          </div>
        </>
      )}
      {failed && (
        <div role="alert" className="error">
          {failed}
        </div>
      )}
      {!!event.history.length && (
        <div className="review-history">
          <h3>Review history</h3>
          {[...event.history].reverse().map((entry, i) => (
            <div key={i}>
              <Status status={entry.status} /> {entry.plate} · {new Date(entry.at).toLocaleString()}
              {entry.note && <p>{entry.note}</p>}
            </div>
          ))}
        </div>
      )}
    </>
  )
}

function Queue({ events, open, reload }) {
  const [term, setTerm] = useState('')
  const [filter, setFilter] = useState('')
  const [kind, setKind] = useState('')
  const rows = events.filter(
    (e) =>
      (!filter || e.status === filter) &&
      (!kind || e.kind === kind) &&
      [e.name, '#' + e.track_id, e.plate, e.simulation || ''].some((v) =>
        v.toLowerCase().includes(term.trim().toLowerCase()),
      ),
  )
  return (
    <section className="panel tracks">
      <div className="panel-head">
        <h2>
          Review queue <span className="count">{rows.length}</span>
        </h2>
        <div className="flex flex-wrap items-center gap-2 filters">
          <label>
            <Search size={16} />
            <input
              type="search"
              aria-label="Search reviews"
              placeholder="Video, ID or plate"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
            />
          </label>
          <label>
            <select aria-label="Review status" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">All statuses</option>
              {statuses.map((s) => (
                <option key={s} value={s}>
                  {s[0].toUpperCase() + s.slice(1)}
                </option>
              ))}
            </select>
          </label>
          <label>
            <select aria-label="Review type" value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="">All types</option>
              {Object.entries(names).map(([value, name]) => (
                <option value={value} key={value}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <button className="icon-button" aria-label="Refresh queue" onClick={reload}>
            <RefreshCw />
          </button>
        </div>
      </div>
      {rows.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {['Event', 'Recording', 'Track', 'Video time', 'Plate', 'Status', ''].map((v) => (
                  <th key={v}>{v}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((event) => (
                <tr key={event.id} onClick={() => open(event)}>
                  <td>
                    <button className="id-link">
                      {names[event.kind]} · #{event.id}
                    </button>
                    <small className="block text-slate-500">
                      {event.source === 'manual' ? 'Manual report' : 'Automatic scan'}
                    </small>
                  </td>
                  <td>{event.name}</td>
                  <td>#{event.track_id}</td>
                  <td>{clock(event.seconds)}</td>
                  <td>{event.plate || '—'}</td>
                  <td>
                    <Status status={event.status} />
                    {event.issued && <small className="ml-2">{event.simulation}</small>}
                  </td>
                  <td>
                    <ChevronRight size={17} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty border-t border-slate-100">
          <ClipboardCheck size={32} />
          <h2>{events.length ? 'No matches' : 'No events to review'}</h2>
          <p>
            {events.length
              ? 'Try a different search or filter.'
              : 'Scan a tracked recording or flag a vehicle on the current frame.'}
          </p>
        </div>
      )}
    </section>
  )
}

export default function Review({ clip, index, library, inspect }) {
  const [events, setEvents] = useState(null)
  const [modal, setModal] = useState(null)
  const [summary, setSummary] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function reload() {
    setError('')
    try {
      setEvents((await axios.get(api)).data)
    } catch (e) {
      setError(message(e))
    }
  }
  useEffect(() => {
    reload()
  }, [])
  function open(value) {
    setModal(value)
    setError('')
  }
  async function send(action, body) {
    setBusy(true)
    setError('')
    setSummary('')
    try {
      const { data } = await axios.post(api + '/' + action + '/' + clip.name, body)
      const obs = data.observations
      setSummary(
        [
          data.added + ' added',
          data.duplicates + ' already queued',
          body.helmet &&
            'Rider samples · ' +
              obs.helmet +
              ' helmet, ' +
              obs.no_helmet +
              ' no helmet, ' +
              obs.uncertain +
              ' uncertain',
          body.signal && obs.red_frames + ' red frames',
        ]
          .filter(Boolean)
          .join(' · '),
      )
      open(null)
      await reload()
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  function update(event) {
    setEvents(events.map((e) => (e.id === event.id ? event : e)))
    open(event)
  }
  const selected = modal?.id
  return (
    <div className="review">
      <section className="panel review-source">
        <span className="file-icon">
          <Film size={20} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="truncate">{clip?.name || 'Select a tracked video'}</h2>
          <p>
            {clip ? 'Frame ' + index + ' · ' + clock(clip.frames[index].time) + ' · ' : ''}
            <button className="link" onClick={library}>
              Video library
            </button>
          </p>
        </div>
        {clip && (
          <div className="flex flex-wrap gap-2">
            <button
              className="button"
              disabled={!clip.frames[index].tracks.length}
              onClick={() => open('flag')}
            >
              <Flag />
              Flag vehicle
            </button>
            <button className="button primary" onClick={() => open('scan')}>
              <ScanLine />
              Scan video
            </button>
          </div>
        )}
      </section>
      {summary && (
        <div className="scan-result" role="status">
          <Check size={18} />
          {summary}
        </div>
      )}
      {error && !modal && (
        <div className="error mt-3" role="alert">
          {error}
          <button className="link" onClick={reload}>
            Retry
          </button>
        </div>
      )}
      {events ? (
        <Queue events={events} open={open} reload={reload} />
      ) : (
        !error && (
          <div className="empty">
            <LoaderCircle className="animate-spin" />
            Loading reviews…
          </div>
        )
      )}
      <p className="privacy-line">
        <ShieldCheck size={17} />
        Masked previews stay on this computer. A human must verify every simulation.
      </p>
      {modal && (
        <Modal
          title={
            selected
              ? names[modal.kind] + ' · Event #' + selected
              : modal === 'scan'
                ? 'Scan video'
                : 'Flag vehicle'
          }
          close={() => {
            if (!busy) open(null)
          }}
          locked={busy}
        >
          {selected ? (
            <ReviewEvent
              key={modal.version}
              event={modal}
              setLocked={setBusy}
              update={update}
              inspect={inspect}
            />
          ) : (
            <>
              <strong className="truncate">{clip.name}</strong>
              {busy && (
                <div className="empty" role="status">
                  <LoaderCircle className="animate-spin" />
                  Processing locally…
                </div>
              )}
              <div className={busy ? 'hidden' : 'contents'}>
                {modal === 'scan' ? (
                  <ScanOptions clip={clip} index={index} send={send} />
                ) : (
                  <ManualFlag clip={clip} index={index} send={send} />
                )}
              </div>
              {error && (
                <div className="error" role="alert">
                  {error}
                </div>
              )}
            </>
          )}
        </Modal>
      )}
    </div>
  )
}
