import React from 'react';
import { Sprout, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

export default function Footer() {
  const { t, language } = useLanguage();

  return (
    <footer className="bg-white border-t border-slate-200 mt-14 py-8">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-emerald-800 text-white flex items-center justify-center shadow-xs">
              <Sprout className="w-5 h-5 text-emerald-300" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-extrabold text-slate-900 text-base">
                  {t.footer.tagline}
                </span>
                <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-800 border border-emerald-200/60">
                  {language === 'hi' ? 'चरण 5 सक्रिय' : 'Phase 5 Active'}
                </span>
              </div>
              <p className="text-xs text-slate-500">
                {t.footer.description}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5 text-emerald-900 bg-emerald-50 px-3 py-1 rounded-full border border-emerald-200/80 font-bold">
              <ShieldCheck className="w-4 h-4 text-emerald-700" />
              {t.footer.pipelineStatus}
            </span>
            <span className="hidden sm:inline text-slate-300">|</span>
            <span>FastAPI • React 18 • Vite • Tailwind • SQLite/PostgreSQL</span>
          </div>
        </div>

        <div className="mt-6 pt-5 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-400 gap-2">
          <p>
            {t.footer.attribution}
          </p>
          <p>
            {t.footer.disclaimer}
          </p>
        </div>
      </div>
    </footer>
  );
}
