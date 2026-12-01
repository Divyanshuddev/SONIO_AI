"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { SystemCapabilities } from "@/types/analysis";

interface StudioContextValue {
  capabilities: SystemCapabilities | null;
}

const StudioContext = createContext<StudioContextValue>({
  capabilities: null,
});

export function StudioProvider({ children }: { children: React.ReactNode }) {
  const [capabilities, setCapabilities] = useState<SystemCapabilities | null>(
    null
  );

  useEffect(() => {
    let active = true;
    api
      .getCapabilities()
      .then((caps) => {
        if (active) setCapabilities(caps);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  return (
    <StudioContext.Provider value={{ capabilities }}>
      {children}
    </StudioContext.Provider>
  );
}

export function useStudio() {
  return useContext(StudioContext);
}
