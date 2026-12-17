/** One id per sent message, so the server refuses a repeat instead of running the turn twice.
 *  getRandomValues, not randomUUID: Ka is also opened over plain http on the home network. */
export function newClientId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}
