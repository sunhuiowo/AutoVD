import { Link, useLocation } from 'react-router-dom';
import { Database, Layers } from 'lucide-react';
import { Logo } from './Logo';
import { clsx } from 'clsx';

const navItems = [
  { to: '/datasets', icon: Database, label: '数据集' },
  { to: '/pools', icon: Layers, label: '类别池' },
];

export function Navbar() {
  const location = useLocation();

  return (
    <nav className="h-16 glass flex items-center px-4 sm:px-6 gap-6 sticky top-0 z-50">
      <Logo variant="full" size="sm" />

      <div className="flex items-center gap-1">
        {navItems.map(({ to, icon: Icon, label }) => {
          const isActive = location.pathname === to;
          return (
            <Link
              key={to}
              to={to}
              className={clsx(
                'flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium',
                'transition-all duration-150',
                isActive
                  ? 'bg-primary/10 text-primary-light'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-white/5'
              )}
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
            </Link>
          );
        })}
      </div>

      <div className="flex-1" />

      {/* Optional: status indicator or user menu could go here */}
      <div className="hidden sm:flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-accent animate-pulse" />
        <span className="text-xs text-slate-500">System Online</span>
      </div>
    </nav>
  );
}
