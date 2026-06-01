import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PieChart, Pie, Cell, Tooltip, BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Legend } from 'recharts'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import { getBudget, getBudgetSummary } from '../api'
import { Spinner, ErrorCard, KpiCard, SectionTitle, fmtLKR, fmtL, fmtF } from '../components/ui'

const COLORS = ['#1E88E5','#00C853','#FFB300','#FF5252','#AB47BC','#26C6DA']

function markerColor(spend) {
  if(spend>=100000) return '#00C853'
  if(spend>=50000)  return '#FFB300'
  return '#1E88E5'
}

export default function BudgetOptimizer() {
  const [funded,  setFunded]  = useState([])
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState('')

  useEffect(()=>{
    Promise.all([getBudget(), getBudgetSummary()])
      .then(([b,s])=>{ setFunded(b.data); setSummary(s.data) })
      .catch(e=>setError(e.message))
      .finally(()=>setLoading(false))
  },[])

  if(loading) return <Spinner/>
  if(error)   return <ErrorCard msg={error}/>

  const byDist = Object.entries(summary?.by_distributor||{}).map(([name,v])=>({name,value:v.total_spend}))
  const byType = Object.entries(summary?.by_outlet_type||{}).map(([name,v])=>({name,value:v.total_spend}))

  // filter outlets with valid coordinates for the map
  const mappable = funded.filter(o=>o.Latitude&&o.Longitude&&o.Latitude>5&&o.Latitude<10)

  return (
    <div className="space-y-8">
      <h1 className="font-header text-4xl font-bold text-white">Budget Allocation</h1>
      <p className="text-gray-500 text-sm -mt-4">LKR 5,000,000 · Western Province · January 2026</p>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Total Budget"     value="LKR 5,000,000"                           accent="#1E88E5"/>
        <KpiCard label="Total Allocated"  value={fmtLKR(summary?.total_allocated)}        accent="#00C853"/>
        <KpiCard label="Outlets Funded"   value={summary?.outlets_funded?.toLocaleString()||'—'} accent="#FFB300"/>
        <KpiCard label="Underspend"       value={fmtLKR((summary?.total_budget||5000000)-(summary?.total_allocated||0))} accent="#607D8B"/>
      </div>

      {/* MAP */}
      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <SectionTitle>Western Province — Funded Outlets Map</SectionTitle>
        {mappable.length===0 ? (
          <div className="text-gray-500 text-sm py-8 text-center">
            No valid coordinates found for map display.<br/>
            <span className="text-xs">(Outlet coordinates may be outside Sri Lanka bounds — check data/bronze/coordinates.parquet)</span>
          </div>
        ) : (
          <div className="rounded-lg overflow-hidden" style={{height:400}}>
            <MapContainer center={[6.9,79.95]} zoom={10} style={{height:'100%',width:'100%'}}>
              <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; OpenStreetMap'
              />
              {mappable.map(o=>(
                <CircleMarker key={o.Outlet_ID}
                  center={[o.Latitude,o.Longitude]}
                  radius={Math.max(4, Math.min(14, o.Trade_Spend_LKR/200))}
                  pathOptions={{color:markerColor(o.Trade_Spend_LKR),fillColor:markerColor(o.Trade_Spend_LKR),fillOpacity:0.7}}>
                  <Popup>
                    <div className="text-xs">
                      <strong>{o.Outlet_ID}</strong><br/>
                      {o.Outlet_Type} · {o.Outlet_Size}<br/>
                      Budget: {fmtLKR(o.Trade_Spend_LKR)}<br/>
                      Potential: {fmtL(o.Maximum_Monthly_Liters)}
                    </div>
                  </Popup>
                </CircleMarker>
              ))}
            </MapContainer>
          </div>
        )}
        <div className="flex gap-6 mt-3 text-xs text-gray-500">
          <span><span className="inline-block w-3 h-3 rounded-full bg-[#00C853] mr-1"/>≥ LKR 100K</span>
          <span><span className="inline-block w-3 h-3 rounded-full bg-[#FFB300] mr-1"/>LKR 50K–100K</span>
          <span><span className="inline-block w-3 h-3 rounded-full bg-[#1E88E5] mr-1"/>Below LKR 50K</span>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
          <SectionTitle>By Distributor</SectionTitle>
          <ResponsiveContainer width="100%" height={220}>
            <PieChart>
              <Pie data={byDist} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label={({name})=>name}>
                {byDist.map((_,i)=><Cell key={i} fill={COLORS[i%COLORS.length]}/>)}
              </Pie>
              <Tooltip formatter={v=>fmtLKR(v)} contentStyle={{background:'#06101e',border:'1px solid #1E3A5F',borderRadius:8}}/>
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
          <SectionTitle>By Outlet Type</SectionTitle>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={byType} barSize={20}>
              <XAxis dataKey="name" tick={{fill:'#607D8B',fontSize:10}}/>
              <YAxis tick={{fill:'#607D8B',fontSize:10}}/>
              <Tooltip formatter={v=>fmtLKR(v)} contentStyle={{background:'#06101e',border:'1px solid #1E3A5F',borderRadius:8}}/>
              <Bar dataKey="value" radius={[4,4,0,0]}>
                {byType.map((_,i)=><Cell key={i} fill={COLORS[i%COLORS.length]}/>)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Top 20 table */}
      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <SectionTitle>Top 20 Funded Outlets</SectionTitle>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-500 text-xs uppercase tracking-wider border-b border-[#1E3A5F]">
                {['Outlet ID','Type','Distributor','Allocated LKR','Predicted Vol','Inc. Volume'].map(h=>(
                  <th key={h} className="text-left pb-2 pr-4 font-medium whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {funded.slice(0,20).map(o=>(
                <tr key={o.Outlet_ID} className="border-b border-[#1E3A5F]/30 hover:bg-[#06101e] transition-colors">
                  <td className="py-2.5 pr-4">
                    <Link to={`/outlets/${o.Outlet_ID}`} className="text-[#1E88E5] hover:underline font-mono text-xs">{o.Outlet_ID}</Link>
                  </td>
                  <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.Outlet_Type||'—'}</td>
                  <td className="py-2.5 pr-4 text-gray-400 text-xs font-mono">{o.Distributor_ID||'—'}</td>
                  <td className="py-2.5 pr-4 text-[#00C853] font-semibold text-xs">{fmtLKR(o.Trade_Spend_LKR)}</td>
                  <td className="py-2.5 pr-4 text-white text-xs">{fmtL(o.Maximum_Monthly_Liters)}</td>
                  <td className="py-2.5 pr-4 text-[#FFB300] text-xs">{fmtF(o.incremental_volume)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
