import React, { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Sprout,
  LayoutDashboard,
  Scale,
  LineChart,
  PieChart,
  Mic,
  Languages,
  Menu,
  X,
  ChevronRight,
  LogOut,
  User,
  ChevronDown,
  BarChart3,
  ArrowLeftRight,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useAuth } from '../context/AuthContext';
import LocationWidget from './LocationWidget';

export default function Navbar({ onOpenVoice }) {
  const { language, setLanguage, t } = useLanguage();
  const { user, logout, isAnalyst, switchRole } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  // Core navigation links + conditional Analyst Dashboard if analyst
  const baseLinks = [
    { to: '/', key: 'dashboard', label: t.nav.dashboard, icon: LayoutDashboard },
    { to: '/prices', key: 'cropPrices', label: t.nav.cropPrices, icon: Sprout },
    { to: '/markets', key: 'marketComparison', label: t.nav.marketComparison, icon: Scale },
    { to: '/forecasts', key: 'forecasts', label: t.nav.forecasts, icon: LineChart },
    { to: '/insights', key: 'insights', label: t.nav.insights, icon: PieChart },
  ];

  const navLinks = isAnalyst
    ? [
        ...baseLinks,
        {
          to: '/analyst',
          key: 'analyst',
          label: language === 'hi' ? 'विश्लेषक डैशबोर्ड' : 'Analyst Dashboard',
          icon: BarChart3,
          isSpecial: true,
        },
      ]
    : baseLinks;

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleToggleRole = () => {
    const target = isAnalyst ? 'farmer' : 'analyst';
    switchRole(target);
    setUserDropdownOpen(false);
    navigate(target === 'analyst' ? '/analyst' : '/');
  };

  return (
    <>
      <header className="sticky top-0 z-40 bg-white/98 backdrop-blur-md border-b border-slate-200/90 shadow-2xs">
        <div className="max-w-7xl mx-auto px-2 sm:px-4 lg:px-4 xl:px-6">
          <div className="flex items-center justify-between h-14 sm:h-16 gap-1.5 sm:gap-2">
            {/* Logo & Brand Identity */}
            <NavLink
              to={isAnalyst ? '/analyst' : '/'}
              className="flex items-center gap-2 group focus:outline-none focus:ring-2 focus:ring-emerald-700 rounded-xl p-1 shrink-0"
            >
              <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-emerald-800 text-white flex items-center justify-center shadow-xs group-hover:bg-emerald-900 transition shrink-0">
                <Sprout className="w-4 h-4 sm:w-5 sm:h-5 text-emerald-300" />
              </div>
              <div className="flex flex-col">
                <span className="text-base sm:text-lg font-black tracking-tight text-slate-900 group-hover:text-emerald-800 transition">
                  {language === 'hi' ? 'किसान दृष्टि' : 'KisanDrishti'}
                </span>
              </div>
            </NavLink>

            {/* Desktop Navigation Links */}
            <nav className="hidden lg:flex items-center gap-1 xl:gap-1.5 shrink-0">
              {navLinks.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-1.5 px-2 xl:px-3 py-1.5 rounded-xl text-xs xl:text-sm font-semibold transition min-h-[34px] xl:min-h-[38px] whitespace-nowrap ${
                        isActive
                          ? item.isSpecial
                            ? 'bg-blue-800 text-white shadow-xs font-bold'
                            : 'bg-emerald-800 text-white shadow-xs font-bold'
                          : item.isSpecial
                          ? 'text-blue-700 hover:text-blue-900 hover:bg-blue-50 font-bold'
                          : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                      }`
                    }
                  >
                    <Icon className="w-3.5 h-3.5 xl:w-4 xl:h-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>

            {/* Controls: Location Widget, Voice Assistant, Language Switch, User Profile */}
            <div className="flex items-center gap-1 sm:gap-1.5 xl:gap-2 shrink-0">
              {/* Approximate Location Widget (hidden on mobile/small tablet, visible on lg+) */}
              <div className="hidden lg:block shrink-0">
                <LocationWidget />
              </div>

              {/* Voice Assistant Trigger */}
              <button
                onClick={onOpenVoice}
                className="flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 py-1.5 rounded-xl bg-emerald-50 text-emerald-900 hover:bg-emerald-100 border border-emerald-200 text-xs font-bold transition shadow-2xs min-h-[34px] shrink-0"
                title={t.voice.modalTitle}
                aria-label={t.voice.modalTitle}
              >
                <div className="relative flex items-center justify-center">
                  <Mic className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-emerald-700" />
                  <span className="absolute -top-1 -right-1 w-2 h-2 bg-emerald-500 rounded-full animate-ping" />
                </div>
                <span className="hidden xl:inline">{t.nav.voiceAssistant}</span>
                <span className="text-[10px] font-extrabold px-1 py-0.5 bg-emerald-200/80 text-emerald-900 rounded leading-none">
                  AI
                </span>
              </button>

              {/* Segmented Language Switch: Always visible, fixed position */}
              <div
                className="inline-flex items-center bg-slate-100 p-0.5 rounded-xl border border-slate-200 shrink-0 min-h-[34px]"
                role="group"
                aria-label="Language Selector"
              >
                <button
                  type="button"
                  onClick={() => setLanguage('en')}
                  className={`px-2 py-1 rounded-lg text-xs font-bold transition min-h-[26px] ${
                    language === 'en'
                      ? 'bg-emerald-800 text-white shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                  aria-pressed={language === 'en'}
                  aria-label="Switch to English"
                >
                  EN
                </button>
                <button
                  type="button"
                  onClick={() => setLanguage('hi')}
                  className={`px-2 py-1 rounded-lg text-xs font-bold transition min-h-[26px] ${
                    language === 'hi'
                      ? 'bg-emerald-800 text-white shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                  aria-pressed={language === 'hi'}
                  aria-label="हिन्दी में बदलें (Switch to Hindi)"
                >
                  हिन्दी
                </button>
              </div>

              {/* User Profile / Demo Badge with Dropdown */}
              {user && (
                <div className="relative shrink-0">
                  <button
                    type="button"
                    onClick={() => setUserDropdownOpen(!userDropdownOpen)}
                    className={`flex items-center gap-1.5 px-2 py-1 rounded-xl text-xs font-bold transition min-h-[34px] border ${
                      isAnalyst
                        ? 'bg-blue-50 hover:bg-blue-100 border-blue-200 text-blue-900'
                        : 'bg-slate-100 hover:bg-slate-200 border-slate-200 text-slate-800'
                    }`}
                    aria-label="User profile menu"
                  >
                    <span className="text-sm">{user.avatar || (isAnalyst ? '📊' : '👨‍🌾')}</span>
                    <span className="hidden xl:inline max-w-[90px] truncate">{user.name}</span>
                    <span
                      className={`text-[9px] font-black px-1.5 py-0.5 rounded-md uppercase tracking-wider ${
                        isAnalyst ? 'bg-blue-200/80 text-blue-900' : 'bg-emerald-200/80 text-emerald-900'
                      }`}
                    >
                      {isAnalyst ? 'Analyst' : 'Farmer'}
                    </span>
                    <ChevronDown className="w-3 h-3 text-slate-400" />
                  </button>

                  {userDropdownOpen && (
                    <div
                      className="absolute right-0 mt-2 w-64 bg-white border border-slate-200 rounded-2xl shadow-xl p-3 space-y-2.5 z-50 animate-fadeIn"
                      onMouseLeave={() => setUserDropdownOpen(false)}
                    >
                      <div className="border-b border-slate-100 pb-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-black text-slate-900">{user.name}</span>
                          <span
                            className={`text-[9px] font-black px-1.5 py-0.5 rounded uppercase ${
                              isAnalyst ? 'bg-blue-100 text-blue-800' : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            {isAnalyst ? 'Analyst' : 'Farmer'}
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-500 font-semibold">{user.role}</div>
                        <div className="text-[10px] text-slate-400 mt-0.5">
                          {language === 'hi' ? 'सक्रिय डेमो सत्र' : 'Active Demo Session'}
                        </div>
                      </div>

                      {/* Quick Switch Role Button */}
                      <button
                        type="button"
                        onClick={handleToggleRole}
                        className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-bold border transition ${
                          isAnalyst
                            ? 'bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border-emerald-200'
                            : 'bg-blue-50 hover:bg-blue-100 text-blue-900 border-blue-200'
                        }`}
                      >
                        <span className="flex items-center gap-1.5">
                          <ArrowLeftRight className="w-3.5 h-3.5" />
                          <span>
                            {isAnalyst
                              ? (language === 'hi' ? 'किसान प्रोफाइल पर जाएं (👨‍🌾)' : 'Switch to Farmer (👨‍🌾)')
                              : (language === 'hi' ? 'विश्लेषक प्रोफाइल पर जाएं (📊)' : 'Switch to Analyst (📊)')}
                          </span>
                        </span>
                      </button>

                      <div className="lg:hidden pb-1 border-b border-slate-100">
                        <LocationWidget />
                      </div>

                      <button
                        type="button"
                        onClick={handleLogout}
                        className="w-full flex items-center gap-2 px-3 py-2 rounded-xl bg-red-50 hover:bg-red-100 text-red-800 text-xs font-bold transition"
                      >
                        <LogOut className="w-4 h-4 text-red-600" />
                        <span>{t.login?.logoutBtn || (language === 'hi' ? 'लॉग आउट' : 'Log Out')}</span>
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* Mobile Hamburger Button */}
              <button
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                className="p-1.5 rounded-xl bg-slate-100 text-slate-700 border border-slate-200 lg:hidden min-h-[34px] min-w-[34px] flex items-center justify-center shrink-0"
                aria-label={mobileMenuOpen ? 'Close Navigation Menu' : 'Open Navigation Menu'}
              >
                {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Dropdown Menu Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden bg-white border-b border-slate-200 px-4 pt-3 pb-6 space-y-2 shadow-lg animate-fadeIn">
            {/* Mobile Location Widget Display */}
            <div className="p-2.5 bg-slate-50 rounded-xl mb-2 flex items-center justify-between border border-slate-100">
              <span className="text-xs font-bold text-slate-600">
                {language === 'hi' ? 'अनुमानित स्थान:' : 'Approximate Region:'}
              </span>
              <LocationWidget />
            </div>

            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 px-3 py-1 mb-1">
              {t.nav.platformNavigation}
            </div>
            {navLinks.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname === item.to;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`flex items-center justify-between px-4 py-3 rounded-xl text-sm font-bold transition min-h-[44px] ${
                    isActive
                      ? item.isSpecial ? 'bg-blue-800 text-white' : 'bg-emerald-800 text-white'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <Icon className="w-5 h-5" />
                    <span>{item.label}</span>
                  </div>
                  <ChevronRight className="w-4 h-4 opacity-50" />
                </NavLink>
              );
            })}

            {/* Quick Switch Role on mobile */}
            {user && (
              <div className="pt-2 border-t border-slate-100 space-y-2">
                <button
                  type="button"
                  onClick={handleToggleRole}
                  className={`w-full flex items-center justify-center gap-2 py-2.5 font-bold text-xs rounded-xl border transition min-h-[44px] ${
                    isAnalyst
                      ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                      : 'bg-blue-50 text-blue-900 border-blue-200'
                  }`}
                >
                  <ArrowLeftRight className="w-4 h-4" />
                  <span>
                    {isAnalyst
                      ? (language === 'hi' ? 'किसान प्रोफाइल पर जाएं (👨‍🌾)' : 'Switch to Farmer Profile (👨‍🌾)')
                      : (language === 'hi' ? 'विश्लेषक प्रोफाइल पर जाएं (📊)' : 'Switch to Analyst Profile (📊)')}
                  </span>
                </button>

                <button
                  type="button"
                  onClick={handleLogout}
                  className="w-full flex items-center justify-center gap-2 py-2.5 bg-red-50 text-red-800 font-bold text-xs rounded-xl hover:bg-red-100 transition min-h-[44px]"
                >
                  <LogOut className="w-4 h-4" />
                  <span>{t.login?.logoutBtn || (language === 'hi' ? 'लॉग आउट' : 'Log Out')}</span>
                </button>
              </div>
            )}
          </div>
        )}
      </header>

      {/* Mobile Bottom Navigation Bar (Core 5 Sections) */}
      <nav className="lg:hidden fixed bottom-0 left-0 right-0 z-40 bg-white/98 backdrop-blur-md border-t border-slate-200 px-1 py-1.5 flex items-center justify-around shadow-lg">
        {navLinks.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.to;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={`flex flex-col items-center justify-center py-1 px-1 rounded-xl text-[10px] font-bold min-h-[44px] min-w-[50px] transition ${
                isActive ? 'text-emerald-800 font-black' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className={`w-4 h-4 mb-0.5 ${isActive ? 'text-emerald-800 stroke-[2.5]' : 'text-slate-400'}`} />
              <span className="truncate max-w-[62px] text-center">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </>
  );
}