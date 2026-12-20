import { Button, Row } from '../../core'
import { S } from '../../lib/strings'

export function StepSources() {
  const T = S.onboarding.sources
  return (
    <div className="step">
      <h1>{T.title}</h1>
      <p className="lead">{T.lead}</p>
      <div className="obrows">
        {T.names.map((n) => (
          <Row key={n}>
            <div className="c-grow">
              <div>{n}</div>
              <div className="c-meta">{T.unavailable}</div>
            </div>
            <Button size="sm" disabled>
              {T.connect}
            </Button>
          </Row>
        ))}
      </div>
    </div>
  )
}
