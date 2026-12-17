import { useState, useEffect } from 'react'
import axios from 'axios'
import { ShieldCheck, ArrowRight, Users, Video, ClipboardCheck, Activity } from 'lucide-react'
import './accounts.css'

function message(e) {
  const detail = e.response?.data?.detail
  return Array.isArray(detail) ? detail.map((d) => d.msg).join(' ') : detail || e.message
}

export function AccountGate({ children }) {
  const [user, setUser] = useState(undefined)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const id = axios.interceptors.response.use(
      (r) => r,
      (e) => {
        if (e.response?.status === 401) setUser(null)
        return Promise.reject(e)
      },
    )
    async function refresh() {
      try {
        const { data } = await axios.get('/api/session')
        setUser(data)
      } catch (e) {
        setError(message(e))
        setUser(null)
      }
    }
    refresh()
    const timer = setInterval(refresh, 30000)
    window.addEventListener('focus', refresh)
    return () => {
      clearInterval(timer)
      window.removeEventListener('focus', refresh)
      axios.interceptors.response.eject(id)
    }
  }, [])
  async function login(e) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setBusy(true)
    try {
      const { data } = await axios.post('/api/auth/login', Object.fromEntries(form))
      setUser(data)
      setError('')
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  async function logout() {
    try {
      await axios.post('/api/auth/logout')
      window.location.reload()
    } catch (e) {
      setError('Logout failed. Reconnect and retry.')
      setUser(null)
    }
  }
  if (user === undefined) return <div className="empty">Checking session…</div>
  if (user) return children({ user, logout })
  return (
    <div className="signin">
      <form className="panel" onSubmit={login}>
        <div className="flex items-center gap-3 text-lg">
          <ShieldCheck color="#008c80" size={34} />
          <strong>
            RoadGuardian <span className="text-teal-700">AI</span>
          </strong>
        </div>
        <h1>Sign in</h1>
        <label>
          Username
          <input name="name" required autoComplete="username" minLength={3} maxLength={40} />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            required
            autoComplete="current-password"
            minLength={12}
            maxLength={128}
          />
        </label>
        {error && (
          <div role="alert" className="error">
            {error}
          </div>
        )}
        <button className="button primary" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
          <ArrowRight />
        </button>
        <p>
          First time on this computer? Create the administrator in your project terminal with{' '}
          <code>python -m roadguardian.accounts</code>.
        </p>
      </form>
    </div>
  )
}

export function Administration({ user, clips }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')
  const [video, setVideo] = useState(clips[0]?.name || '')
  async function refresh() {
    const results = await Promise.all(
      ['admin/users', 'admin/settings', 'cameras', 'review', 'safety/history'].map((path) =>
        axios.get('/api/' + path),
      ),
    )
    const [users, settings, cameras, events, history] = results.map((r) => r.data)
    setData({ users, settings, cameras, events, history })
  }
  useEffect(() => {
    refresh().catch((e) => setError(message(e)))
  }, [])
  async function save(request, success, form) {
    setBusy(true)
    setError('')
    setNote('')
    try {
      await request
      form?.reset()
      await refresh()
      setNote(success)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  function submit(e, section) {
    e.preventDefault()
    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form))
    if (section === 'users') return save(axios.post('/api/admin/users', values), 'Account created.', form)
    if (section === 'camera')
      return save(axios.put('/api/admin/cameras/' + video, values), 'Camera assignment saved.')
    if (
      Number(values.preview_days) > 0 &&
      !window.confirm(
        'On the next review or preview request, permanently remove masked previews older than ' +
          values.preview_days +
          ' days? Decisions and original videos remain.',
      )
    )
      return
    save(axios.put('/api/admin/settings', values), 'Settings updated.')
  }
  if (!data) return <div className="panel empty">{error || 'Loading administration…'}</div>
  const { users, settings, cameras, events, history } = data
  return (
    <div className="admin-page">
      <div className="admin-stats">
        {[
          [Users, 'Active accounts', users.filter((u) => u.active).length],
          [Video, 'Local recordings', clips.length],
          [ClipboardCheck, 'Pending reviews', events.filter((e) => e.status === 'pending').length],
          [Activity, 'Safety alerts', history.reduce((n, r) => n + r.events.length, 0)],
        ].map(([Icon, label, count]) => (
          <div className="panel" key={label}>
            <Icon size={19} />
            {label}
            <strong>{count}</strong>
          </div>
        ))}
      </div>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {note && (
        <div className="scan-result mb-4" role="status">
          {note}
        </div>
      )}
      <div className="admin-grid">
        <section className="panel">
          <h2>Local accounts</h2>
          {users.map((u) => (
            <div className="account-row" key={u.name}>
              <div>
                <strong>{u.name}</strong>
                <p>
                  {u.role === 'admin' ? 'Administrator' : 'Traffic operator'} ·{' '}
                  {u.active ? 'Active' : 'Disabled'}
                </p>
              </div>
              {u.name === user.name ? (
                <span className="count">You</span>
              ) : (
                <button
                  disabled={busy}
                  className="button"
                  onClick={() =>
                    save(
                      axios.put('/api/admin/users/' + u.name, null, { params: { active: !u.active } }),
                      'Account updated.',
                    )
                  }
                >
                  {u.active ? 'Disable' : 'Enable'}
                </button>
              )}
            </div>
          ))}
          <form onSubmit={(e) => submit(e, 'users')}>
            <h3>Create account</h3>
            <label>
              Username
              <input name="name" required minLength={3} maxLength={40} autoComplete="off" />
            </label>
            <label>
              Password
              <input
                name="password"
                required
                type="password"
                minLength={12}
                maxLength={128}
                placeholder="At least 12 characters"
                autoComplete="new-password"
              />
            </label>
            <label>
              Role
              <select name="role">
                <option value="operator">Traffic operator</option>
                <option value="admin">Administrator</option>
              </select>
            </label>
            <button className="button primary" disabled={busy}>
              Create account
            </button>
          </form>
        </section>
        <div className="grid gap-4 min-w-0">
          <section className="panel">
            <h2>Camera assignments</h2>
            {!video ? (
              <p>Import a recording to assign its camera.</p>
            ) : (
              <>
                <label>
                  Recording
                  <select value={video} onChange={(e) => setVideo(e.target.value)}>
                    {clips.map((c) => (
                      <option key={c.name}>{c.name}</option>
                    ))}
                  </select>
                </label>
                <form key={video} onSubmit={(e) => submit(e, 'camera')}>
                  <label>
                    Camera ID
                    <input
                      name="camera"
                      required
                      maxLength={48}
                      defaultValue={cameras[video]?.camera}
                      placeholder="Campus gate"
                    />
                  </label>
                  <label>
                    Conditions
                    <select name="conditions" defaultValue={cameras[video]?.conditions || 'mixed'}>
                      <option value="mixed">Mixed</option>
                      <option value="daylight">Daylight</option>
                      <option value="rain">Rain</option>
                      <option value="low_light">Low light</option>
                    </select>
                  </label>
                  <button className="button" disabled={busy}>
                    Save camera
                  </button>
                </form>
              </>
            )}
          </section>
          <section className="panel">
            <h2>System settings</h2>
            <form onSubmit={(e) => submit(e, 'settings')}>
              <label>
                New session lifetime in hours
                <input type="number" min="1" max="24" name="hours" required defaultValue={settings.hours} />
              </label>
              <label>
                Masked preview retention in days
                <input
                  type="number"
                  min="0"
                  max="3650"
                  name="preview_days"
                  required
                  defaultValue={settings.preview_days}
                />
              </label>
              <p>
                Zero keeps previews. Expired previews are removed when the review queue or a preview opens.
                Original videos, plates and notes remain.
              </p>
              <button className="button" disabled={busy}>
                Save settings
              </button>
            </form>
          </section>
        </div>
      </div>
    </div>
  )
}
