interface BridgeMarkProps {
  className?: string;
}

/** Original amber bridge (setu) SVG mark for NiyamSetu. */
export function BridgeMark({ className = "h-7 w-7" }: BridgeMarkProps) {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <rect
        x="1"
        y="1"
        width="34"
        height="34"
        rx="9"
        fill="#1D1510"
        stroke="rgba(240, 162, 76, 0.42)"
        strokeWidth="1.2"
      />
      <path
        d="M6.5 23.5C10.5 14 25.5 14 29.5 23.5"
        stroke="#F0A24C"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M5.5 23.5H30.5"
        stroke="#F0A24C"
        strokeOpacity="0.55"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      <path d="M13 18.8V23.5M18 16.2V23.5M23 18.8V23.5" stroke="#F0A24C" strokeOpacity="0.65" strokeWidth="1.2" />
      <circle cx="18" cy="11.5" r="2" fill="#F0A24C" />
    </svg>
  );
}
