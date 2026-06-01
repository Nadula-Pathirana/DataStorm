import { useState } from 'react'
import { postExplain } from '../api'

export default function XAIPanel({ outletId }) {
  const [state, setState] = useState('idle')
  const [data,  setData]  = useState(null)
  const [err,   setErr]   = useState('')

  async function generate() {
    setState('loading'); setErr('')
    try {
      const res = await postExplain(outletId)
      setData(res.data); setState('done')
    } catch(e) {
      setErr(e.response?.data?.detail || 'AI explanation unavailable. Check ANTHROPIC_API_KEY in .env')
      setState('error')
    }
  }

  const drivers = data?.data_used?.top_drivers || []
  const maxAbs  = drivers.length ? Math.max(...drivers.map(d=>Math.abs(d.impact)),0.0001) : 0.0001

  return (
    <div className="bg-[#0d1e35] border-l-4 border-[#1E88E5] rounded-xl p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <div className="font-header text-lg font-semibold text-white">AI Business Explanation</div>
          <div className="text-xs text-gray-500">Powered by Claude · contextualised for this outlet</div>
        </div>
        {data?.cached && <span className="text-xs bg-[#1E3A5F] text-gray-400 px-2 py-1 rounded">Cached</span>}
      </div>

      {state==='idle' && (
        <button onClick={generate} className="px-5 py-2.5 bg-[#1E88E5] hover:bg-[#1565C0] text-white text-sm font-semibold rounded-lg transition-colors">
          Generate AI Explanation
        </button>
      )}

      {state==='loading' && (
        <div className="flex items-center gap-3 text-gray-400 text-sm">
          <div className="w-5 h-5 border-2 border-[#1E88E5] border-t-transparent rounded-full animate-spin"/>
          Generating business intelligence…
        </div>
      )}

      {state==='error' && (
        <div className="space-y-3">
          <div className="text-red-400 text-sm bg-red-900/20 border border-red-500/30 rounded p-3">{err}</div>
          <button onClick={generate} className="text-xs text-[#1E88E5] hover:underline">Try again</button>
        </div>
      )}

      {state==='done' && data && (
        <div className="space-y-5">
          <div className="text-sm text-gray-300 leading-relaxed whitespace-pre-line">{data.explanation}</div>
          {drivers.length>0 && (
            <div>
              <div className="text-xs text-gray-500 uppercase tracking-wider mb-2">Key Influence Factors</div>
              <div className="space-y-2">
                {drivers.map(d=>{
                  const pct=Math.round((Math.abs(d.impact)/maxAbs)*100)
                  const pos=d.impact>=0
                  return (
                    <div key={d.feature} className="flex items-center gap-3">
                      <div className="text-xs text-gray-400 w-48 truncate">{d.feature.replace(/_/g,' ')}</div>
                      <div className="flex-1 bg-[#06101e] rounded-full h-2 overflow-hidden">
                        <div className="h-2 rounded-full" style={{width:`${pct}%`,background:pos?'#00C853':'#FF5252'}}/>
                      </div>
                      <div className={`text-xs w-14 text-right font-mono ${pos?'text-[#00C853]':'text-[#FF5252]'}`}>
                        {pos?'+':''}{d.impact.toFixed(4)}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
          <button onClick={generate} className="text-xs text-gray-500 hover:text-[#1E88E5] transition-colors">↻ Regenerate</button>
        </div>
      )}
    </div>
  )
}
