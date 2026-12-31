/** Line icons on a grid of 24 by 24, drawn for Asthra. They take the colour of the text around them. */
const PATHS = {
  alert: 'M12 4 2.8 19.5h18.4zM12 10v4M12 16.8v.1',
  artifact: 'M4 5h16v14H4zM4 9.5h16M7 7.3v-.1M10 7.3v-.1',
  bench: 'M9 4h6M10 4v5.5L5 18a1.5 1.5 0 0 0 1.3 2.2h11.4A1.5 1.5 0 0 0 19 18l-5-8.5V4M7.5 15h9',
  bolt: 'M13 3 5 13.5h6L10 21l8.5-11h-6z',
  bulb: 'M9.5 18.5h5M10.5 21h3M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0 0 12 3z',
  chat: 'M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z',
  check: 'M5 12.5 9.5 17 19 7.5',
  clip: 'm20 11-8 8a5 5 0 0 1-7-7l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7L10 16.5a1.7 1.7 0 0 1-2.4-2.4L15 7',
  close: 'm6 6 12 12M18 6 6 18',
  code: 'm5 7 5 5-5 5M12.5 18H19',
  compare: 'M4 5h7v14H4zM13 5h7v14h-7z',
  copy: 'M9 9h11v11H9zM5.5 15H4V4h11v1.5',
  depth: 'm12 4 8.5 4.5L12 13 3.5 8.5zM3.5 12.5 12 17l8.5-4.5M3.5 16.2 12 20.7l8.5-4.5',
  detect: 'M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M12 8.8a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 0 0 0-6.4',
  dice: 'M5 4h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zM8.5 8.5v.1M15.5 8.5v.1M12 12v.1M8.5 15.5v.1M15.5 15.5v.1',
  down: 'm7 10 5 5 5-5',
  download: 'M12 4v11M7 11l5 5 5-5M5 20h14',
  draw: 'M4 20c3.6.4 6-.7 6.3-3.2a2.7 2.7 0 0 0-4.6-2.1C4 16.3 5 18.4 4 20zM8.7 13.8 17.3 4.8a2 2 0 0 1 2.9 2.8l-9.7 8',
  edit: 'm4 20 1-4.5L16 4.5a2.1 2.1 0 0 1 3 3L8.5 19zM14 6.5l3 3',
  file: 'M14 3H7a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V7zM14 3v4h4',
  film: 'M4 5h16v14H4zM8 5v14M16 5v14M4 9.7h4M4 14.3h4M16 9.7h4M16 14.3h4',
  folder: 'M3 7a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z',
  history: 'M4.5 12a7.5 7.5 0 1 0 2.2-5.3L4 9.5M4 4.5v5h5M12 8v4.2l3 1.8',
  image: 'M4 5h16v14H4zM8.5 8.5a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4M4.5 18l5-5 3.5 3.5 2.5-2.5 4 4',
  menu: 'M4 7h16M4 12h16M4 17h16',
  mic: 'M12 3.5a2.7 2.7 0 0 1 2.7 2.7v5.3a2.7 2.7 0 0 1-5.4 0V6.2A2.7 2.7 0 0 1 12 3.5zM6.3 11.5a5.7 5.7 0 0 0 11.4 0M12 17.2v3.3M9 20.5h6',
  moon: 'M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  outline: 'M8 5c2.6-1.8 4.6.7 7.2 0s5 1 4.4 4.3-2 3-1.5 5.8-3 4.6-5.3 3-4.3.7-6.7-1.2-1.6-4-.5-6.2S5.3 7 8 5z',
  pause: 'M8.5 6v12M15.5 6v12',
  play: 'M8 5.5v13l10.5-6.5z',
  plus: 'M12 5v14M5 12h14',
  refresh: 'M19.5 12a7.5 7.5 0 1 1-2.2-5.3L20 9.5M20 4.5v5h-5',
  review: 'M4 6h16M4 11h16M4 16h6M13.5 16.5l2.5 2.5 4.5-5',
  right: 'm10 7 5 5-5 5',
  search: 'M11 4.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13M16 16l4 4',
  send: 'M12 19V5M6 11l6-6 6 6',
  settings: 'M10 5.4 10.3 3h3.4l.3 2.4 1.2.5 2-1.5 2.4 2.4-1.5 2 .5 1.2 2.4.3v3.4l-2.4.3-.5 1.2 1.5 2-2.4 2.4-2-1.5-1.2.5-.3 2.4h-3.4l-.3-2.4-1.2-.5-2 1.5-2.4-2.4 1.5-2-.5-1.2-2.4-.3v-3.4l2.4-.3.5-1.2-1.5-2 2.4-2.4 2 1.5zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6',
  stop: 'M7 7h10v10H7z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4',
  table: 'M4 5h16v14H4zM4 10h16M4 14.5h16M10 5v14',
  text: 'M14 3H7a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1V7zM14 3v4h4M9 12h6M9 16h6',
  tool: 'M20.5 7.5a4.8 4.8 0 0 1-6.4 5.2L7.6 19.2a2 2 0 0 1-2.8-2.8l6.5-6.5a4.8 4.8 0 0 1 5.2-6.4L13.8 6.2l.6 3.4 3.4.6z',
  tune: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5a2 2 0 1 0 0 4 2 2 0 0 0 0-4M9 15a2 2 0 1 0 0 4 2 2 0 0 0 0-4',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5',
}

export type IconName = keyof typeof PATHS

/** Only a picture: the button or text it belongs to has to say what it means. */
export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg className={`icon icon-${name}`} width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}

/** The arrow of assets/logo.svg. Here it has the colour that was chosen. */
export const LOGO = 'M64 24 98 104 64 82 30 104z'

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg className="logo" width={size} height={size} viewBox="0 0 128 128" aria-hidden="true">
      <rect x="1.5" y="1.5" width="125" height="125" rx="29" />
      <path d={LOGO} />
    </svg>
  )
}
