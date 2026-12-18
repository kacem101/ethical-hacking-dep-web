"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, UserInstancesResponse, UserLabInstance } from "@/lib/api";
import { useAuth } from "./AuthProvider";

interface ActiveInstancesContextValue {
  instances: UserLabInstance[];
  activeCount: number;
  maxActiveInstances: number;
  loading: boolean;
  nowMs: number;
  busyId: string | null;
  lastError: string | null;
  refreshInstances: () => Promise<void>;
  extendInstance: (id: string) => Promise<void>;
  stopInstance: (id: string) => Promise<void>;
}

const ActiveInstancesContext = createContext<ActiveInstancesContextValue | undefined>(undefined);

export function useActiveInstances(): ActiveInstancesContextValue {
  const ctx = useContext(ActiveInstancesContext);
  if (!ctx) {
    throw new Error("useActiveInstances must be used inside ActiveInstancesProvider");
  }
  return ctx;
}

export function ActiveInstancesProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [instances, setInstances] = useState<UserLabInstance[]>([]);
  const [activeCount, setActiveCount] = useState(0);
  const [maxActiveInstances, setMaxActiveInstances] = useState(2);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const refreshInstances = useCallback(async () => {
    if (!user) {
      setInstances([]);
      setActiveCount(0);
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<UserInstancesResponse>("/api/v1/instances");
      setInstances(res.instances);
      setActiveCount(res.activeCount);
      setMaxActiveInstances(res.maxActiveInstancesPerUser);
      setLastError(null);
    } catch {
      // Preserve last known state if transient failure
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void refreshInstances();
  }, [refreshInstances]);

  useEffect(() => {
    if (!user || instances.length === 0) return;
    const tick = setInterval(() => setNowMs(Date.now()), 1000);
    const poll = setInterval(() => {
      void refreshInstances();
    }, 15000);
    return () => {
      clearInterval(tick);
      clearInterval(poll);
    };
  }, [user, instances.length, refreshInstances]);

  const extendInstance = useCallback(
    async (id: string) => {
      setBusyId(id);
      setLastError(null);
      try {
        await apiFetch(`/api/v1/instances/${id}/extend`, { method: "POST" });
        await refreshInstances();
      } catch (err) {
        setLastError(err instanceof Error ? err.message : "Failed to extend lab TTL.");
      } finally {
        setBusyId(null);
      }
    },
    [refreshInstances]
  );

  const stopInstance = useCallback(
    async (id: string) => {
      setBusyId(id);
      setLastError(null);
      try {
        await apiFetch<void>(`/api/v1/instances/${id}`, { method: "DELETE" });
        await refreshInstances();
      } catch (err) {
        setLastError(err instanceof Error ? err.message : "Failed to stop lab instance.");
      } finally {
        setBusyId(null);
      }
    },
    [refreshInstances]
  );

  return (
    <ActiveInstancesContext.Provider
      value={{
        instances,
        activeCount,
        maxActiveInstances,
        loading,
        nowMs,
        busyId,
        lastError,
        refreshInstances,
        extendInstance,
        stopInstance,
      }}
    >
      {children}
    </ActiveInstancesContext.Provider>
  );
}
