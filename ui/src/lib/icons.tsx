import type { ReactNode } from 'react'

/** 20px line icons from the design (Design/extracted/app.html), stroke set by `.ic`. */
const shapes = {
  history: (
    <>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 6v4l2.5 2" />
    </>
  ),
  inbox: (
    <>
      <path d="M3 11l2-6h10l2 6v4H3z" />
      <path d="M3 11h4l1 2h4l1-2h4" />
    </>
  ),
  sliders: (
    <>
      <path d="M3 6h8M15 6h2M3 14h2M9 14h8" />
      <circle cx="13" cy="6" r="2" />
      <circle cx="7" cy="14" r="2" />
    </>
  ),
  plus: <path d="M10 4v12M4 10h12" />,
  close: <path d="M5 5l10 10M15 5L5 15" />,
  chevron: <path d="M8 6l4 4-4 4" />,
  send: <path d="M10 15V5M6 9l4-4 4 4" />,
  paperclip: <path d="M14.5 9.5l-5 5a3 3 0 0 1-4.2-4.2l6-6a2 2 0 0 1 2.8 2.8l-6 6a1 1 0 0 1-1.4-1.4l5-5" />,
  mic: (
    <>
      <rect x="7.5" y="3" width="5" height="9" rx="2.5" />
      <path d="M5 10a5 5 0 0 0 10 0M10 15v2" />
    </>
  ),
  stop: <rect x="6" y="6" width="8" height="8" rx="1.5" />,
  check: <path d="M5 10.5l3.2 3L15 7" />,
  dash: <path d="M5 10h10" />,
  image: (
    <>
      <rect x="3" y="4" width="14" height="12" rx="2" />
      <circle cx="7.5" cy="8.5" r="1.5" />
      <path d="M17 13l-4-4-7 7" />
    </>
  ),
} satisfies Record<string, ReactNode>

export function Icon({ name, size = 20 }: { name: keyof typeof shapes; size?: number }) {
  return (
    <svg className="ic" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
      {shapes[name]}
    </svg>
  )
}
