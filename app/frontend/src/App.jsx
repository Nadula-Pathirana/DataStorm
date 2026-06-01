import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import Dashboard       from './pages/Dashboard'
import OutletExplorer  from './pages/OutletExplorer'
import OutletDetail    from './pages/OutletDetail'
import BudgetOptimizer from './pages/BudgetOptimizer'

const NAV = [
  { to:'/',        label:'⬡  Dashboard'        },
  { to:'/outlets', label:'◉  Outlet Explorer'   },
  { to:'/budget',  label:'◈  Budget Allocation' },
]

function Sidebar() {
  return (
    <aside className="fixed top-0 left-0 h-screen w-52 bg-[#06101e] border-r border-[#1E3A5F] flex flex-col z-50">
      <div className="px-5 py-6 border-b border-[#1E3A5F]">
        <div className="font-header text-2xl font-bold tracking-widest text-[#1E88E5]">AXION</div>
        <div className="text-xs text-gray-500 mt-1">Outlet Intelligence</div>
      </div>
      <nav className="flex-1 py-4 flex flex-col gap-1">
        {NAV.map(n => (
          <NavLink key={n.to} to={n.to} end={n.to==='/'}
            className={({isActive})=>
              `px-5 py-3 text-sm font-medium transition-all border-l-2 `+
              (isActive ? 'border-[#1E88E5] bg-[#0d1e35] text-[#1E88E5]'
                        : 'border-transparent text-gray-400 hover:text-white hover:bg-[#0d1e35]')
            }>{n.label}</NavLink>
        ))}
      </nav>
      <div className="px-5 py-4 border-t border-[#1E3A5F]">
        <div className="text-xs text-gray-600">Data Storm 7.0</div>
        <div className="text-xs text-gray-600">John Keells Group</div>
      </div>
    </aside>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Sidebar/>
      <main className="ml-52 min-h-screen p-6">
        <Routes>
          <Route path="/"            element={<Dashboard/>}/>
          <Route path="/outlets"     element={<OutletExplorer/>}/>
          <Route path="/outlets/:id" element={<OutletDetail/>}/>
          <Route path="/budget"      element={<BudgetOptimizer/>}/>
        </Routes>
      </main>
    </BrowserRouter>
  )
}
