import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { getOutlet } from '../api'
import { Spinner, ErrorCard, SectionTitle, fmtL, fmtLKR, fmtF } from '../components/ui'
import XAIPanel from '../components/XAIPanel'

function StatCard({label,value,accent='#1E88E5'}) {
  return (
    <div className="bg-[#06101e] border border-[#1E3A5F] rounded-xl p-4 text-center">
      <div className="text-xs text-gray-500 mb-1">{label}</div>
      <div className="font-header text-2xl font-bold" style={{color:accent}}>{value}</div>
    </div>
  )
}

export default function OutletDetail() {
  const {id}                   = useParams()
  const [outlet,  setOutlet]   = useState(null)
  const [loading, setLoading]  = useState(true)
  const [error,   setError]    = useState('')

  useEffect(()=>{
    setLoading(true)
    getOutlet(id)
      .then(r=>setOutlet(r.data))
      .catch(e=>setError(e.response?.status===404?'Outlet not found.':e.message))
      .finally(()=>setLoading(false))
  },[id])

  if(loading) return <Spinner/>
  if(error)   return <div className="space-y-4"><Link to="/outlets" className="text-[#1E88E5] text-sm hover:underline">← Back</Link><ErrorCard msg={error}/></div>
  if(!outlet) return null

  const predVol  = +(outlet.Maximum_Monthly_Liters||0)
  const potScore = +(outlet.potential_score||0)
  const spend    = +(outlet.Trade_Spend_LKR||0)

  const chartData = [
    {name:'Spatial Score',     value:potScore, fill:'#00C853'},
    {name:'Predicted Volume',  value:predVol,  fill:'#1E88E5'},
  ]

  const spatialFields = [
    {key:'spatial_potential_score', label:'Spatial Potential'},
    {key:'poi_influence_total',     label:'POI Influence'},
    {key:'comp_1km',                label:'Competitors (1km)'},
    {key:'competition_pressure',    label:'Competition Pressure'},
    {key:'comp_500m',               label:'Competitors (500m)'},
    {key:'comp_250m',               label:'Competitors (250m)'},
  ]

  return (
    <div className="space-y-6 max-w-4xl">
      <Link to="/outlets" className="text-[#1E88E5] text-sm hover:underline">← Outlet Explorer</Link>

      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <div className="flex items-start justify-between">
          <div>
            <div className="font-mono text-xs text-gray-500 mb-1">{outlet.Distributor_ID} · {outlet.province}</div>
            <div className="font-header text-3xl font-bold text-white">{outlet.Outlet_ID}</div>
            <div className="text-gray-400 text-sm mt-1">{outlet.Outlet_Type||'—'} · {outlet.Outlet_Size||'—'} · {outlet.Cooler_Count??'—'} coolers</div>
          </div>
        </div>
      </div>

      <div>
        <SectionTitle>Sales Performance</SectionTitle>
        <div className="grid grid-cols-2 gap-4 mb-5">
          <StatCard label="Predicted Max Volume (Jan 2026)" value={fmtL(predVol)} accent="#1E88E5"/>
          <StatCard label="Spatial Potential Score"         value={fmtF(potScore)} accent="#00C853"/>
        </div>
        <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
          <div className="text-xs text-gray-500 mb-3">Spatial Score vs Predicted Volume</div>
          <ResponsiveContainer width="100%" height={140}>
            <BarChart data={chartData} barSize={48} layout="vertical">
              <XAxis type="number" tick={{fill:'#607D8B',fontSize:11}}/>
              <YAxis type="category" dataKey="name" tick={{fill:'#9CA3AF',fontSize:11}} width={130}/>
              <Tooltip contentStyle={{background:'#06101e',border:'1px solid #1E3A5F',borderRadius:8}} itemStyle={{color:'#E8EDF5'}}/>
              <Bar dataKey="value" radius={[0,4,4,0]}>
                {chartData.map((d,i)=><Cell key={i} fill={d.fill}/>)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div>
        <SectionTitle>Spatial Signals</SectionTitle>
        <div className="grid grid-cols-3 gap-3">
          {spatialFields.map(f=>{
            const v=outlet[f.key]
            if(v==null) return null
            return (
              <div key={f.key} className="bg-[#0d1e35] border border-[#1E3A5F] rounded-lg p-3">
                <div className="text-xs text-gray-500 mb-1">{f.label}</div>
                <div className="text-white font-semibold text-sm">{fmtF(v)}</div>
              </div>
            )
          })}
        </div>
      </div>

      <div className={`rounded-xl p-4 border ${spend>0?'bg-green-900/20 border-green-500/30':'bg-[#0d1e35] border-[#1E3A5F]'}`}>
        {spend>0
          ? <span className="text-green-400 font-semibold">✓ {fmtLKR(spend)} allocated for January 2026 promotion</span>
          : <span className="text-gray-500 text-sm">Not included in the Western Province promotional budget.</span>}
      </div>

      <div>
        <SectionTitle>AI Business Explanation</SectionTitle>
        <XAIPanel outletId={outlet.Outlet_ID}/>
      </div>
    </div>
  )
}
