import React, { createContext, useContext, useState, useEffect } from 'react';

const AuthContext = createContext(null);

const STORAGE_KEY = 'kisan_demo_user';

export const DEMO_PROFILES = {
  farmer: {
    id: 'demo-farmer-01',
    name: 'Ramesh Patel',
    role: 'Farmer (Demo)',
    avatar: '👨‍🌾',
    isAnalyst: false,
    isDemo: true,
  },
  analyst: {
    id: 'demo-analyst-01',
    name: 'Dr. Sunita Sharma',
    role: 'Market Analyst (Demo)',
    avatar: '📊',
    isAnalyst: true,
    isDemo: true,
  },
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const stored = sessionStorage.getItem(STORAGE_KEY);
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  });

  const isAnalyst = Boolean(user?.isAnalyst || user?.role?.toLowerCase().includes('analyst'));

  const loginAsDemo = (demoProfile = {}) => {
    const isTargetAnalyst = Boolean(
      demoProfile.isAnalyst || (demoProfile.role && demoProfile.role.toLowerCase().includes('analyst'))
    );
    const defaults = isTargetAnalyst ? DEMO_PROFILES.analyst : DEMO_PROFILES.farmer;

    const profile = {
      name: demoProfile.name || defaults.name,
      role: demoProfile.role || defaults.role,
      avatar: demoProfile.avatar || defaults.avatar,
      id: demoProfile.id || defaults.id,
      loginTime: new Date().toISOString(),
      isDemo: true,
      isAnalyst: isTargetAnalyst,
    };

    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
    } catch (e) {
      console.warn('sessionStorage unavailable', e);
    }
    setUser(profile);
    return profile;
  };

  const switchRole = (targetRole) => {
    const target = targetRole === 'analyst' ? DEMO_PROFILES.analyst : DEMO_PROFILES.farmer;
    return loginAsDemo(target);
  };

  const logout = () => {
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch (e) {
      console.warn('sessionStorage error', e);
    }
    setUser(null);
  };

  const value = {
    user,
    isAuthenticated: !!user,
    isAnalyst,
    loginAsDemo,
    switchRole,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
