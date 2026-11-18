import React from 'react';
import {
  Sprout,
  CheckCircle2,
  Shield,
  Layers,
  Code2,
  Database,
  Mic,
  ArrowRight,
  TrendingUp,
  MapPin,
  Cpu,
  Clock,
  Sparkles,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

export default function About() {
  const { t, language } = useLanguage();

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* Header */}
      <div>
        <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-full mb-2">
          <Sprout className="w-3.5 h-3.5" />
          {t.about.badge}
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
          {t.about.title}
        </h1>
        <p className="text-base sm:text-lg text-slate-600 mt-2 leading-relaxed max-w-3xl">
          {t.about.subtitle}
        </p>
      </div>

      {/* Phased Roadmap Progress */}
      <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-8 shadow-2xs space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-100">
          <div>
            <h3 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Layers className="w-5 h-5 text-emerald-700" />
              {t.about.roadmapTitle}
            </h3>
            <p className="text-xs text-slate-500">
              {t.about.roadmapSubtitle}
            </p>
          </div>
          <span className="text-xs font-bold text-emerald-800 bg-emerald-50 px-3 py-1 rounded-full border border-emerald-200 self-start sm:self-auto">
            {t.about.phases.p7Title}
          </span>
        </div>

        <div className="space-y-4">
          {/* Phase 1 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p1Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p1Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p1Desc}
            </p>
          </div>

          {/* Phase 2 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p2Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p2Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p2Desc}
            </p>
          </div>

          {/* Phase 3 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p3Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p3Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p3Desc}
            </p>
          </div>

          {/* Phase 4 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p4Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p4Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p4Desc}
            </p>
          </div>

          {/* Phase 5 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p5Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p5Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p5Desc}
            </p>
          </div>

          {/* Phase 6 */}
          <div className="p-5 rounded-2xl bg-slate-50/70 border border-slate-200">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t.about.phases.p6Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-100 text-emerald-800 text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" /> {t.about.completedBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-slate-900 mb-1">
              {t.about.phases.p6Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              {t.about.phases.p6Desc}
            </p>
          </div>

          {/* Phase 7 */}
          <div className="p-5 rounded-2xl bg-emerald-50/80 border border-emerald-300 ring-1 ring-emerald-400">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-bold uppercase tracking-wider text-emerald-900">
                {t.about.phases.p7Title}
              </span>
              <span className="px-2.5 py-0.5 bg-emerald-700 text-white text-xs font-bold rounded-full flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5" /> {t.about.currentStageBadge}
              </span>
            </div>
            <h4 className="text-base font-bold text-emerald-950 mb-1">
              {t.about.phases.p7Subtitle}
            </h4>
            <p className="text-xs sm:text-sm text-emerald-900 leading-relaxed">
              {t.about.phases.p7Desc}
            </p>
          </div>
        </div>
      </div>

      {/* Tech Stack Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
        <div className="p-6 bg-white border border-slate-200 rounded-3xl shadow-2xs space-y-3">
          <div className="flex items-center gap-2 font-bold text-slate-900 text-base">
            <Code2 className="w-5 h-5 text-emerald-600" /> {t.about.frontendTitle}
          </div>
          <ul className="text-xs sm:text-sm text-slate-600 space-y-2 list-disc list-inside">
            <li><strong>React 18 & Vite:</strong> Ultra-fast HMR and optimized bundle builds.</li>
            <li><strong>Tailwind CSS:</strong> Accessible, responsive layout with 44px+ touch targets.</li>
            <li><strong>Mobile Bottom Navigation:</strong> One-thumb reach on smallholder smartphones.</li>
            <li><strong>Recharts:</strong> Interactive ComposedChart with actual vs forecast lines.</li>
            <li><strong>Lucide React:</strong> Semantic, clear iconography for easy recognition.</li>
          </ul>
        </div>

        <div className="p-6 bg-white border border-slate-200 rounded-3xl shadow-2xs space-y-3">
          <div className="flex items-center gap-2 font-bold text-slate-900 text-base">
            <Database className="w-5 h-5 text-emerald-600" /> {t.about.backendTitle}
          </div>
          <ul className="text-xs sm:text-sm text-slate-600 space-y-2 list-disc list-inside">
            <li><strong>FastAPI & Uvicorn:</strong> High-performance async RESTful API framework.</li>
            <li><strong>SQLAlchemy ORM:</strong> Relational models with SQLite / PostgreSQL compatibility.</li>
            <li><strong>Pydantic v2:</strong> Strict type validation on all request and response schemas.</li>
            <li><strong>Scikit-Learn:</strong> HistGradientBoosting & RandomForest regressors with lag features.</li>
            <li><strong>Pytest Suite:</strong> Comprehensive unit and integration test coverage.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
