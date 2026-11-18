import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LanguageProvider } from './context/LanguageContext';
import { AuthProvider } from './context/AuthContext';
import { LocationProvider } from './context/LocationContext';
import ProtectedRoute from './components/ProtectedRoute';
import MainLayout from './layouts/MainLayout';
import DemoLogin from './pages/DemoLogin';
import Dashboard from './pages/Dashboard';
import CropPrices from './pages/CropPrices';
import MarketComparison from './pages/MarketComparison';
import PriceForecasts from './pages/PriceForecasts';
import MarketInsights from './pages/MarketInsights';
import AnalystDashboard from './pages/AnalystDashboard';
import About from './pages/About';
import NotFound from './pages/NotFound';

export default function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <LocationProvider>
          <BrowserRouter>
            <Routes>
              {/* Public Demo Login Route */}
              <Route path="/login" element={<DemoLogin />} />

              {/* Protected Application Routes */}
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <MainLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<Dashboard />} />
                <Route path="prices" element={<CropPrices />} />
                <Route path="markets" element={<MarketComparison />} />
                <Route path="forecasts" element={<PriceForecasts />} />
                <Route path="insights" element={<MarketInsights />} />
                <Route
                  path="analyst"
                  element={
                    <ProtectedRoute analystOnly>
                      <AnalystDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route path="about" element={<About />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </LocationProvider>
      </AuthProvider>
    </LanguageProvider>
  );
}
