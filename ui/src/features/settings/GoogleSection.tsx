import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useEffect, useState } from 'react'
import { Button, Card, CardActions, Field, Input, Notice, Section, SettingRow } from '../../core'
import { api, errorText, keys } from '../../lib/api'
import { S } from '../../lib/strings'

const when = (at?: string) => (at ? new Date(at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : 'Not yet')

/** "Connected accounts" in the design: one row per account or job, status under the name, action on the right. */
export function GoogleSection() {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: keys.google, queryFn: api.googleStatus, retry: false })
  const { data: settings } = useQuery({ queryKey: keys.settings, queryFn: api.settings })
  const [msg, setMsg] = useState<{ text: string; error: boolean } | null>(null)
  const [folder, setFolder] = useState('')
  const [sheetId, setSheetId] = useState('')
  const saved = settings?.google
  useEffect(() => {
    setFolder(saved?.drive_folder_id ?? '')
    setSheetId(saved?.sheet_id ?? '')
  }, [saved?.drive_folder_id, saved?.sheet_id])
  const save = useMutation({
    mutationFn: () => api.googleSave({ drive_folder_id: folder.trim() || null, sheet_id: sheetId.trim() || null }),
    onSuccess: () => {
      setMsg({ text: 'Saved', error: false })
      qc.invalidateQueries({ queryKey: keys.settings })
    },
    onError: (e: Error) => setMsg({ text: errorText(e), error: true }),
  })
  const changed = folder.trim() !== (saved?.drive_folder_id ?? '') || sheetId.trim() !== (saved?.sheet_id ?? '')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate()
  }
  const refresh = () => {
    qc.invalidateQueries({ queryKey: keys.google })
    qc.invalidateQueries({ queryKey: keys.pending })
  }
  const run = useMutation({
    mutationFn: (what: 'sync' | 'push' | 'disconnect') =>
      what === 'sync' ? api.googleSync() : what === 'push' ? api.googlePush() : api.googleDisconnect(),
    onSuccess: (r, what) => {
      if (what === 'sync' && r && 'new' in r) setMsg({ text: `${r.new} new statement(s) in Pending`, error: false })
      else setMsg(null)
      refresh()
    },
    onError: (e: Error) => {
      setMsg({ text: errorText(e), error: true })
      refresh()
    },
  })
  if (!data) return null // flag off or not configured
  const login = () => window.location.assign('/api/google/login')
  const drive = data.drive_sync
  const sheet = data.sheet
  const T = S.settings.google
  const doing = (what: 'sync' | 'push' | 'disconnect') => run.isPending && run.variables === what
  // only a lost sign-in needs Reconnect; offline or a missing Sheet keep the sign-in (flows/google.md)
  const failed = [drive?.error, sheet?.error].some((e) => e && /reconnect/i.test(e))
  return (
    <Section title="Connected accounts">
      <Card className="c-card-list">
        <SettingRow
          title="Google"
          detail={data.connected ? (data.email ?? 'Connected') : 'Not connected'}
          action={
            !data.connected ? (
              <Button size="sm" onClick={login}>
                {T.connect}
              </Button>
            ) : failed ? (
              <Button size="sm" kind="primary" onClick={login}>
                {T.reconnect}
              </Button>
            ) : (
              <Button
                size="sm"
                busy={doing('disconnect')}
                busyLabel={T.disconnect.busy}
                disabled={run.isPending}
                onClick={() => run.mutate('disconnect')}
              >
                {T.disconnect.label}
              </Button>
            )
          }
        />
        {data.connected && (
          <>
            <SettingRow
              title="Drive statements"
              detail={
                <>
                  <div>{drive?.error ? `Failed: ${drive.error}` : `Checked ${when(drive?.at)}`}</div>
                  {(drive?.skipped ?? []).map((s) => (
                    <div key={s}>Skipped: {s}</div>
                  ))}
                </>
              }
              action={
                <Button size="sm" busy={doing('sync')} busyLabel={T.sync.busy} disabled={run.isPending} onClick={() => run.mutate('sync')}>
                  {T.sync.label}
                </Button>
              }
            />
            <SettingRow
              title="Sheet copy"
              detail={sheet?.error ? `Failed: ${sheet.error}` : `Copied ${when(sheet?.at)}`}
              action={
                <Button size="sm" busy={doing('push')} busyLabel={T.push.busy} disabled={run.isPending} onClick={() => run.mutate('push')}>
                  {T.push.label}
                </Button>
              }
            />
          </>
        )}
      </Card>
      {data.connected && (
        // each account's own folder and Sheet: never shared, never taken from config.yaml
        <Card as="form" onSubmit={submit}>
          <Field label="Statements folder ID (from the Drive folder's address)">
            <Input value={folder} onChange={(e) => setFolder(e.target.value)} autoCapitalize="none" autoCorrect="off" spellCheck={false} />
          </Field>
          <Field label="Sheet ID (from the Sheet's address)">
            <Input value={sheetId} onChange={(e) => setSheetId(e.target.value)} autoCapitalize="none" autoCorrect="off" spellCheck={false} />
          </Field>
          <CardActions>
            <Button type="submit" size="sm" busy={save.isPending} busyLabel={T.save.busy} disabled={!changed}>
              {T.save.label}
            </Button>
          </CardActions>
        </Card>
      )}
      {msg && <Notice tone={msg.error ? 'error' : 'info'}>{msg.text}</Notice>}
    </Section>
  )
}
