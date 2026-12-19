"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Trash2 } from "lucide-react";
import { AdminHealth, AdminInstance, apiFetch, ApiProblemError } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";

export default function AdminConsolePage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<AdminHealth | null>(null);
  const [instances, setInstances] = useState<AdminInstance[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [statusIsError, setStatusIsError] = useState(false);
  const [busyInstanceId, setBusyInstanceId] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [reaping, setReaping] = useState(false);

  const loadAdmin = useCallback(async () => {
    try {
      const [h, list] = await Promise.all([
        apiFetch<AdminHealth>("/api/v1/admin/health"),
        apiFetch<AdminInstance[]>("/api/v1/admin/instances"),
      ]);
      setHealth(h);
      setInstances(list);
    } catch (err) {
      setStatusMsg(err instanceof ApiProblemError ? err.detail || err.title : "Admin access required.");
      setStatusIsError(true);
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") {
      void loadAdmin();
    }
  }, [user, loadAdmin]);

  if (!user || user.role !== "admin") {
    return (
      <div className="eh-panel p-8 text-center">
        <p className="text-sm leading-relaxed text-[var(--eh-text-secondary)]">
          Sign in with an Admin account (or run <code className="eh-code-inline">ehtui</code>) to manage range nodes.
        </p>
      </div>
    );
  }

  const handleSync = async () => {
    setStatusIsError(false);
    setSyncing(true);
    try {
      const res = await apiFetch<{ topicsSynced: number; challengesSynced: number }>("/api/v1/admin/sync", {
        method: "POST",
      });
      setStatusMsg(`Synced ${res.topicsSynced} topics and ${res.challengesSynced} challenges.`);
      await loadAdmin();
    } catch (err) {
      setStatusIsError(true);
      setStatusMsg(err instanceof ApiProblemError ? err.detail || err.title : "Content sync failed.");
    } finally {
      setSyncing(false);
    }
  };

  const handleReap = async () => {
    setStatusIsError(false);
    setReaping(true);
    try {
      await apiFetch("/api/v1/admin/reap", { method: "POST" });
      setStatusMsg("Reconciled Caddy routes and reaped expired instances.");
      await loadAdmin();
    } catch (err) {
      setStatusIsError(true);
      setStatusMsg(err instanceof ApiProblemError ? err.detail || err.title : "Reap and reconciliation failed.");
    } finally {
      setReaping(false);
    }
  };

  const handleStopInstance = async (id: string) => {
    setStatusIsError(false);
    setBusyInstanceId(id);
    try {
      await apiFetch<void>(`/api/v1/instances/${id}`, { method: "DELETE" });
      setStatusMsg("Stopped lab instance and reconciled routes.");
      await loadAdmin();
    } catch (err) {
      setStatusIsError(true);
      setStatusMsg(err instanceof ApiProblemError ? err.detail || err.title : "Failed to stop lab instance.");
    } finally {
      setBusyInstanceId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
            Maintainer Console
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
            Cluster health, content repo sync, Caddy route reconciliation, and active lab instances.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleSync()}
            disabled={syncing}
            className="eh-btn eh-btn-secondary gap-1.5"
          >
            <RefreshCw className={`size-3.5 text-[var(--eh-accent)] ${syncing ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>{syncing ? "Syncing..." : "Sync Content"}</span>
          </button>
          <button
            type="button"
            onClick={() => void handleReap()}
            disabled={reaping}
            className="eh-btn eh-btn-primary"
          >
            <span>{reaping ? "Reconciling..." : "Reconcile & Reap"}</span>
          </button>
        </div>
      </div>

      {statusMsg && (
        <p
          role={statusIsError ? "alert" : "status"}
          className={`eh-alert ${statusIsError ? "eh-alert-danger" : "eh-alert-success"}`}
        >
          {statusMsg}
        </p>
      )}

      {health && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="eh-panel p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">PostgreSQL</div>
            <div
              className={`mt-1 font-mono-data text-base font-semibold ${
                health.databaseOk ? "eh-text-success" : "eh-text-danger"
              }`}
            >
              {health.databaseOk ? "ONLINE" : "ERROR"}
            </div>
          </div>
          <div className="eh-panel p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">Caddy Unix Socket</div>
            <div
              className={`mt-1 font-mono-data text-base font-semibold ${
                health.caddyOk ? "eh-text-success" : "eh-text-danger"
              }`}
            >
              {health.caddyOk ? "SYNCED" : "UNREACHABLE"}
            </div>
          </div>
          <div className="eh-panel p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">Active Capacity</div>
            <div className="mt-1 font-mono-data text-base font-semibold eh-text-info">
              {health.activeInstances} / {health.maxTotalActiveLabs}
            </div>
          </div>
          <div className="eh-panel p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">K3s &amp; Exposure</div>
            <div className="mt-1 font-mono-data text-base font-semibold text-[var(--eh-text-primary)]">
              {health.k3sEnabled ? "K3S ON" : "DOCKER"} · {health.exposureMode}
            </div>
          </div>
        </div>
      )}

      <section className="eh-panel p-5">
        <h2 className="mb-3 text-base font-semibold text-[var(--eh-text-primary)]">Active Lab Instances</h2>
        {instances.length === 0 ? (
          <p className="text-xs text-[var(--eh-text-tertiary)]">No active lab containers or pods running.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--eh-border)] text-[var(--eh-text-tertiary)]">
                  <th className="py-2 pr-4 font-medium">ShortID</th>
                  <th className="py-2 pr-4 font-medium">User</th>
                  <th className="py-2 pr-4 font-medium">Challenge</th>
                  <th className="py-2 pr-4 font-medium">Driver</th>
                  <th className="py-2 pr-4 font-medium">Origin</th>
                  <th className="py-2 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--eh-border)] font-mono-data">
                {instances.map((i) => (
                  <tr key={i.id}>
                    <td className="py-2.5 pr-4 eh-text-accent">{i.shortId}</td>
                    <td className="py-2.5 pr-4 font-sans text-[var(--eh-text-primary)]">{i.username}</td>
                    <td className="py-2.5 pr-4">{i.challengeId}</td>
                    <td className="py-2.5 pr-4 uppercase">{i.driver}</td>
                    <td className="py-2.5 pr-4">{i.accessUrl}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        disabled={busyInstanceId === i.id}
                        onClick={() => void handleStopInstance(i.id)}
                        aria-label={`Stop ${i.shortId}`}
                        className="eh-btn eh-btn-danger eh-btn-xs"
                      >
                        <Trash2 className="size-3.5" aria-hidden="true" />
                        <span>{busyInstanceId === i.id ? "Stopping..." : "Stop"}</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
