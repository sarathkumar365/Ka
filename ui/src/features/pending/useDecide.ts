import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, errorText, keys } from '../../lib/api'
import type { Decided } from './PendingPage'

/**
 * The one approve/reject call every pending card makes. `busy` names the pressed side so its
 * button shows the verb; the list always refetches, the activity feed only after a decision.
 */
export function useDecide(
  id: number,
  onDone: Decided,
  selected?: string[],
): { decide: (approve: boolean) => void; busy: 'yes' | 'no' | null; error: string | null } {
  const qc = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const act = useMutation({
    mutationFn: (approve: boolean) => (approve ? api.approvePending(id, selected) : api.rejectPending(id)),
    onMutate: () => setError(null),
    onSuccess: (_, approve) => {
      onDone(approve ? 'yes' : 'no')
      qc.invalidateQueries({ queryKey: keys.pending })
      qc.invalidateQueries({ queryKey: keys.activity })
    },
    onError: (e: Error) => {
      setError(errorText(e))
      qc.invalidateQueries({ queryKey: keys.pending })
    },
  })
  const busy: 'yes' | 'no' | null = act.isPending ? (act.variables ? 'yes' : 'no') : null
  return { decide: act.mutate, busy, error }
}
