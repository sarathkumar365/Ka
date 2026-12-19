import {
  ArrowUp,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  FileText,
  History,
  Image,
  Inbox,
  type LucideIcon,
  MessageSquare,
  Mic,
  Minus,
  Paperclip,
  Pencil,
  Plus,
  SlidersHorizontal,
  Square,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react'

/** Lucide line icons; the stroke colour comes from `.ic` (currentColor). */
const icons = {
  history: History,
  inbox: Inbox,
  sliders: SlidersHorizontal,
  plus: Plus,
  close: X,
  chevron: ChevronRight,
  chevronDown: ChevronDown,
  send: ArrowUp,
  paperclip: Paperclip,
  mic: Mic,
  stop: Square,
  check: Check,
  dash: Minus,
  image: Image,
  thumbsUp: ThumbsUp,
  thumbsDown: ThumbsDown,
  note: MessageSquare,
  copy: Copy,
  edit: Pencil,
  file: FileText,
} satisfies Record<string, LucideIcon>

export type IconName = keyof typeof icons
export const ICON_NAMES = Object.keys(icons) as IconName[]

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const Glyph = icons[name]
  return <Glyph className="ic" size={size} strokeWidth={1.5} aria-hidden="true" />
}
