import { useQuery } from '@tanstack/react-query'
import { ButtonLink } from '../../core'
import { api, keys } from '../../lib/api'
import { S } from '../../lib/strings'
import { Entity } from '../chat/Entity'

/** The front door: the same Ka entity as an empty chat, and the two ways in. */
export function WelcomePage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const T = S.auth
  return (
    <div className="app">
      <header className="bar">
        <div className="row">
          <span className="textbtn wordmark">{T.wordmark}</span>
        </div>
      </header>
      <main className="screen">
        <div className="welcome col">
          <Entity mode="empty" lights={0} />
          <div className="welcome-copy">
            <h1>{T.wordmark}</h1>
            <p className="lead">{T.welcome.lead}</p>
          </div>
          <div className="welcome-actions">
            {auth?.signup && (
              <ButtonLink kind="primary" to="/signup">
                {T.welcome.create}
              </ButtonLink>
            )}
            <ButtonLink kind={auth?.signup ? 'secondary' : 'primary'} to="/login">
              {T.welcome.signIn}
            </ButtonLink>
          </div>
        </div>
      </main>
    </div>
  )
}
