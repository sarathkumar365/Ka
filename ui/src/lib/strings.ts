/**
 * Visible text for the chat screen, in one place: components import from here and keep no label
 * maps of their own. Other screens move here as they are touched.
 */

/** How a tool step reads while it runs and once it is done. One entry per tool the server has. */
export const TOOL_LABELS: Record<string, { running: string; done: string }> = {
  web_search: { running: 'Searching the web', done: 'Searched the web' },
  fetch_page: { running: 'Reading a page', done: 'Read a page' },
  files_read: { running: 'Reading a file', done: 'Read a file' },
  files_search: { running: 'Searching a file', done: 'Searched a file' },
  finance_coverage: { running: 'Checking which dates the data covers', done: 'Checked which dates the data covers' },
  finance_import_statement: { running: 'Preparing a statement import', done: 'Prepared a statement import' },
  finance_list_statements: { running: 'Listing statements', done: 'Listed statements' },
  finance_search_transactions: { running: 'Searching transactions', done: 'Searched transactions' },
  finance_sum_transactions: { running: 'Adding up transactions', done: 'Added up transactions' },
  finance_summary: { running: 'Looking at your spending', done: 'Looked at your spending' },
  jobs_find_postings: { running: 'Searching job postings', done: 'Searched job postings' },
  load_toolkit: { running: 'Getting tools ready', done: 'Got tools ready' },
  loops_schedule_task: { running: 'Preparing a scheduled task', done: 'Proposed a scheduled task' },
  movies_discover: { running: 'Finding movies', done: 'Found movies' },
  movies_search: { running: 'Searching movies', done: 'Searched movies' },
  movies_where_to_watch: { running: 'Checking where to watch', done: 'Checked where to watch' },
  profile_get: { running: 'Reading your profile', done: 'Read your profile' },
  profile_propose_change: { running: 'Preparing a change', done: 'Proposed a change' },
  profile_search: { running: 'Searching your records', done: 'Searched your records' },
  profile_search_conversations: { running: 'Searching past chats', done: 'Searched past chats' },
  profile_work_history: { running: 'Reading your jobs', done: 'Read your jobs' },
  propose_memory: { running: 'Preparing a memory', done: 'Suggested a memory' },
  read_memory: { running: 'Reading a memory', done: 'Read a memory' },
  remember: { running: 'Saving a memory', done: 'Saved a memory' },
  // names from before the toolkit prefixes, still in older saved chats
  search_transactions: { running: 'Searching transactions', done: 'Searched transactions' },
  sum_transactions: { running: 'Adding up transactions', done: 'Added up transactions' },
  list_statements: { running: 'Listing statements', done: 'Listed statements' },
  import_statement: { running: 'Preparing a statement import', done: 'Prepared a statement import' },
  search_conversations: { running: 'Searching past chats', done: 'Searched past chats' },
  get_jobs: { running: 'Reading your jobs', done: 'Read your jobs' },
  get_profile: { running: 'Reading your profile', done: 'Read your profile' },
  propose_change: { running: 'Preparing a change', done: 'Proposed a change' },
}

export const toolRunning = (name: string) => TOOL_LABELS[name]?.running ?? 'Working'
export const toolDone = (name: string) => TOOL_LABELS[name]?.done ?? `Used ${name}`

export const S = {
  thinking: 'Thinking',
  loading: 'Loading',
  rows: (n: number) => `${n} row${n === 1 ? '' : 's'}`,
  steps: (n: number) => `${n} steps`,
  showSteps: 'Show steps',
  composer: {
    empty: 'Ask Ka anything',
    reply: 'Reply or ask something else',
    waiting: 'Answer yes or no above', // the box cannot send until then
    listening: (clock: string) => `Listening ${clock}`,
    transcribing: 'Transcribing',
  },
  copy: { reply: 'Copy reply', code: 'Copy code', copied: 'Copied' },
  replying: 'Ka is replying',
  editMessage: 'Edit message',
  editing: 'Editing message',
  cancelEdit: 'Cancel edit',
  messageKa: 'Message Ka',
  attach: 'Attach files',
  attached: 'Attached files',
  send: 'Send',
  ka: 'Ka',
  headline: 'Hello world',
  pastedFile: 'Pasted text.txt',
  approvalGone: 'That approval is no longer open.',
  approved: (summary: string) => `Approved. ${summary}`,
  leftAsIs: 'Left as it was.',
  feedback: {
    good: 'Good reply',
    bad: 'Bad reply',
    addNote: 'Add a note',
    editNote: 'Edit note',
    note: 'Note',
    sendNote: 'Send note',
    saveFailed: 'Could not save that.',
  },
  picker: {
    close: 'Close model picker',
    title: 'Model',
    vision: 'Takes images',
    thinking: 'Thinking',
  },
  nav: {
    openMenu: 'Open menu',
    close: 'Close menu',
    newChat: 'New chat',
    pending: 'Pending',
    pendingWaiting: (n: number) => `Pending, ${n} waiting`,
    loops: 'Loops',
    activity: 'Activity',
    settings: 'Settings',
    thisWeek: 'This week',
    earlier: 'Earlier',
  },
} as const
