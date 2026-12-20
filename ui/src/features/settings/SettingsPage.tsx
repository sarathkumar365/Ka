import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Button, Card, PageHeader, Section, SettingRow, Switch } from '../../core'
import { api, keys, type Routing } from '../../lib/api'
import { S } from '../../lib/strings'
import { getTheme, setTheme } from '../../lib/theme'
import { GoogleSection } from './GoogleSection'

/** Feature flags in the design's words. Only these are shown. */
const FLAGS: Record<string, [string, string]> = {
  google: ['Google Drive and Sheets', 'Pick up statements from Drive and keep a Sheet copy.'],
  web_search: ['Web search', 'Ka can search the web and read pages.'],
  movies: ['Movies', 'Taste, new releases and where to watch in Canada.'],
  tracing: ['Tracing', 'Every chat recorded in your local Langfuse.'],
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

/** What ka serve decided at boot, and how often the local model could not answer since then. */
function LocalRouting({ routing }: { routing: Routing }) {
  const { mode, local, detected, fallbacks } = routing
  return (
    <Section title="Local models">
      <Card className="c-card-list">
        <SettingRow title={MODES[mode]} detail="Set in config.yaml or with ka serve --mode." />
        <SettingRow
          title="Local model"
          detail={local ? `${local.model} at ${local.base_url}` : 'None found: vendor models answer.'}
        />
        {detected.map((s) => (
          <SettingRow key={s.base_url} title={`Found ${s.name}`} detail={s.models.join(', ')} />
        ))}
        {Object.entries(fallbacks).map(([job, f]) => (
          <SettingRow key={job} title={`${JOBS[job] ?? job}: ${f.count} sent to the vendor`} detail={f.last_reason} />
        ))}
      </Card>
    </Section>
  )
}

/** One switch that pauses every scheduled task at once. */
function LoopsSection({ paused }: { paused: boolean }) {
  const qc = useQueryClient()
  const set = useMutation({
    mutationFn: (p: boolean) => api.setLoopsPaused(p),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.settings }),
  })
  return (
    <Section title="Loops">
      <Card className="c-card-list">
        <SettingRow
          title="Pause all loops"
          detail="Stops every scheduled task until you switch it back."
          action={<Switch on={paused} label="Pause all loops" onClick={() => set.mutate(!paused)} />}
        />
        <SettingRow title="Scheduled tasks" to="/loops" />
      </Card>
    </Section>
  )
}

export function SettingsPage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const { data } = useQuery({ queryKey: keys.settings, queryFn: api.settings })
  const [light, setLight] = useState(getTheme() === 'light')
  const [leaving, setLeaving] = useState(false)
  const toggle = () => {
    setTheme(light ? 'dark' : 'light')
    setLight(!light)
  }
  const signOut = () => {
    setLeaving(true)
    api.logout().then(
      () => window.location.assign('/welcome'),
      () => setLeaving(false),
    )
  }
  const T = S.settings
  const flags = Object.entries(data?.flags ?? {}).filter(([k]) => k in FLAGS) // known features only
  return (
    <div className="col page page-stack">
      <PageHeader title="Settings" />
      {/* vendor models are never called in local only */}
      {data?.routing?.mode !== 'local_only' && Object.keys(data?.models ?? {}).length > 0 && (
        <Section title="Models">
          <Card className="c-card-list">
            {Object.entries(data?.models ?? {}).map(([role, m]) => (
              <SettingRow
                key={role}
                title={ROLES[role] ?? role}
                action={
                  <span className="setvalue c-meta" title={T.readOnly}>
                    {m.model}
                  </span>
                }
              />
            ))}
          </Card>
        </Section>
      )}
      {data?.routing && data.routing.mode !== 'vendor' && <LocalRouting routing={data.routing} />}
      {data?.flags.google && <GoogleSection />}
      {flags.length > 0 && (
        <Section title="Features">
          <span id="flags-note" className="vh">
            {T.readOnly}
          </span>
          <Card className="c-card-list">
            {flags.map(([name, on]) => {
              const [label, desc] = FLAGS[name] ?? [name, '']
              return (
                <SettingRow
                  key={name}
                  title={label}
                  detail={desc}
                  action={<Switch on={on} label={label} describedBy="flags-note" title={T.readOnly} />}
                />
              )
            })}
          </Card>
        </Section>
      )}
      {data && <LoopsSection paused={data.loops_paused} />}
      <Section title="Appearance">
        <Card className="c-card-list">
          <SettingRow
            title="Light mode"
            detail="Soft dark grey is the default."
            action={<Switch on={light} label="Light mode" onClick={toggle} />}
          />
        </Card>
      </Section>
      <Section title="More">
        <Card className="c-card-list">
          <SettingRow title="Go through setup again" to="/onboarding" />
          <SettingRow
            title={T.account}
            detail={auth?.username}
            action={
              <Button size="sm" busy={leaving} busyLabel={T.signOut.busy} onClick={signOut}>
                {T.signOut.label}
              </Button>
            }
          />
        </Card>
      </Section>
    </div>
  )
}
