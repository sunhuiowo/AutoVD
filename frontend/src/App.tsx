import { BrowserRouter, Routes, Route, NavLink, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ToastProvider } from './components/ui/Toast';
import { DatasetList } from './pages/DatasetList';
import { PoolList } from './pages/PoolList';
import { PoolViewer } from './pages/PoolViewer';
import { Showcase } from './pages/Showcase';
import {
  Database,
  Layers,
  Sparkles,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { Logo } from './components/Logo';
import { useState, createContext, useContext } from 'react';

// Sidebar state context
interface SidebarContextValue {
  collapsed: boolean;
  toggleSidebar: () => void;
  sidebarWidth: number;
}

const SidebarContext = createContext<SidebarContextValue>({
  collapsed: false,
  toggleSidebar: () => {},
  sidebarWidth: 240,
});

export function useSidebar() {
  return useContext(SidebarContext);
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30000,
      refetchOnWindowFocus: false,
    },
  },
});

function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const location = useLocation();

  const navItems = [
    { to: '/datasets', icon: Database, label: '数据集', color: 'accent' },
    { to: '/pools', icon: Layers, label: '类别池', color: 'primary' },
    { to: '/showcase', icon: Sparkles, label: '展示台', color: 'warning' },
  ];

  return (
    <aside
      className={`fixed top-0 left-0 h-screen flex flex-col glass border-r border-white/[0.06] transition-all duration-300 z-50 ${
        collapsed ? 'w-[72px]' : 'w-[240px]'
      }`}
    >
      {/* Logo Area */}
      <div className="h-16 flex items-center px-4 border-b border-white/[0.06]">
        <div className="flex items-center gap-3">
          {collapsed ? (
            <Logo variant="icon" size="lg" className="mx-auto" />
          ) : (
            <div className="animate-fade-in flex items-center gap-3">
              <Logo variant="full" size="lg" />
            </div>
          )}
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-4 px-3 space-y-1">
        {navItems.map(({ to, icon: Icon, label, color }) => {
          const isActive = location.pathname === to;
          const colorClasses = {
            accent: isActive
              ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
              : 'text-slate-400 hover:text-white hover:bg-white/5 border-transparent',
            primary: isActive
              ? 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30'
              : 'text-slate-400 hover:text-white hover:bg-white/5 border-transparent',
            warning: isActive
              ? 'bg-amber-500/15 text-amber-400 border-amber-500/30'
              : 'text-slate-400 hover:text-white hover:bg-white/5 border-transparent',
          };

          return (
            <NavLink
              key={to}
              to={to}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-xl border transition-all duration-200 ${colorClasses[color as keyof typeof colorClasses]}`}
            >
              <Icon className={`w-5 h-5 flex-shrink-0 ${isActive ? '' : 'opacity-70'}`} />
              {!collapsed && (
                <span className="font-medium text-sm animate-fade-in">{label}</span>
              )}
              {isActive && !collapsed && (
                <div className="ml-auto w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* Status Indicator */}
      <div className="px-3 py-4 border-t border-white/[0.06]">
        {!collapsed ? (
          <div className="px-3 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
            <div className="flex items-center gap-2 mb-1">
              <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              <span className="text-xs font-medium text-emerald-400">系统就绪</span>
            </div>
            <p className="text-[10px] text-emerald-500/60">所有服务正常运行</p>
          </div>
        ) : (
          <div className="w-10 h-10 mx-auto rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center">
            <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          </div>
        )}
      </div>

      {/* Collapse Toggle */}
      <button
        onClick={onToggle}
        className="absolute -right-3 top-20 w-6 h-6 rounded-full bg-[var(--bg-secondary)] border border-white/10 flex items-center justify-center text-slate-400 hover:text-white hover:border-white/20 transition-all duration-200 shadow-lg"
      >
        {collapsed ? (
          <ChevronRight className="w-3 h-3" />
        ) : (
          <ChevronLeft className="w-3 h-3" />
        )}
      </button>
    </aside>
  );
}

// Ambient background effects
function AmbientBackground() {
  return (
    <div className="fixed inset-0 pointer-events-none overflow-hidden z-0">
      <div className="absolute -top-[40%] -right-[20%] w-[60%] h-[60%] rounded-full bg-indigo-500/5 blur-[120px]" />
      <div className="absolute -bottom-[20%] -left-[10%] w-[40%] h-[40%] rounded-full bg-emerald-500/5 blur-[100px]" />
    </div>
  );
}

export default function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const sidebarWidth = sidebarCollapsed ? 72 : 240;

  const sidebarContextValue: SidebarContextValue = {
    collapsed: sidebarCollapsed,
    toggleSidebar: () => setSidebarCollapsed(!sidebarCollapsed),
    sidebarWidth,
  };

  return (
    <SidebarContext.Provider value={sidebarContextValue}>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <BrowserRouter>
            <div className="flex min-h-dvh bg-[var(--bg-primary)] relative">
              <AmbientBackground />
              <Sidebar collapsed={sidebarCollapsed} onToggle={() => setSidebarCollapsed(!sidebarCollapsed)} />
              <main
                className="flex-1 transition-all duration-300 relative z-10"
                style={{ marginLeft: sidebarWidth }}
              >
                <div className="p-6 lg:p-8 max-w-[1600px] mx-auto">
                  <Routes>
                    <Route path="/" element={<DatasetList />} />
                    <Route path="/datasets" element={<DatasetList />} />
                    <Route path="/pools" element={<PoolList />} />
                    <Route path="/pools/:name" element={<PoolViewer />} />
                    <Route path="/showcase" element={<Showcase />} />
                  </Routes>
                </div>
              </main>
            </div>
          </BrowserRouter>
        </ToastProvider>
      </QueryClientProvider>
    </SidebarContext.Provider>
  );
}
