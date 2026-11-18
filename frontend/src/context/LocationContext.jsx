import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';

const LocationContext = createContext(null);

export function LocationProvider({ children }) {
  const [location, setLocation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchLocation = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getApproximateLocation();
      setLocation(res);
    } catch (err) {
      console.warn('Failed to fetch approximate location:', err);
      setError('Unavailable');
      setLocation({
        city: null,
        region: null,
        country: null,
        approximate: true,
        status: 'unavailable',
        message: 'Location service unavailable',
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchLocation();
  }, [fetchLocation]);

  const value = {
    location,
    loading,
    error,
    refreshLocation: fetchLocation,
  };

  return <LocationContext.Provider value={value}>{children}</LocationContext.Provider>;
}

export function useLocation() {
  const context = useContext(LocationContext);
  if (!context) {
    throw new Error('useLocation must be used within a LocationProvider');
  }
  return context;
}
