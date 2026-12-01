import React, { createContext, useContext, useState } from 'react';
import { DemoRole } from '../types';

interface DemoUserProfile {
  role: DemoRole;
  name: string;
  label: string;
}

export const DEMO_PROFILES: Record<DemoRole, DemoUserProfile> = {
  REQUESTER: {
    role: 'REQUESTER',
    name: 'Ananya Sharma',
    label: 'Requester (Engineering)',
  },
  PROCUREMENT_MANAGER: {
    role: 'PROCUREMENT_MANAGER',
    name: 'Vikram Mehta',
    label: 'Procurement Manager',
  },
  ADMIN: {
    role: 'ADMIN',
    name: 'Priya Nair',
    label: 'Administrator (Finance & Ops)',
  },
};

interface DemoContextValue {
  role: DemoRole;
  userName: string;
  setRole: (role: DemoRole) => void;
}

const DemoContext = createContext<DemoContextValue>({
  role: 'PROCUREMENT_MANAGER',
  userName: DEMO_PROFILES.PROCUREMENT_MANAGER.name,
  setRole: () => {},
});

export const DemoProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [role, setRoleState] = useState<DemoRole>(() => {
    const saved = localStorage.getItem('procureflow_demo_role') as DemoRole | null;
    return saved && DEMO_PROFILES[saved] ? saved : 'PROCUREMENT_MANAGER';
  });

  const setRole = (newRole: DemoRole) => {
    setRoleState(newRole);
    localStorage.setItem('procureflow_demo_role', newRole);
  };

  return (
    <DemoContext.Provider
      value={{
        role,
        userName: DEMO_PROFILES[role].name,
        setRole,
      }}
    >
      {children}
    </DemoContext.Provider>
  );
};

export const useDemoRole = () => useContext(DemoContext);
