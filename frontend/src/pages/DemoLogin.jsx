import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  Sprout,
  ArrowRight,
  Sparkles,
  Lock,
  BarChart3,
  Check,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';

export default function DemoLogin() {
  const { loginAsDemo } = useAuth();
  const { t, language, setLanguage } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();

  const [selectedRole, setSelectedRole] = useState('farmer'); // 'farmer' | 'analyst'
  const [customName, setCustomName] = useState('');

  const from = location.state?.from?.pathname;

  const handleDemoLogin = (roleType, customDisplayName = '') => {
    const isTargetAnalyst = roleType === 'analyst';
    const profile = isTargetAnalyst
      ? {
          name: customDisplayName.trim() || (language === 'hi' ? 'डॉ. सुनीता शर्मा' : 'Dr. Sunita Sharma'),
          role: language === 'hi' ? 'बाज़ार विश्लेषक (डेमो)' : 'Market Analyst (Demo)',
          avatar: '📊',
          isAnalyst: true,
          id: 'demo-analyst-01',
        }
      : {
          name: customDisplayName.trim() || (language === 'hi' ? 'रमेश पटेल' : 'Ramesh Patel'),
          role: language === 'hi' ? 'किसान (डेमो)' : 'Farmer (Demo)',
          avatar: '👨‍🌾',
          isAnalyst: false,
          id: 'demo-farmer-01',
        };

    loginAsDemo(profile);

    // If an explicit non-root destination was requested (and permitted for the chosen role), redirect there;
    // otherwise route Analyst users to /analyst and Farmers to /
    const canUseRequestedFrom =
      from && from !== '/' && !(from === '/analyst' && !isTargetAnalyst);
    const targetPath = canUseRequestedFrom ? from : (isTargetAnalyst ? '/analyst' : '/');
    navigate(targetPath, { replace: true });
  };

  const handleQuickSubmit = (e) => {
    e.preventDefault();
    handleDemoLogin(selectedRole, customName);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-950 via-slate-900 to-slate-950 flex flex-col justify-between p-4 sm:p-6 lg:p-8 text-white relative overflow-hidden">
      {/* Background Decorative Rings */}
      <div className="absolute -top-40 -right-40 w-96 h-96 bg-emerald-600/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none" />

      {/* Top Header Bar with Language Switch */}
      <header className="max-w-6xl w-full mx-auto flex items-center justify-between z-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-emerald-800 flex items-center justify-center shadow-md">
            <Sprout className="w-6 h-6 text-emerald-300" />
          </div>
          <div>
            <span className="text-xl font-black tracking-tight text-white">
              {language === 'hi' ? 'किसान दृष्टि' : 'KisanDrishti'}
            </span>
            <span className="ml-2 text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              {language === 'hi' ? 'डेमो एक्सेस' : 'Demo Access'}
            </span>
          </div>
        </div>

        {/* Language Switch */}
        <div className="inline-flex items-center bg-slate-800/90 p-1 rounded-xl border border-slate-700">
          <button
            type="button"
            onClick={() => setLanguage('en')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
              language === 'en' ? 'bg-emerald-700 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => setLanguage('hi')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
              language === 'hi' ? 'bg-emerald-700 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            हिन्दी
          </button>
        </div>
      </header>

      {/* Main Login Card */}
      <main className="max-w-xl w-full mx-auto my-6 bg-white/95 backdrop-blur-md rounded-3xl p-6 sm:p-8 text-slate-900 shadow-2xl border border-slate-200 z-10 animate-fadeIn">
        <div className="text-center mb-6">
          <div className="w-14 h-14 rounded-2xl bg-emerald-50 text-emerald-800 mx-auto flex items-center justify-center mb-3 border border-emerald-200 shadow-inner">
            <Sprout className="w-7 h-7 text-emerald-700" />
          </div>
          <h1 className="text-2xl font-black tracking-tight text-slate-900">
            {t.login?.title || (language === 'hi' ? 'किसान दृष्टि में आपका स्वागत है' : 'Welcome to KisanDrishti')}
          </h1>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            {t.login?.subtitle ||
              'Academic Demonstration of Agricultural Market Intelligence, Price Forecasting & Decision Support'}
          </p>
        </div>

        {/* Demo Mode Notice Banner */}
        <div className="mb-6 p-3.5 bg-emerald-50/90 border border-emerald-200 rounded-2xl text-xs text-emerald-900 flex items-start gap-2.5">
          <Sparkles className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <div className="font-bold">{t.login?.demoNoticeTitle || (language === 'hi' ? 'त्वरित अकादमिक डेमो मोड' : 'Instant Academic Demo Mode')}</div>
            <p className="text-slate-600 text-[11px] leading-relaxed">
              {t.login?.demoNoticeDesc ||
                (language === 'hi'
                  ? 'किसी पासवर्ड या क्रेडेंशियल की आवश्यकता नहीं है। वास्तविक एगमार्कनेट मंडी डेटा पर आधारित भूमिका चुनें और सीधे प्रवेश करें।'
                  : 'No password or real credentials are required. Select your demo role below for live simulation using genuine Agmarknet mandi data.')}
            </p>
          </div>
        </div>

        {/* Role Selection Cards */}
        <form onSubmit={handleQuickSubmit} className="space-y-5">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              {language === 'hi' ? 'डेमो भूमिका चुनें (Select Role)' : 'Select Demo Role'}
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {/* Farmer Profile Card */}
              <button
                type="button"
                onClick={() => setSelectedRole('farmer')}
                className={`p-4 rounded-2xl border text-left transition relative flex flex-col justify-between ${
                  selectedRole === 'farmer'
                    ? 'border-emerald-700 bg-emerald-50/90 text-emerald-950 ring-2 ring-emerald-700 shadow-sm'
                    : 'border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700'
                }`}
              >
                {selectedRole === 'farmer' && (
                  <div className="absolute top-3 right-3 w-5 h-5 rounded-full bg-emerald-700 text-white flex items-center justify-center">
                    <Check className="w-3 h-3" />
                  </div>
                )}
                <div className="flex items-center gap-3 mb-2">
                  <span className="text-3xl">👨‍🌾</span>
                  <div>
                    <div className="font-extrabold text-sm text-slate-900">
                      {language === 'hi' ? 'रमेश पटेल' : 'Ramesh Patel'}
                    </div>
                    <div className="text-xs text-emerald-800 font-bold">
                      {language === 'hi' ? 'किसान (Farmer)' : 'Farmer Profile'}
                    </div>
                  </div>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  {language === 'hi'
                    ? 'दैनिक मंडी भाव, भाड़ा खर्च, शुद्ध कमाई तुलना, 7-दिवसीय पूर्वानुमान एवं वॉयस असिस्टेंट।'
                    : 'Crop prices, inter-mandi net returns, freight calculators, 7-day forecasts & voice assistant.'}
                </p>
              </button>

              {/* Analyst Profile Card */}
              <button
                type="button"
                onClick={() => setSelectedRole('analyst')}
                className={`p-4 rounded-2xl border text-left transition relative flex flex-col justify-between ${
                  selectedRole === 'analyst'
                    ? 'border-blue-700 bg-blue-50/90 text-blue-950 ring-2 ring-blue-700 shadow-sm'
                    : 'border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700'
                }`}
              >
                {selectedRole === 'analyst' && (
                  <div className="absolute top-3 right-3 w-5 h-5 rounded-full bg-blue-700 text-white flex items-center justify-center">
                    <Check className="w-3 h-3" />
                  </div>
                )}
                <div className="flex items-center gap-3 mb-2">
                  <span className="text-3xl">📊</span>
                  <div>
                    <div className="font-extrabold text-sm text-slate-900">
                      {language === 'hi' ? 'डॉ. सुनीता शर्मा' : 'Dr. Sunita Sharma'}
                    </div>
                    <div className="text-xs text-blue-800 font-bold">
                      {language === 'hi' ? 'बाज़ार विश्लेषक (Analyst)' : 'Market Analyst'}
                    </div>
                  </div>
                </div>
                <p className="text-[11px] text-slate-600 leading-snug">
                  {language === 'hi'
                    ? 'समग्र मंडी आंकड़े, अंतर-राज्यीय मूल्य प्रसार, अस्थिरता सूचकांक एवं एमएल मॉडल मूल्यांकन (R², MAE, MAPE)।'
                    : 'Platform market stats, price spreads, historical trends vs arrivals, volatility indices & ML model metrics.'}
                </p>
              </button>
            </div>
          </div>

          {/* Optional Display Name Input */}
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              {t.login?.customNameLabel || (language === 'hi' ? 'प्रदर्शित नाम (वैकल्पिक)' : 'Display Name (Optional)')}
            </label>
            <input
              type="text"
              placeholder={
                selectedRole === 'analyst'
                  ? (language === 'hi' ? 'डॉ. सुनीता शर्मा' : 'Dr. Sunita Sharma')
                  : (language === 'hi' ? 'रमेश पटेल' : 'Ramesh Patel')
              }
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[44px]"
            />
          </div>

          {/* Primary Submit Button */}
          <button
            type="submit"
            className={`w-full py-3.5 px-4 text-white rounded-2xl text-sm font-bold shadow-md hover:shadow-lg transition flex items-center justify-center gap-2 group min-h-[48px] ${
              selectedRole === 'analyst'
                ? 'bg-blue-800 hover:bg-blue-900'
                : 'bg-emerald-800 hover:bg-emerald-900'
            }`}
          >
            <span>
              {selectedRole === 'analyst'
                ? (language === 'hi' ? 'विश्लेषक डैशबोर्ड में प्रवेश करें' : 'Continue as Market Analyst')
                : (language === 'hi' ? 'किसान डैशबोर्ड में प्रवेश करें' : 'Continue as Farmer')}
            </span>
            <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition" />
          </button>
        </form>

        {/* Security & Academic Disclaimer Footer */}
        <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <Lock className="w-3 h-3 text-slate-400" />
            <span>{language === 'hi' ? 'अकादमिक सैंडबॉक्स' : 'Academic Sandbox'}</span>
          </span>
          <span>{language === 'hi' ? 'बी.टेक मेजर प्रोजेक्ट' : 'B.Tech Major Project'}</span>
        </div>
      </main>

      {/* Footer copyright */}
      <footer className="text-center text-xs text-slate-500 z-10">
        {language === 'hi'
          ? '© 2026 स्मार्ट कृषि बाज़ार विश्लेषण मंच। सर्वाधिकार सुरक्षित।'
          : '© 2026 Smart Agri Market Intelligence Platform. All rights reserved.'}
      </footer>
    </div>
  );
}