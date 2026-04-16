import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';
import { Sheet, SheetContent, SheetTrigger, SheetTitle } from '@/components/ui/sheet';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';
import {
  LayoutDashboard,
  FileText,
  ClipboardList,
  BookOpen,
  Menu,
  Sparkles,
  LogOut,
  User,
  ChevronDown,
} from 'lucide-react';

const navItems = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/worksheet', label: 'Worksheet Generator', icon: FileText },
  { path: '/quiz', label: 'Quiz Generator', icon: ClipboardList },
  { path: '/lesson', label: 'Lesson Builder', icon: BookOpen },
];

function SidebarNav({ onItemClick }) {
  const { user } = useAuth();

  return (
    <nav className="flex flex-col gap-1 px-3">
      {navItems.map((item) => (
        <NavLink
          key={item.path}
          to={item.path}
          end={item.path === '/'}
          onClick={onItemClick}
          data-testid={`nav-${item.label.toLowerCase().replace(/\s+/g, '-')}`}
          className={({ isActive }) =>
            isActive
              ? 'flex items-center gap-3 px-4 py-3 rounded-lg text-white bg-gradient-to-r from-violet-600/10 to-blue-500/10 border border-violet-500/20 transition-all duration-300'
              : 'flex items-center gap-3 px-4 py-3 rounded-lg text-slate-400 hover:text-white hover:bg-white/5 transition-colors'
          }
        >
          <item.icon className="w-5 h-5" strokeWidth={1.5} />
          <span className="text-sm font-medium font-['Manrope']">{item.label}</span>
        </NavLink>
      ))}
      {!user && (
        <div className="mt-4 mx-1 px-3 py-2 bg-violet-500/10 border border-violet-500/20 rounded-lg">
          <p className="text-xs text-violet-300 font-['Manrope'] font-medium">Guest Mode</p>
          <p className="text-xs text-slate-400 font-['Manrope'] mt-1">3 free generations</p>
        </div>
      )}
    </nav>
  );
}

export default function Layout({ children, guestRemaining }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sheetOpen, setSheetOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#09090B] flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:flex flex-col w-64 border-r border-white/5 bg-[#09090B] fixed h-full z-30">
        <div className="p-6 flex items-center gap-2">
          <Sparkles className="w-6 h-6 text-violet-400" strokeWidth={1.5} />
          <span className="text-xl font-bold tracking-tight text-white font-['Outfit']">EduForge AI</span>
        </div>
        <div className="flex-1 py-4">
          <SidebarNav />
        </div>
        {!user && guestRemaining !== undefined && (
          <div className="p-4 mx-3 mb-3 bg-violet-500/10 border border-violet-500/20 rounded-lg">
            <p data-testid="guest-remaining-count" className="text-sm text-violet-300 font-['Manrope'] font-medium">{guestRemaining} free generations left</p>
          </div>
        )}
        <div className="p-4 border-t border-white/5">
          {user ? (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button data-testid="user-menu-trigger" className="flex items-center gap-3 w-full px-2 py-2 rounded-lg hover:bg-white/5 transition-colors">
                  <div className="w-8 h-8 rounded-full bg-gradient-to-r from-violet-600 to-blue-500 flex items-center justify-center text-white text-sm font-semibold">
                    {user.name?.[0]?.toUpperCase() || 'U'}
                  </div>
                  <div className="flex-1 text-left">
                    <p className="text-sm text-white font-medium truncate font-['Manrope']">{user.name}</p>
                    <p className="text-xs text-slate-500 truncate">{user.email}</p>
                  </div>
                  <ChevronDown className="w-4 h-4 text-slate-500" />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56 bg-[#1A1A22] border-white/10">
                <DropdownMenuItem className="text-slate-300 focus:bg-white/5 focus:text-white cursor-pointer">
                  <User className="w-4 h-4 mr-2" /> Profile
                </DropdownMenuItem>
                <DropdownMenuSeparator className="bg-white/5" />
                <DropdownMenuItem
                  data-testid="logout-button"
                  onClick={async () => { await logout(); navigate('/login'); }}
                  className="text-red-400 focus:bg-red-500/10 focus:text-red-300 cursor-pointer"
                >
                  <LogOut className="w-4 h-4 mr-2" /> Sign Out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          ) : (
            <Button
              data-testid="sidebar-sign-in-button"
              onClick={() => navigate('/login')}
              className="w-full bg-gradient-to-r from-violet-600 to-blue-500 text-white font-semibold rounded-lg hover:from-violet-500 hover:to-blue-400 transition-all shadow-lg shadow-violet-500/25"
            >
              Sign In
            </Button>
          )}
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 lg:ml-64">
        {/* Mobile header */}
        <header className="lg:hidden sticky top-0 z-40 backdrop-blur-xl bg-[#09090B]/80 border-b border-white/5 px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
              <SheetTrigger asChild>
                <Button data-testid="mobile-menu-button" variant="ghost" size="icon" className="text-slate-400 hover:text-white">
                  <Menu className="w-5 h-5" />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-64 bg-[#09090B] border-white/5 p-0">
                <SheetTitle className="sr-only">Navigation Menu</SheetTitle>
                <div className="p-6 flex items-center gap-2">
                  <Sparkles className="w-6 h-6 text-violet-400" strokeWidth={1.5} />
                  <span className="text-xl font-bold tracking-tight text-white font-['Outfit']">EduForge AI</span>
                </div>
                <SidebarNav onItemClick={() => setSheetOpen(false)} />
              </SheetContent>
            </Sheet>
            <Sparkles className="w-5 h-5 text-violet-400" strokeWidth={1.5} />
            <span className="text-lg font-bold text-white font-['Outfit']">EduForge AI</span>
          </div>
          {user ? (
            <div className="w-8 h-8 rounded-full bg-gradient-to-r from-violet-600 to-blue-500 flex items-center justify-center text-white text-sm font-semibold">
              {user.name?.[0]?.toUpperCase() || 'U'}
            </div>
          ) : (
            <Button
              data-testid="mobile-sign-in-button"
              onClick={() => navigate('/login')}
              size="sm"
              className="bg-gradient-to-r from-violet-600 to-blue-500 text-white text-xs rounded-lg"
            >
              Sign In
            </Button>
          )}
        </header>

        <main className="p-6 md:p-10 lg:p-12">{children}</main>
      </div>
    </div>
  );
}
