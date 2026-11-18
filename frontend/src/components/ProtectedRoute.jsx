import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, analystOnly = false }) {
  const { isAuthenticated, isAnalyst } = useAuth();
  const location = useLocation();

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (analystOnly && !isAnalyst) {
    return <Navigate to="/" replace />;
  }

  return children;
}
