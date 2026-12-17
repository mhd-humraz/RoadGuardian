import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, ListFilter, Search, X, Crosshair } from 'lucide-react'
import { Cell, Pie, PieChart, Tooltip, ResponsiveContainer, LineChart, Line, XAxis, YAxis } from 'recharts'
import { classes, clock, Modal, Vehicle } from './common'

export function Counts({ tracks, filter, onFilter }) {
  const counts = Object.keys(classes).map((label) => ({
    label,
    name: classes[label].title,
    value: tracks.filter((t) => t.label === label).length,
  }))
  const slices = counts.filter((c) => c.value > 0)
  return (
    <section className="panel counts">
      <div className="panel-head">
        <h2>Vehicle counts</h2>
      </div>
      <div className="counts-body">
        <div className="donut">
          <PieChart width={190} height={190}>
            <Pie
              data={slices.length ? slices : [{ value: 1 }]}
              dataKey="value"
              innerRadius={68}
              outerRadius={89}
              startAngle={90}
              endAngle={-270}
              strokeWidth={0}
              paddingAngle={slices.length > 1 ? 2.8 : 0}
              cornerRadius={3}
              isAnimationActive={false}
              onClick={(d) => d.label && onFilter(d.label)}
            >
              {slices.length ? (
                slices.map((c) => <Cell key={c.label} fill={classes[c.label].color} cursor="pointer" />)
              ) : (
                <Cell fill="#e9edf2" />
              )}
            </Pie>
            {slices.length > 0 && <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />}
          </PieChart>
          <div className="donut-total">
            <strong>{tracks.length}</strong>
            <span>In frame</span>
          </div>
        </div>
        <div className="breakdown">
          {counts.map((item) => (
            <button
              key={item.label}
              aria-pressed={filter === item.label}
              onClick={() => onFilter(item.label)}
              title={'Filter active tracks by ' + item.label}
            >
              <Vehicle label={item.label} plural />
              <b>{item.value}</b>
              <span className="share">{Math.round((100 * item.value) / (tracks.length || 1))}%</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}

function positions(track) {
  return track.box.map(Math.round).join(', ')
}

export function Tracks({ clip, index, filter, setFilter, select, log, jump }) {
  const [text, setText] = useState('')
  const [page, setPage] = useState(0)
  const all = useMemo(
    () =>
      log
        ? clip.frames.flatMap((frame, n) => frame.tracks.map((t) => ({ ...t, index: n, time: frame.time })))
        : [],
    [clip, log],
  )
  const source = log ? all : clip.frames[index].tracks
  const term = text.trim().replace(/^#/, '')
  const rows = source.filter((t) => (!filter || filter === t.label) && (!term || String(t.id) === term))
  const limit = 12
  const current = Math.min(page, Math.max(0, Math.ceil(rows.length / limit) - 1))
  const visible = rows.slice(current * limit, (current + 1) * limit)
  useEffect(() => setPage(0), [filter, text, clip, log])
  return (
    <section className="panel tracks">
      <div className="panel-head">
        <h2>
          {log ? 'Tracking data' : 'Active tracks'}{' '}
          <span className="count">{rows.length.toLocaleString()}</span>
        </h2>
        <div className="flex items-center gap-3 filters">
          <label>
            <Search size={16} />
            <input
              type="search"
              placeholder="Search ID"
              aria-label="Search track ID"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <label>
            <ListFilter size={16} />
            <select
              aria-label="Filter by vehicle class"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">All classes</option>
              {Object.keys(classes).map((key) => (
                <option key={key} value={key}>
                  {classes[key].title}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Track ID</th>
              <th>Vehicle class</th>
              <th>Confidence</th>
              {log && <th>Frame</th>}
              <th>Video time</th>
              <th>Bounding box (px)</th>
              <th aria-label="View details" />
            </tr>
          </thead>
          <tbody>
            {visible.map((t) => {
              const pos = log ? t.index : index
              return (
                <tr key={t.id + '-' + pos} onClick={() => (log ? jump(pos) : select(t.id))}>
                  <td>
                    <button
                      className="id-link"
                      aria-label={log ? 'Show track ' + t.id + ' on frame ' + pos : 'View track ' + t.id}
                    >
                      #{t.id}
                    </button>
                  </td>
                  <td>
                    <Vehicle label={t.label} />
                  </td>
                  <td>
                    <div className="confidence">
                      <span>
                        <i style={{ width: t.confidence * 100 + '%' }} />
                      </span>
                      {(t.confidence * 100).toFixed(1)}%
                    </div>
                  </td>
                  {log && <td>{pos}</td>}
                  <td>{clock(clip.frames[pos].time, 3)}</td>
                  <td className="coordinates">{positions(t)}</td>
                  <td>
                    <ChevronRight size={17} />
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {!visible.length && (
        <div className="no-results">
          {source.length ? 'No tracks match these filters.' : 'No active tracks in this frame.'}
          {(text || filter) && (
            <button
              className="link"
              onClick={() => {
                setText('')
                setFilter('')
              }}
            >
              <X size={14} /> Clear filters
            </button>
          )}
        </div>
      )}
      {rows.length > limit && (
        <div className="pagination">
          <span>
            {current * limit + 1}–{current * limit + visible.length} of {rows.length} rows
          </span>
          <button
            className="icon-button"
            aria-label="Previous page"
            onClick={() => setPage(current - 1)}
            disabled={!current}
          >
            <ChevronLeft />
          </button>
          <button
            className="icon-button"
            aria-label="Next page"
            onClick={() => setPage(current + 1)}
            disabled={(current + 1) * limit >= rows.length}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </section>
  )
}

export function TrackDetails({ id, clip, index, close, jump }) {
  const samples = clip.frames.map((frame, i) => {
    const track = frame.tracks.find((t) => t.id === id)
    return { index: i, confidence: track ? +(100 * track.confidence).toFixed(2) : null, track }
  })
  const matches = samples.filter((t) => t.track)
  const first = matches[0].index
  const last = matches.at(-1).index
  const selected = samples[index].track
  return (
    <Modal title={'Track #' + id} close={close}>
      <div className="detail">
        <Vehicle label={selected.label} />
        <strong>{(selected.confidence * 100).toFixed(2)}%</strong> confidence
      </div>
      <p>
        {clip.name} · Frame {index} · {clock(clip.frames[index].time, 3)}
      </p>
      <p>
        Box (x1, y1, x2, y2) in pixels
        <br />
        <b>{selected.box.join(', ')}</b>
      </p>
      <h3>Confidence over time</h3>
      <ResponsiveContainer width="100%" height={155}>
        <LineChart data={samples.slice(first, last + 1)}>
          <XAxis dataKey="index" minTickGap={24} tick={{ fontSize: 11 }} />
          <YAxis width={39} unit="%" domain={[0, 100]} tick={{ fontSize: 11 }} />
          <Tooltip labelFormatter={(n) => 'Frame ' + n} formatter={(v) => [v + '%', 'Confidence']} />
          <Line
            dataKey="confidence"
            stroke="#039889"
            strokeWidth={2}
            dot={matches.length === 1}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
      <p>
        {matches.length} observations across frames {first}–{last}. A gap means the tracker returned no box
        for this ID.
      </p>
      <button className="button primary" onClick={() => jump(first)}>
        <Crosshair />
        Show first observation
      </button>
    </Modal>
  )
}
