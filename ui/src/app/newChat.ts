import { useNavigate } from 'react-router-dom'

/** New chat, shared by the Sidebar button and the phone top bar so the two cannot drift. */
export function useNewChat() {
  const nav = useNavigate()
  return () => nav('/chat')
}
