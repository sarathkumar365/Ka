import { useQuery } from '@tanstack/react-query'
import { Card, EmptyState, Loading, Notice, PageHeader, Section, SettingRow, Tile } from '../../core'
import type { IconName } from '../../core'
import { type ActivityRow, api, errorText, keys } from '../../lib/api'
import { S } from '../../lib/strings'
import { groupByDay } from './group'

const time = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', hour12: false })

/** The Tile by kind: a scheduled job, an approval you made, anything else Ka did. */
function tile(kind: ActivityRow['kind']): { icon: IconName; tone: 'grey' | 'sage' } {
  if (kind === 'loop' || kind === 'extraction') return { icon: 'loop', tone: 'grey' }
  if (kind === 'pending') return { icon: 'check', tone: 'sage' }
  return { icon: 'info', tone: 'grey' }
}

export function ActivityPage() {
  const { data = [], isLoading, error } = useQuery({ queryKey: keys.activity, queryFn: api.activity })
  const T = S.activity
  return (
    <div className="col page page-stack">
      <PageHeader title={T.title} sub={T.sub} />
      {isLoading && <Loading label={T.loading} />}
      {error && <Notice tone="error">{errorText(error)}</Notice>}
      {!isLoading && !error && data.length === 0 && <EmptyState icon="list" tone="grey" title={T.emptyTitle} body={T.emptyBody} />}
      {groupByDay(data, new Date()).map((g) => (
        <Section key={g.label} title={g.label}>
          <Card className="c-card-list">
            {g.rows.map((r) => {
              const t = tile(r.kind)
              return (
                <SettingRow
                  key={r.id}
                  title={r.text}
                  detail={time(r.at)}
                  lead={<Tile icon={t.icon} tone={t.tone} size="sm" />}
                />
              )
            })}
          </Card>
        </Section>
      ))}
    </div>
  )
}
