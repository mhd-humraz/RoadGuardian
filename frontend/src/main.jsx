import { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import axios from 'axios'
import {
  AlertCircle,
  ArrowRight,
  Check,
  ChevronRight,
  RotateCw,
  CircleHelp,
  ClipboardCheck,
  Cpu,
  Download,
  Film,
  FolderOpen,
  Keyboard,
  LoaderCircle,
  Menu,
  Pause,
  Play,
  RefreshCw,
  ScanLine,
  Activity,
  Settings,
  LogOut,
  ShieldCheck,
  Square,
  TableProperties,
  Upload,
  Video,
  X,
} from 'lucide-react'
import '@fontsource-variable/inter'
import './style.css'
import Player from './Player'
import Review from './Review'
import Safety from './Safety'
import { AccountGate, Administration } from './Accounts'
import { Counts, TrackDetails, Tracks } from './Tracks'
import { Modal } from './common'

const pages = [
  ['Traffic monitor', ScanLine],
  ['Video library', FolderOpen],
  ['Track log', TableProperties],
  ['Violation review', ClipboardCheck],
  ['Safety analysis', Activity],
]
const busy = (job) => ['processing', 'paused', 'stopping'].includes(job?.status)
const message = (error) => error.response?.data?.detail || error.message || 'Local service unavailable.'

function Sidebar({ user, logout, page, navigate, open, setOpen, dialog, device }) {
  return (
    <>
      {open && <button aria-label="Close menu" className="scrim" onClick={() => setOpen(false)} />}
      <aside className={open ? 'open' : ''}>
        <div className="brand">
          <ShieldCheck size={33} strokeWidth={2.2} />
          <span>
            RoadGuardian <em>AI</em>
          </span>
        </div>
        <nav aria-label="Workspace">
          <h3>Workspace</h3>
          {(user.role === 'admin' ? [...pages, ['Administration', Settings]] : pages).map(
            ([name, Icon]) => (
              <button
                onClick={() => navigate(name)}
                key={name}
                aria-current={name === page ? 'page' : undefined}
              >
                <Icon />
                {name}
              </button>
            ),
          )}
        </nav>
        <div className="side-end">
          <button onClick={() => dialog('keys')}>
            <Keyboard />
            Keyboard shortcuts
          </button>
          <button onClick={() => dialog('guide')}>
            <CircleHelp />
            Quick guide
          </button>
          {user.role !== 'practice' && (
            <>
              <div className="account-info">
                {user.name} · {user.role === 'admin' ? 'Admin' : 'Traffic operator'}
              </div>
              <button onClick={logout}>
                <LogOut />
                Sign out
              </button>
            </>
          )}
          <div className="engine">
            <Cpu size={21} />
            <div>
              <strong>Local processing</strong>
              <small>
                {device === 'synthetic'
                  ? 'Synthetic exercise'
                  : (device?.toUpperCase() || 'YOLOv8') + ' · ByteTrack'}
              </small>
            </div>
          </div>
        </div>
      </aside>
    </>
  )
}

function Guide({ keys, close }) {
  return (
    <Modal title={keys ? 'Keyboard shortcuts' : 'Quick guide'} close={close}>
      {keys ? (
        <>
          <p>Click the video to focus playback. Use these controls while viewing a recording.</p>
          {[
            ['Play or pause', 'Space'],
            ['Next frame', 'N or →'],
            ['Previous frame', '←'],
            ['Stop and rewind', 'Q'],
            ['Exit expanded view', 'Esc'],
          ].map(([action, key]) => (
            <div key={key} className="key-line">
              {action}
              <kbd>{key}</kbd>
            </div>
          ))}
        </>
      ) : (
        <>
          <h3>1. Choose a recording</h3>
          <p>
            Import an authorized MP4 or WebM, or choose a clip in the video library. The original stays in
            the local footage folder. Use clips up to 256 MB and 3,600 frames.
          </p>
          <h3>2. Review a frame</h3>
          <p>
            Run tracking, then pause and use the step buttons. The boxes show a track ID and detection
            confidence. Choose a box to see its history. Counts reflect active tracks in this frame.
          </p>
          <h3>3. Match a CSV row</h3>
          <p>
            Open the track log and search the ID. Pick a row to see its frame. Export CSV saves the complete
            clip log. IDs start over with each recording, so keep the clip ID with the track ID.
          </p>
          <h3>4. Check possible violations</h3>
          <p>
            Choose Violation review to scan the tracked recording or flag a vehicle on the paused frame.
            Check the original before approving. Keep unclear cases deferred. All e-challans are
            simulations.
          </p>
          <h3>5. Explore safety</h3>
          <p>
            Safety analysis shows track paths without calibration. For timing estimates, use a surveyed road
            rectangle and a recording at its original speed. These alerts have their own history.
          </p>
        </>
      )}
    </Modal>
  )
}

function Library({ clips, choose, refresh, importVideo, current, practice }) {
  return (
    <section className="panel library">
      <div className="panel-head">
        <h2>
          Local videos <span className="count">{clips.length}</span>
        </h2>
        <button
          className="icon-button"
          aria-label="Refresh library"
          title="Refresh library"
          onClick={refresh}
        >
          <RefreshCw />
        </button>
      </div>
      {clips.map((c) => (
        <div key={c.name} className="library-row">
          <button className="clip-row" onClick={() => choose(c)}>
            <span className="file-icon">
              <Film />
            </span>
            <span className="min-w-0 text-left">
              <strong className="truncate block">{c.name}</strong>
              <small>
                {(c.bytes / 1048576).toFixed(1)} MB · {c.ready ? 'Tracking complete' : 'Ready to analyze'}
              </small>
            </span>
            {c.name === current && <Check className="text-teal-600" size={17} />}
            <ChevronRight className="ml-auto" size={18} />
          </button>
          {c.ready && !practice && (
            <button
              className="icon-button"
              aria-label={'Run tracking again for ' + c.name}
              title="Run tracking again"
              onClick={() => choose({ ...c, ready: false })}
            >
              <RotateCw />
            </button>
          )}
        </div>
      ))}
      {!clips.length && (
        <div className="empty">
          <Video size={34} />
          <h2>No videos yet</h2>
          <p>Choose an authorized MP4 or WebM to start tracking vehicles.</p>
          <button onClick={importVideo} className="button primary">
            <Upload />
            Import video
          </button>
        </div>
      )}
    </section>
  )
}

function Analysis({ job, control }) {
  const paused = job.status === 'paused'
  const stopping = job.status === 'stopping'
  return (
    <div className="panel empty" aria-live="polite">
      {paused ? <Pause /> : <LoaderCircle className="animate-spin" />}
      <h2>{stopping ? 'Stopping' : paused ? 'Paused' : 'Tracking vehicles'}</h2>
      <p>
        {job.name} · {job.count} {job.total > 0 ? 'of ' + job.total : ''} frames{' '}
        {job.processingFps ? '· ' + job.processingFps.toFixed(1) + ' FPS' : ''}
      </p>
      <progress value={job.count} max={job.total || 3600} />
      <div className="flex gap-3">
        <button className="button" disabled={stopping} onClick={() => control(paused ? 'resume' : 'pause')}>
          {paused ? (
            <>
              <Play />
              Resume
            </>
          ) : (
            <>
              <Pause />
              Pause
            </>
          )}
        </button>
        <button className="button" disabled={stopping} onClick={() => control('stop')}>
          <Square />
          Stop
        </button>
      </div>
    </div>
  )
}

function App({ user, logout }) {
  const admin = user.role === 'admin'
  const [page, setPage] = useState(pages[0][0])
  const [menu, setMenu] = useState(false)
  const [modal, setModal] = useState(null)
  const [clips, setClips] = useState([])
  const [clip, setClip] = useState(null)
  const [job, setJob] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [index, setIndex] = useState(0)
  const [revision, remount] = useState(0)
  const [filter, setFilter] = useState('')
  const input = useRef(null)
  const monitor = page === pages[0][0]
  const library = page === pages[1][0]
  const review = page === pages[3][0]
  const managing = admin && page === 'Administration'
  const safety = page === pages[4][0]
  const active = busy(job)
  const disabled = loading || active

  function dialog(name) {
    setMenu(false)
    setModal(typeof name === 'number' ? { id: name, frame: index } : name)
  }
  function navigate(name) {
    dialog(null)
    if (name === pages[1][0]) rescan()
    if (name === pages[4][0] && clip)
      axios
        .get('/api/cameras')
        .then(({ data }) => setClip((old) => ({ ...old, camera: data[old.name] })))
        .catch((e) => setError(message(e)))
    setPage(name)
    setFilter('')
    setError('')
  }
  function jump(n) {
    navigate(pages[0][0])
    setIndex(n)
    remount((key) => key + 1)
  }

  const refresh = useCallback(async () => {
    const { data } = await axios.get('/api/clips')
    setClips(data)
    return data
  }, [])

  const loadClip = useCallback(async (name) => {
    const { data } = await axios.get('/api/clips/' + name + '/result')
    data.camera = (await axios.get('/api/cameras')).data[name]
    // Start just into the clip, so track associations have had time to settle.
    setIndex(Math.min(Math.floor(data.frames.length / 6), Math.round(2 * data.fps)))
    setClip(data)
    setFilter('')
    remount((key) => key + 1)
  }, [])

  useEffect(() => {
    async function init() {
      const list = await refresh()
      const { data } = await axios.get('/api/job')
      if (busy(data)) return setJob(data)
      const initial = list.find((c) => c.ready)
      if (initial) await loadClip(initial.name)
    }
    init()
      .catch((e) => setError(message(e)))
      .finally(() => setLoading(false))
  }, [loadClip, refresh])

  useEffect(() => {
    document.title = page + ' · RoadGuardian AI'
  }, [page])

  useEffect(() => {
    if (!active) return
    let stop = false
    let timer
    async function poll() {
      try {
        const { data } = await axios.get('/api/job')
        if (stop) return
        if (busy(data)) {
          setJob(data)
          timer = setTimeout(poll, 400)
          return
        }
        await refresh()
        if (data.status === 'ready') await loadClip(data.name)
        if (data.status === 'error') setError(data.error)
        setJob(null)
      } catch (e) {
        setError(message(e))
        setJob(null)
      }
    }
    timer = setTimeout(poll, 300)
    return () => {
      stop = true
      clearTimeout(timer)
    }
  }, [active, refresh, loadClip])

  async function choose(c) {
    if (disabled) return
    navigate(pages[0][0])
    setLoading(true)
    try {
      if (c.ready) await loadClip(c.name)
      else {
        await axios.post('/api/clips/' + c.name + '/start')
        setJob({ status: 'processing', name: c.name, count: 0 })
      }
    } catch (e) {
      setError(message(e))
    } finally {
      setLoading(false)
    }
  }

  async function control(action) {
    try {
      const { data } = await axios.post('/api/clips/' + job.name + '/' + action)
      if (busy(data)) setJob(data)
    } catch (e) {
      setError(message(e))
    }
  }

  async function upload(e) {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    dialog(null)
    setError('')
    setLoading(true)
    try {
      const name = file.name.replace(/\s+/g, '-')
      if (file.size > 256 * 1024 * 1024) throw new Error('Choose a video under 256 MB.')
      await axios.post('/api/import', file, {
        params: { name },
        headers: { 'Content-Type': 'application/octet-stream' },
      })
      await refresh()
      await choose({ name })
    } catch (e) {
      setError(message(e))
    } finally {
      setLoading(false)
    }
  }

  function openImport() {
    dialog('import')
  }
  function rescan() {
    setError('')
    refresh().catch((e) => setError(message(e)))
  }
  const libraryView = (
    <Library
      clips={clips}
      choose={choose}
      refresh={rescan}
      importVideo={openImport}
      current={clip?.name}
      practice={clip?.synthetic}
    />
  )
  return (
    <div className="app">
      <Sidebar
        user={user}
        logout={logout}
        page={page}
        navigate={navigate}
        open={menu}
        setOpen={setMenu}
        dialog={dialog}
        device={clip?.device}
      />
      <main>
        <header>
          <button className="icon-button menu" aria-label="Open menu" onClick={() => setMenu(true)}>
            <Menu />
          </button>
          <h1>{page}</h1>
          <div className="actions">
            {!clip?.synthetic && (
              <button className="button" disabled={disabled} onClick={openImport}>
                <Upload />
                Import video
              </button>
            )}
            {clip && !managing && !library && !review && !safety && !disabled && (
              <a download className="button primary" href={'/api/clips/' + clip.name + '/csv'}>
                <Download />
                Export CSV
              </a>
            )}
          </div>
        </header>
        {clip?.synthetic && (
          <div role="note" className="mb-4 bg-amber-50 text-amber-900 px-4 py-3 rounded-lg text-sm">
            <strong>Synthetic exercise</strong> · The track and score are scripted. Practice records reset
            when the server stops.
          </div>
        )}
        {error && (
          <div role="alert" className="error">
            <AlertCircle size={19} />
            {error}
            <button onClick={() => setError('')} aria-label="Dismiss error">
              <X size={17} />
            </button>
          </div>
        )}
        {loading ? (
          <div className="panel empty" role="status">
            <LoaderCircle className="animate-spin" />
            Loading local video…
          </div>
        ) : active ? (
          <Analysis job={job} control={control} />
        ) : managing ? (
          <Administration user={user} clips={clips} />
        ) : safety && clip ? (
          <Safety
            key={clip.name}
            clip={clip}
            index={index}
            jump={jump}
            library={() => navigate(pages[1][0])}
          />
        ) : review ? (
          <Review
            clip={clip}
            index={index}
            library={() => navigate(pages[1][0])}
            inspect={(data, frame) => {
              setClip(data)
              jump(frame)
            }}
          />
        ) : library || !clip ? (
          libraryView
        ) : (
          <>
            {monitor ? (
              <div className="monitor-grid">
                <Player
                  key={revision}
                  clip={clip}
                  index={index}
                  setIndex={setIndex}
                  pick={() => {
                    rescan()
                    dialog('clips')
                  }}
                  select={dialog}
                  modal={modal}
                />
                <Counts
                  tracks={clip.frames[index].tracks}
                  filter={filter}
                  onFilter={(label) => setFilter(filter === label ? '' : label)}
                />
              </div>
            ) : (
              <div className="log-banner">
                <Film size={18} />
                <strong className="truncate">{clip.name}</strong>
                <span>{clip.frames.length} frames</span>
                <button className="link" onClick={() => navigate(pages[0][0])}>
                  View monitor <ArrowRight size={16} />
                </button>
              </div>
            )}
            <Tracks
              key={page + clip.name}
              clip={clip}
              index={index}
              filter={filter}
              setFilter={setFilter}
              select={dialog}
              log={!monitor}
              jump={jump}
            />
          </>
        )}
        <input hidden ref={input} type="file" accept=".mp4,.webm" onChange={upload} />
        {modal === 'import' && (
          <Modal title="Import video" close={() => dialog(null)}>
            <p>
              Choose a recording you have permission to use. A copy is saved in the local <b>footage</b>{' '}
              folder for tracking.
            </p>
            <p>H.264 MP4 or VP9 WebM · Up to 256 MB and 3,600 frames</p>
            <button className="button primary" onClick={() => input.current.click()}>
              <FolderOpen />
              Choose local video
            </button>
          </Modal>
        )}
        {modal === 'clips' && (
          <Modal title="Choose a recording" close={() => dialog(null)}>
            {libraryView}
          </Modal>
        )}
        {['keys', 'guide'].includes(modal) && <Guide keys={modal === 'keys'} close={() => dialog(null)} />}
        {modal?.id != null && (
          <TrackDetails
            id={modal.id}
            clip={clip}
            index={modal.frame}
            jump={jump}
            close={() => dialog(null)}
          />
        )}
      </main>
    </div>
  )
}

createRoot(document.getElementById('root')).render(
  <AccountGate>{(props) => <App key={props.user.name + props.user.role} {...props} />}</AccountGate>,
)
