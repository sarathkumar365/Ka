import type { OnboardingStatus } from '../../lib/api'
import { S } from '../../lib/strings'

/** The empty chat's one line once setup is done (owner, 17 Dec). */
export const HEADLINE = S.headline

/** What the empty chat home shows. Unknown status (loading, failed) stays neutral so nothing flashes. */
export function emptyState(status: OnboardingStatus | undefined): 'setup' | 'ask' {
  return status?.needed ? 'setup' : 'ask'
}
