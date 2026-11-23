export function Metric({ label, value, accent = false }: { label: string; value: string | number; accent?: boolean }) {
  return <div className={`metric${accent ? ' accent' : ''}`}><dt>{label}</dt><dd>{value}</dd></div>
}
