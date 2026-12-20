import { Button, Card, CardActions, CardHead, Icon } from '../../core'
import { S } from '../../lib/strings'

/** A write the model wants to make: a plain Card marked by its lapis Tile, never a border (design). */
export function ApprovalCard({
  summary,
  diff,
  decision,
  onDecide,
}: {
  summary: string
  diff: string
  decision?: 'yes' | 'no'
  onDecide: (approve: boolean) => void
}) {
  // Once decided, the question folds away and one line with an icon says what happened (design).
  // It says Approved, not Saved: the write can still fail, and that failure arrives as a notice.
  if (decision)
    return (
      <div className="decision" data-decision={decision}>
        <Icon name={decision === 'yes' ? 'check' : 'dash'} size={16} />
        <span>{decision === 'yes' ? S.approved(summary) : S.leftAsIs}</span>
      </div>
    )
  return (
    <Card className="approval">
      <CardHead icon="alert" tone="lapis" title={S.approval.title} meta={S.approval.meta} />
      <div className="approval-ask">{summary}</div>
      {diff && <div className="diff">{diff}</div>}
      <CardActions>
        <Button kind="secondary" onClick={() => onDecide(false)}>
          {S.approval.no}
        </Button>
        <Button kind="primary" onClick={() => onDecide(true)}>
          {S.approval.yes}
        </Button>
      </CardActions>
    </Card>
  )
}
