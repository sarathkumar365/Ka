import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, keys, type Routing } from '../../lib/api'
import { Icon } from '../../lib/icons'
import { getTheme, setTheme } from '../../lib/theme'
import { GoogleSection } from './GoogleSection'

/** Feature flags in the design's words. Only these are shown; `web_ui` is left out because you are using it. */
const FLAGS: Record<string, [string, string]> = {
  intake: ['Setup and imports', 'Read a resume or what another assistant knows into Pending.'],
  google: ['Google Drive and Sheets', 'Pick up statements from Drive and keep a Sheet copy.'],
  nightly_extraction: ['Suggest facts and rules', 'Ka proposes what it notices. You still approve each one.'],
  category_suggestions: ['Category suggestions', 'Ka suggests a category for new transactions.'],
  web_search: ['Web search', 'Ka can search the web and read pages.'],
  movies: ['Movies', 'Taste, new releases and where to watch in Canada.'],
  loops: ['Loops', 'Scheduled tasks Ka runs on its own.'],
  tracing: ['Tracing', 'Every chat recorded in your local Langfuse.'],
  feedback: ['Feedback', 'Thumbs up and down on replies, sent to Langfuse.'],
  local_models: ['Local models', 'Try models running on this machine.'],
}
const ROLES: Record<string, string> = {
  chat: 'Answers',
  classification: 'Sorting',
  extraction: 'Memory and summaries',
  reasoning: 'Loops',
  grading: 'Eval grader',
}

const MODES = { vendor: 'Vendor', local_first: 'Local first', local_only: 'Local only' }
const JOBS: Record<string, string> = {
  chat: 'Answers',
  category_suggestions: 'Sorting',
  nightly_extraction: 'Memory',
  page_summary: 'Page summaries',
  loops: 'Loops',
}

function Row({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="srow">
      <div className="stext">
        <span>{title}</span>
        <span>{detail}</span>
      </div>
    </div>
  )
}

/** What ka serve decided at boot, and how often the local model could not answer since then. */
function LocalRouting({ routing }: { routing: Routing }) {
  const { mode, local, detected, fallbacks } = routing
  return (
    <section>
      <h2>Local models</h2>
      <Row title={MODES[mode]} detail="Set in config.yaml or with ka serve --mode." />
      <Row
        title="Local model"
        detail={local ? `${local.model} at ${local.base_url}` : 'None found: vendor models answer.'}
      />
      {detected.map((s) => (
        <Row key={s.base_url} title={`Found ${s.name}`} detail={s.models.join(', ')} />
      ))}
      {Object.entries(fallbacks).map(([job, f]) => (
        <Row
          key={job}
          title={`${JOBS[job] ?? job}: ${f.count} sent to the vendor`}
          detail={f.last_reason}
        />
      ))}
    </section>
  )
}

function Switch({ on, label, onClick }: { on: boolean; label: string; onClick?: () => void }) {
  // without onClick the switch only shows the state: flags are set in config.yaml
  return (
    <button
      role="switch"
      aria-checked={on}
      aria-label={label}
      className="switch"
      aria-disabled={!onClick || undefined}
      aria-describedby={onClick ? undefined : 'flags-note'}
      title={onClick ? undefined : 'Set in config.yaml'}
      onClick={onClick}
    >
      <span />
    </button>
  )
}

function Model({ label, value }: { label: string; value: string }) {
  return (
    <label className="srow wrap">
      <span>{label}</span>
      <select className="pick" disabled title="Set in config.yaml" value={value}>
        <option>{value}</option>
      </select>
    </label>
  )
}

/** One switch that pauses every scheduled task at once. */
function LoopsSwitch({ paused }: { paused: boolean }) {
  const qc = useQueryClient()
  const set = useMutation({
    mutationFn: (p: boolean) => api.setLoopsPaused(p),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.settings }),
  })
  return (
    <section>
      <h2>Loops</h2>
      <div className="srow">
        <div className="stext">
          <span>Pause all loops</span>
          <span>Stops every scheduled task until you switch it back.</span>
        </div>
        <Switch on={paused} label="Pause all loops" onClick={() => set.mutate(!paused)} />
      </div>
      <Link className="morerow" to="/loops">
        <span>Scheduled tasks</span>
        <Icon name="chevron" />
      </Link>
    </section>
  )
}

export function SettingsPage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const { data } = useQuery({ queryKey: keys.settings, queryFn: api.settings })
  const [light, setLight] = useState(getTheme() === 'light')
  const toggle = () => {
    setTheme(light ? 'dark' : 'light')
    setLight(!light)
  }
  const flags = Object.entries(data?.flags ?? {}).filter(([k]) => k in FLAGS) // known features only
  return (
    <div className="col page settings">
      <h1>Settings</h1>
      {/* vendor models are never called in local only */}
      {data?.routing?.mode !== 'local_only' && (
        <section>
          <h2>Models</h2>
          {Object.entries(data?.models ?? {}).map(([role, m]) => (
            <Model key={role} label={ROLES[role] ?? role} value={m.model} />
          ))}
        </section>
      )}
      {data?.routing && data.routing.mode !== 'vendor' && <LocalRouting routing={data.routing} />}
      {data?.flags.google && <GoogleSection />}
      <section>
        <h2>Features</h2>
        <span id="flags-note" className="vh">
          Set in config.yaml
        </span>
        {flags.map(([name, on]) => {
          const [label, desc] = FLAGS[name] ?? [name, '']
          return (
            <div key={name} className="srow">
              <div className="stext">
                <span>{label}</span>
                {desc && <span>{desc}</span>}
              </div>
              <Switch on={on} label={label} />
            </div>
          )
        })}
      </section>
      {data?.flags.loops && <LoopsSwitch paused={data.loops_paused} />}
      <section>
        <h2>Appearance</h2>
        <div className="srow">
          <div className="stext">
            <span>Light mode</span>
            <span>Soft dark grey is the default.</span>
          </div>
          <Switch on={light} label="Light mode" onClick={toggle} />
        </div>
      </section>
      <section>
        <h2>More</h2>
        <Link className="morerow" to="/activity">
          <span>Activity log</span>
          <Icon name="chevron" />
        </Link>
        {data?.flags.intake && (
          <Link className="morerow" to="/onboarding">
            <span>Go through setup again</span>
            <Icon name="chevron" />
          </Link>
        )}
        <button className="morerow" type="button" onClick={() => api.logout().then(() => window.location.assign('/welcome'))}>
          <span>Sign out</span>
          {auth?.username && <span className="who">{auth.username}</span>}
        </button>
      </section>
    </div>
  )
}
