import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getOutlets, getMeta } from '../api'
import { Spinner, ErrorCard, SectionTitle, fmtL, fmtLKR, GapBadge } from '../components/ui'

export default function OutletExplorer() {
  const [outlets,  setOutlets]  = useState([])
  const [meta,     setMeta]     = useState(null)
  const [loading,  setLoading]  = useState(true)
  const [error,    setError]    = useState('')
  const [offset,   setOffset]   = useState(0)
  const [filters,  setFilters]  = useState({province:'',distributor:'',outlet_type:'',min_potential:'',has_budget:false})
  const PAGE = 50

  function fetch(f=filters, off=0) {
    setLoading(true)
    const p={limit:PAGE,offset:off}
    if(f.province)      p.province     =f.province
    if(f.distributor)   p.distributor  =f.distributor
    if(f.outlet_type)   p.outlet_type  =f.outlet_type
    if(f.min_potential) p.min_potential=f.min_potential
    if(f.has_budget)    p.has_budget   =true
    getOutlets(p).then(r=>{setOutlets(r.data);setOffset(off)}).catch(e=>setError(e.message)).finally(()=>setLoading(false))
  }

  useEffect(()=>{ getMeta().then(r=>setMeta(r.data)).catch(()=>{}); fetch() },[])

  const Sel=({k,label,opts})=>(
    <div className="flex flex-col gap-1">
      <label className="text-xs text-gray-500">{label}</label>
      <select className="bg-[#06101e] border border-[#1E3A5F] text-white text-sm rounded-lg px-3 py-2"
        value={filters[k]} onChange={e=>setFilters(p=>({...p,[k]:e.target.value}))}>
        <option value="">All</option>
        {opts?.map(o=><option key={o} value={o}>{o}</option>)}
      </select>
    </div>
  )

  return (
    <div className="space-y-6">
      <h1 className="font-header text-4xl font-bold text-white">Outlet Explorer</h1>
      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 items-end">
          <Sel k="province"    label="Province"    opts={meta?.provinces}/>
          <Sel k="distributor" label="Distributor" opts={meta?.distributors}/>
          <Sel k="outlet_type" label="Type"        opts={meta?.outlet_types}/>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-gray-500">Min Potential (L)</label>
            <input type="number" min="0" placeholder="e.g. 10"
              className="bg-[#06101e] border border-[#1E3A5F] text-white text-sm rounded-lg px-3 py-2"
              value={filters.min_potential} onChange={e=>setFilters(p=>({...p,min_potential:e.target.value}))}/>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-gray-500">Has Budget</label>
            <label className="flex items-center gap-2 cursor-pointer mt-1">
              <input type="checkbox" checked={filters.has_budget}
                onChange={e=>setFilters(p=>({...p,has_budget:e.target.checked}))}
                className="accent-[#1E88E5] w-4 h-4"/>
              <span className="text-sm text-gray-300">Western funded</span>
            </label>
          </div>
        </div>
        <div className="flex gap-3 mt-4">
          <button onClick={()=>fetch(filters,0)} className="px-5 py-2 bg-[#1E88E5] hover:bg-[#1565C0] text-white text-sm font-semibold rounded-lg transition-colors">Apply</button>
          <button onClick={()=>{const f={province:'',distributor:'',outlet_type:'',min_potential:'',has_budget:false};setFilters(f);fetch(f,0)}}
            className="px-5 py-2 border border-[#1E3A5F] text-gray-400 hover:text-white text-sm rounded-lg transition-colors">Reset</button>
        </div>
      </div>

      {error && <ErrorCard msg={error}/>}

      <div className="bg-[#0d1e35] border border-[#1E3A5F] rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <SectionTitle>Results</SectionTitle>
          <span className="text-xs text-gray-500">{outlets.length} shown</span>
        </div>
        {loading ? <Spinner/> : outlets.length===0 ? (
          <p className="text-gray-500 text-sm py-8 text-center">No outlets found.</p>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-gray-500 text-xs uppercase tracking-wider border-b border-[#1E3A5F]">
                    {['Outlet ID','Type','Size','Province','Distributor','Predicted Vol','Budget','Gap'].map(h=>(
                      <th key={h} className="text-left pb-2 pr-4 font-medium whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {outlets.map(o=>(
                    <tr key={o.Outlet_ID} className="border-b border-[#1E3A5F]/30 hover:bg-[#06101e] transition-colors">
                      <td className="py-2.5 pr-4">
                        <Link to={`/outlets/${o.Outlet_ID}`} className="text-[#1E88E5] hover:underline font-mono text-xs">{o.Outlet_ID}</Link>
                      </td>
                      <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.Outlet_Type||'—'}</td>
                      <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.Outlet_Size||'—'}</td>
                      <td className="py-2.5 pr-4 text-gray-300 text-xs">{o.province||'—'}</td>
                      <td className="py-2.5 pr-4 text-gray-400 text-xs font-mono">{o.Distributor_ID||'—'}</td>
                      <td className="py-2.5 pr-4 text-white font-semibold text-xs">{fmtL(o.Maximum_Monthly_Liters)}</td>
                      <td className="py-2.5 pr-4 text-xs">
                        {o.Trade_Spend_LKR>0 ? <span className="text-[#00C853]">{fmtLKR(o.Trade_Spend_LKR)}</span> : <span className="text-gray-600">—</span>}
                      </td>
                      <td className="py-2.5 pr-4 text-xs"><GapBadge gap={o.potential_gap}/></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex gap-3 mt-4">
              <button onClick={()=>fetch(filters,Math.max(0,offset-PAGE))} disabled={offset===0}
                className="px-4 py-2 border border-[#1E3A5F] text-gray-400 text-xs rounded-lg disabled:opacity-30 hover:text-white transition-colors">← Previous</button>
              <button onClick={()=>fetch(filters,offset+PAGE)} disabled={outlets.length<PAGE}
                className="px-4 py-2 border border-[#1E3A5F] text-gray-400 text-xs rounded-lg disabled:opacity-30 hover:text-white transition-colors">Next →</button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}