/** Wordmark: "חנית" + a map pin standing in for the final yod (י) — the pin *is* the "I parked here". */
export function Logo({ size = 38 }: { size?: number }) {
  return (
    <span className="logo" role="img" aria-label="חניתי" style={{ fontSize: size }}>
      <span aria-hidden className="logo-word">חנית</span>
      <svg aria-hidden className="logo-pin" viewBox="0 0 24 32">
        <path d="M12 0C5.4 0 0 5.2 0 11.7 0 20.4 12 32 12 32s12-11.6 12-20.3C24 5.2 18.6 0 12 0z" fill="var(--red)" />
        <circle cx="12" cy="11.5" r="4.4" fill="var(--logo-hole)" />
      </svg>
    </span>
  );
}
