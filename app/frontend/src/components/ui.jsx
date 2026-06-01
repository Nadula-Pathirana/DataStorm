// Shared UI primitives
export function Spinner() {
  return (
    <div className="flex items-center justify-center py-16">
      <div className="w-8 h-8 border-2 border-[#1E88E5] border-t-transparent rounded-full animate-spin"/>
    </div>
  )
}
export function ErrorCard({ msg }) {
  return <div className="bg-red-900/30 border border-red-500/40 rounded-lg p-4 text-red-300 text-sm">⚠ {msg||'Something went wrong.'}</div>
}
export function KpiCard({ label, value, sub, accent='#1E88E5' }) {
  return (
    <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5 flex flex-col gap-1">
      <div className="text-xs text-gray-500 uppercase tracking-wider">{label}</div>
      <div className="font-header text-3xl font-bold" style={{color:accent}}>{value}</div>
      {sub && <div className="text-xs text-gray-500">{sub}</div>}
    </div>
  )
}
export function SectionTitle({ children }) {
  return <h2 className="font-header text-xl font-semibold text-white tracking-wide mb-3">{children}</h2>
}
export const fmtL   = v => v==null?'—':`${(+v).toFixed(1)} L`
export const fmtLKR = v => v==null?'—':`LKR ${(+v).toLocaleString()}`
export const fmtNum = v => v==null?'—':(+v).toLocaleString()
export const fmtF   = (v,d=4) => v==null?'—':(+v).toFixed(d)
export function GapBadge({ gap }) {
  const g=+gap||0
  const color=g>10?'#00C853':g>3?'#FFB300':'#607D8B'
  return <span style={{color}} className="font-semibold">{fmtL(g)}</span>
}
