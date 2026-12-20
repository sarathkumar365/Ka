import { useQuery } from '@tanstack/react-query'
import { ButtonLink } from '../../core'
import { api, keys } from '../../lib/api'
import { Entity } from '../chat/Entity'

/** The front door: the same Ka entity as an empty chat, and the two ways in. */
export function WelcomePage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  return (
    <div className="app">
      <header className="bar">
        <div className="row">
          <span className="textbtn wordmark">Ka</span>
        </div>
      </header>
      <main className="screen">
        <div className="welcome col">
          <Entity mode="empty" lights={0} />
          <div className="welcome-copy">
            <h1>Ka</h1>
            <p className="lead">Your data and one agent that knows you.</p>
          </div>
          <div className="welcome-actions">
            {auth?.signup && (
              <ButtonLink kind="primary" to="/signup">
                Create account
              </ButtonLink>
            )}
            <ButtonLink kind={auth?.signup ? 'secondary' : 'primary'} to="/login">
              Sign in
            </ButtonLink>
          </div>
        </div>
      </main>
    </div>
  )
}
