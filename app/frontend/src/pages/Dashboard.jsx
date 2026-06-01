import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { getStats, getOutlets, getDistribution, getMeta } from '../api'
import { Spinner, ErrorCard, KpiCard, SectionTitle, fmtL, fmtLKR, GapBadge } from '../components/ui'

export default function Dashboard() {
  const [stats,   setStats]   = useState(null)
  const [top10,   setTop10]   = useState([])
  const [dist,    setDist]    = useState([])
  const [meta,    setMeta]    = useState(null)
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState('')

  useEffect(()=>{
    Promise.all([getStats(), getOutlets({limit:10}), getDistribution(), getMeta()])
      .then(([s,o,d,m])=>{ setStats(s.data); setTop10(o.data); setDist(d.data); setMeta(m.data) })
      .catch(e=>setError('Cannot connect to API. Is the backend running on port 8000? → '+e.message))
      .finally(()=>setLoading(false))
  },[])

  if(loading) return <Spinner/>
  if(error)   return <ErrorCard msg={error}/>

  return (
    <div className="space-y-8">
      <div>
        <h1 className="font-header text-4xl font-bold text-white tracking-wide">Dashboard</h1>
        <p className="text-gray-500 text-sm mt-1">Outlet latent potential — January 2026 forecast</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Total Outlets"         value={stats?.total_outlets?.toLocaleString()||'—'}/>
        <KpiCard label="Avg Predicted Volume"  value={fmtL(stats?.avg_predicted_volume)}  accent="#00C853"/>
        <KpiCard label="Western Outlets Funded" value={stats?.outlets_with_budget?.toLocaleString()||'—'} accent="#FFB300"/>
        <KpiCard label="Budget Allocated"      value={fmtLKR(stats?.total_budget_allocated)} accent="#1E88E5"/>
      </div>

      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <SectionTitle>Predicted Volume Distribution</SectionTitle>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={dist} barSize={28}>
            <XAxis dataKey="bin_label" tick={{fill:'#607D8B',fontSize:10}}/>
            <YAxis tick={{fill:'#607D8B',fontSize:11}}/>
            <Tooltip contentStyle={{background:'#06101e',border:'1px solid #1E3A5F',borderRadius:8}} itemStyle={{color:'#E8EDF5'}}/>
            <Bar dataKey="count" radius={[4,4,0,0]}>
              {dist.map((_,i)=><Cell key={i} fill="#1E88E5" opacity={0.6+i*0.04}/>)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <SectionTitle>Top 10 Outlets by Predicted Potential</SectionTitle>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-500 text-xs uppercase tracking-wider border-b border-[#1E3A5F]">
                {['Outlet ID','Type','Province','Predicted Vol','Potential Gap'].map(h=>(
                  <th key={h} className="text-left pb-2 pr-4 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {top10.map(o=>(
                <tr key={o.Outlet_ID} className="border-b border-[#1E3A5F]/40 hover:bg-[#06101e] transition-colors">
                  <td className="py-2.5 pr-4">
                    <Link to={`/outlets/${o.Outlet_ID}`} className="text-[#1E88E5] hover:underline font-mono text-xs">{o.Outlet_ID}</Link>
                  </td>
                  <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.Outlet_Type||'—'}</td>
                  <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.province||'—'}</td>
                  <td className="py-2.5 pr-4 text-white font-semibold text-xs">{fmtL(o.Maximum_Monthly_Liters)}</td>
                  <td className="py-2.5 pr-4 text-xs"><GapBadge gap={o.potential_gap}/></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {meta?.model_metrics?.best_model && (
        <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5 max-w-xs">
          <SectionTitle>Model Quality</SectionTitle>
          <div className="space-y-1.5 text-sm">
            <div className="flex justify-between">
              <span className="text-gray-500">Best model</span>
              <span className="text-white font-mono text-xs uppercase">{meta.model_metrics.best_model}</span>
            </div>
            {Object.entries(meta.model_metrics.metrics?.[meta.model_metrics.best_model]||{}).map(([k,v])=>(
              <div key={k} className="flex justify-between">
                <span className="text-gray-500">{k}</span>
                <span className="text-[#1E88E5] font-mono text-xs">{typeof v==='number'?v.toFixed(4):v}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
