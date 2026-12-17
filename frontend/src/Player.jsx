import { useEffect, useRef, useState } from 'react'
import {
  ChevronDown,
  Film,
  Gauge,
  Maximize,
  Minimize,
  Pause,
  Play,
  Scan,
  SkipBack,
  SkipForward,
  Square,
  Video,
} from 'lucide-react'
import { classes, clock } from './common'

// Match the decoder timestamps, including frames without a track row.
function frameAt(frames, time) {
  let left = 0
  let right = frames.length
  while (left + 1 < right) {
    const mid = Math.floor((left + right) / 2)
    if (frames[mid].time <= time + 0.00001) left = mid
    else right = mid
  }
  return left
}

function Boxes({ tracks, clip, select, width }) {
  const labels = []
  return tracks.map(({ id, label, confidence, box }) => {
    const x = (box[0] / clip.width) * 100
    const y = (box[1] / clip.height) * 100
    const w = ((box[2] - box[0]) / clip.width) * 100
    const h = ((box[3] - box[1]) / clip.height) * 100
    const compact = width < 540
    const tagWidth = compact ? 52 : 78
    const tagHeight = compact ? 15 : 19
    const left = Math.min((x * width) / 100, Math.max(0, width - tagWidth))
    const top = (y * width * clip.height) / clip.width / 100
    let tag = Math.max(0, top - tagHeight)
    // Stagger labels in dense traffic. Keep a connector to their own box.
    while (
      tag >= tagHeight &&
      labels.some((p) => Math.abs(p.left - left) < tagWidth && Math.abs(p.tag - tag) < tagHeight - 1)
    )
      tag -= tagHeight
    labels.push({ left, tag })
    const percent = Math.round(confidence * 100)
    return (
      <div key={id} style={{ '--line': classes[label].line }}>
        <div className="box" style={{ left: x + '%', top: y + '%', width: w + '%', height: h + '%' }} />
        <button
          className="tag"
          style={{ left, top: tag, '--drop': Math.max(0, top - tag - tagHeight) + 'px' }}
          title={label + ' #' + id + ' · ' + percent + '%'}
          onClick={() => select(id)}
        >
          #{id} <span>{percent}%</span>
        </button>
      </div>
    )
  })
}

function PlayerButton({ name, onClick, children, disabled }) {
  return (
    <button
      title={name}
      aria-label={name}
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  )
}

export default function Player({ clip, index, setIndex, pick, select, modal }) {
  const media = useRef(null)
  const surface = useRef(null)
  const [playing, setPlaying] = useState(false)
  const [overlay, setOverlay] = useState(true)
  const [error, setError] = useState('')
  const [width, setWidth] = useState(0)
  const [expanded, setExpanded] = useState(false)
  const [rate, setRate] = useState(1)
  const frames = clip.frames
  const frame = frames[index]
  const end = frames.length - 1
  const duration = frames[end].time + 1 / clip.fps

  function seek(next) {
    const n = Math.max(0, Math.min(end, Number(next)))
    const player = media.current
    player.pause()
    // Seek just inside the presentation interval, avoiding rounded boundaries.
    const delta = (frames[n + 1]?.time ?? duration) - frames[n].time
    player.currentTime = frames[n].time + delta * 0.25
    setIndex(n)
  }
  async function toggle() {
    const player = media.current
    if (!player.paused) return player.pause()
    if (index === end) seek(0)
    try {
      await player.play()
    } catch (e) {
      if (e.name !== 'AbortError') setError('Playback failed. Try an H.264 MP4 or VP9 WebM clip.')
    }
  }
  useEffect(() => {
    const observer = new ResizeObserver((entries) => setWidth(entries[0].contentRect.width))
    observer.observe(surface.current)
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    const player = media.current
    if (modal) player.pause()
  }, [modal])
  useEffect(() => {
    if (!playing) return
    const player = media.current
    let request
    const tick = (_, info) => {
      if (player.paused) return
      setIndex(frameAt(frames, info?.mediaTime ?? player.currentTime))
      request = player.requestVideoFrameCallback?.(tick) ?? requestAnimationFrame(tick)
    }
    tick()
    return () => {
      if (player.cancelVideoFrameCallback) player.cancelVideoFrameCallback(request)
      else cancelAnimationFrame(request)
    }
  }, [playing, frames, setIndex])
  useEffect(() => {
    function hotkey(e) {
      if (modal || e.ctrlKey || e.metaKey || e.altKey || e.target.matches('input, select, textarea')) return
      if (e.code === 'Space' && !e.target.closest('button')) {
        e.preventDefault()
        toggle()
      }
      if (e.key.toLowerCase() === 'n' || e.key === 'ArrowRight') seek(index + 1)
      if (e.key === 'ArrowLeft') seek(index - 1)
      if (e.key.toLowerCase() === 'q') seek(0)
      if (e.key === 'Escape') setExpanded(false)
    }
    window.addEventListener('keydown', hotkey)
    return () => window.removeEventListener('keydown', hotkey)
  })
  return (
    <div className={'panel player-panel' + (expanded ? ' expanded' : '')}>
      <div className="panel-head">
        <button className="filename" title="Choose another video" onClick={pick}>
          <Film size={18} />
          <strong className="truncate">{clip.name}</strong>
          <ChevronDown size={16} />
        </button>
        <button
          role="switch"
          aria-checked={overlay}
          className="toggle"
          onClick={() => setOverlay(!overlay)}
        >
          <span>Boxes</span>
          <i />
        </button>
      </div>
      <div className="player">
        <div
          ref={surface}
          className="screen"
          style={{ aspectRatio: clip.width + '/' + clip.height, '--aspect': clip.width / clip.height }}
        >
          <video
            ref={media}
            src={'/api/clips/' + clip.name + '/video'}
            playsInline
            muted
            preload="auto"
            onLoadedMetadata={() => seek(index)}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onEnded={() => setIndex(end)}
            onError={() => setError('Cannot play this format. Try H.264 MP4 or VP9 WebM.')}
            onClick={toggle}
            tabIndex={-1}
          />
          {overlay && !error && width > 0 && (
            <Boxes clip={clip} tracks={frame.tracks} width={width} select={select} />
          )}
          <div className="frame-badge">
            Frame {index} <span>/ {end}</span>
          </div>
          {error && (
            <div className="video-error" role="alert">
              {error}
            </div>
          )}
        </div>
        <div className="control-bar">
          <input
            type="range"
            min="0"
            max={end}
            value={index}
            className="seek"
            aria-label="Seek to frame"
            onChange={(e) => seek(e.target.value)}
            style={{ '--progress': (100 * index) / (end || 1) + '%' }}
          />
          <div className="controls">
            <PlayerButton name={playing ? 'Pause' : 'Play'} onClick={toggle}>
              {playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
            </PlayerButton>
            <PlayerButton name="Stop and rewind" onClick={() => seek(0)}>
              <Square size={14} fill="currentColor" />
            </PlayerButton>
            <span className="divider" />
            <PlayerButton name="Previous frame" onClick={() => seek(index - 1)} disabled={!index}>
              <SkipBack size={15} fill="currentColor" />
            </PlayerButton>
            <PlayerButton name="Next frame" onClick={() => seek(index + 1)} disabled={index === end}>
              <SkipForward size={15} fill="currentColor" />
            </PlayerButton>
            <span className="time">
              {clock(frame.time)} <span>/ {clock(duration)}</span>
            </span>
            <select
              value={rate}
              aria-label="Playback speed"
              onChange={(e) => {
                setRate(Number(e.target.value))
                media.current.playbackRate = Number(e.target.value)
              }}
            >
              {[0.25, 0.5, 1, 1.5, 2].map((r) => (
                <option key={r} value={r}>
                  {r}×
                </option>
              ))}
            </select>
            <PlayerButton
              name={expanded ? 'Exit expanded view' : 'Expand video'}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? <Minimize /> : <Maximize />}
            </PlayerButton>
          </div>
        </div>
      </div>
      <div className="specs">
        <span>
          <Scan />
          {clip.width} × {clip.height}
        </span>
        <span>
          <Video />
          Source <b>{+clip.fps.toFixed(2)} FPS</b>
        </span>
        <span>
          <Gauge />
          {clip.synthetic ? (
            <b>Authored track</b>
          ) : (
            <>
              Processing <b>{clip.processingFps.toFixed(1)} FPS</b>
            </>
          )}
        </span>
      </div>
    </div>
  )
}
