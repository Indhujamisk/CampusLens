import React from 'react'

export function CampusLensLogo({ size = 30 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="CampusLens logo"
      className="shrink-0"
    >
      <rect width="36" height="36" rx="10" fill="#1B365D" />
      <circle cx="16.2" cy="16.2" r="7.2" stroke="#FFFFFF" strokeWidth="2.4" />
      <circle cx="16.2" cy="16.2" r="2.8" fill="#93C5FD" />
      <path
        d="M21.8 21.8L27 27"
        stroke="#FFFFFF"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M11 10.5H13.5"
        stroke="#93C5FD"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  )
}
