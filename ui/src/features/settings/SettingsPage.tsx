import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Button, Card, Notice, PageHeader, Section, SettingRow, Switch } from '../../core'
import { api, errorText, keys, type Routing } from '../../lib/api'
import { S } from '../../lib/strings'
import { getTheme, setTheme } from '../../lib/theme'
import { GoogleSection } from './GoogleSection'

/** What ka serve decided at boot, and how often the local model could not answer since then. */
function LocalRouting({ routing }: { routing: Routing }) {
  const { mode, local, detected, fallbacks } = routing
  const T = S.settings
  return (
    <Section title={T.sections.localModels}>
      <Card className="c-card-list">
        <SettingRow title={T.modes[mode]} detail={T.modeDetail} />
        <SettingRow
          title={T.localModel}
          detail={local ? T.localAt(local.model, local.base_url) : T.noneFound}
        />
        {detected.map((s) => (
          <SettingRow key={s.base_url} title={T.found(s.name)} detail={s.models.join(', ')} />
        ))}
        {Object.entries(fallbacks).map(([job, f]) => (
          <SettingRow key={job} title={T.sentToVendor(T.jobs[job] ?? job, f.count)} detail={f.last_reason} />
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
  const T = S.settings
  return (
    <Section title={T.sections.loops}>
      <Card className="c-card-list">
        <SettingRow
          title={T.pauseAll}
          detail={T.pauseAllDetail}
          action={<Switch on={paused} label={T.pauseAll} onClick={() => set.mutate(!paused)} />}
        />
        <SettingRow title={T.scheduledTasks} to="/loops" />
      </Card>
    </Section>
  )
}

export function SettingsPage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const { data } = useQuery({ queryKey: keys.settings, queryFn: api.settings })
  const [light, setLight] = useState(getTheme() === 'light')
  const [leaving, setLeaving] = useState(false)
  const [signOutError, setSignOutError] = useState<string | null>(null)
  const toggle = () => {
    setTheme(light ? 'dark' : 'light')
    setLight(!light)
  }
  const signOut = () => {
    setLeaving(true)
    setSignOutError(null)
    api.logout().then(
      () => window.location.assign('/welcome'),
      (e) => {
        setLeaving(false)
        setSignOutError(errorText(e))
      },
    )
  }
  const T = S.settings
  const flags = Object.entries(data?.flags ?? {}).filter(([k]) => k in T.flags) // known features only
  return (
    <div className="col page page-stack">
      <PageHeader title={S.nav.settings} />
      {/* vendor models are never called in local only */}
      {data?.routing?.mode !== 'local_only' && Object.keys(data?.models ?? {}).length > 0 && (
        <Section title={T.sections.models}>
          <Card className="c-card-list">
            {Object.entries(data?.models ?? {}).map(([role, m]) => (
              <SettingRow
                key={role}
                title={T.roles[role] ?? role}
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
        <Section title={T.sections.features}>
          <span id="flags-note" className="vh">
            {T.readOnly}
          </span>
          <Card className="c-card-list">
            {flags.map(([name, on]) => {
              const [label, desc] = T.flags[name] ?? [name, '']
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
      <Section title={T.sections.appearance}>
        <Card className="c-card-list">
          <SettingRow
            title={T.lightMode}
            detail={T.lightDetail}
            action={<Switch on={light} label={T.lightMode} onClick={toggle} />}
          />
        </Card>
      </Section>
      <Section title={T.sections.more}>
        <Card className="c-card-list">
          <SettingRow title={T.setupAgain} to="/onboarding" />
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
        {signOutError && <Notice tone="error">{signOutError}</Notice>}
      </Section>
    </div>
  )
}
