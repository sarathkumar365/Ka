import { Button, Row } from '../../core'

export function StepSources() {
  return (
    <div className="step">
      <h1>Connect your sources</h1>
      <p className="lead">Ka reads from these. It never changes anything in them.</p>
      <div className="obrows">
        {['Bank accounts', 'Email', 'Calendar'].map((n) => (
          <Row key={n}>
            <div className="c-grow">
              <div>{n}</div>
              <div className="c-meta">Not available yet</div>
            </div>
            <Button size="sm" disabled>
              Connect
            </Button>
          </Row>
        ))}
      </div>
    </div>
  )
}
