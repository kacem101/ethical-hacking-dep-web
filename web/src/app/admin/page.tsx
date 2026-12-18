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
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") {
      void loadAdmin();
    }
  }, [user, loadAdmin]);

  if (!user || user.role !== "admin") {
    return (
      <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
        <p className="text-sm text-[var(--eh-text-secondary)]">
          Sign in with an Admin account (or run <code className="font-mono-data">ehtui</code>) to manage range nodes.
        </p>
      </div>
    );
  }

  const handleSync = async () => {
    const res = await apiFetch<{ topicsSynced: number; challengesSynced: number }>("/api/v1/admin/sync", {
      method: "POST",
    });
    setStatusMsg(`Synced ${res.topicsSynced} topics and ${res.challengesSynced} challenges.`);
    await loadAdmin();
  };

  const handleReap = async () => {
    await apiFetch("/api/v1/admin/reap", { method: "POST" });
    setStatusMsg("Reconciled Caddy routes and reaped expired instances.");
    await loadAdmin();
  };

  const handleStopInstance = async (id: string) => {
    await apiFetch(`/api/v1/instances/${id}`, { method: "DELETE" });
    await loadAdmin();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Maintainer Console</h1>
          <p className="mt-1 text-sm text-[var(--eh-text-tertiary)]">
            Cluster health, content repo sync, Caddy route reconciliation, and active lab instances.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleSync()}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-3.5 text-xs font-medium"
          >
            <RefreshCw className="size-3.5 text-[var(--eh-accent)]" />
            <span>Sync Content</span>
          </button>
          <button
            type="button"
            onClick={() => void handleReap()}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[var(--eh-accent)] px-3.5 text-xs font-semibold text-slate-950"
          >
            <span>Reconcile &amp; Reap</span>
          </button>
        </div>
      </div>

      {statusMsg && (
        <p className="rounded-lg border border-emerald-500/30 bg-emerald-950/40 px-3 py-2 text-xs text-emerald-200">
          {statusMsg}
        </p>
      )}

      {health && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">PostgreSQL</div>
            <div className="mt-1 font-mono-data text-base font-semibold">
              {health.databaseOk ? "ONLINE" : "ERROR"}
            </div>
          </div>
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">Caddy Unix Socket</div>
            <div className="mt-1 font-mono-data text-base font-semibold">
              {health.caddyOk ? "SYNCED" : "UNREACHABLE"}
            </div>
          </div>
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">Active Capacity</div>
            <div className="mt-1 font-mono-data text-base font-semibold">
              {health.activeInstances} / {health.maxTotalActiveLabs}
            </div>
          </div>
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4 text-xs">
            <div className="text-[var(--eh-text-tertiary)]">K3s &amp; Exposure</div>
            <div className="mt-1 font-mono-data text-base font-semibold">
              {health.k3sEnabled ? "K3S ON" : "DOCKER"} · {health.exposureMode}
            </div>
          </div>
        </div>
      )}

      <section className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
        <h2 className="mb-3 text-base font-semibold">Active Lab Instances</h2>
        {instances.length === 0 ? (
          <p className="text-xs text-[var(--eh-text-tertiary)]">No active lab containers or pods running.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--eh-border)] text-[var(--eh-text-tertiary)]">
                  <th className="py-2 pr-4">ShortID</th>
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Challenge</th>
                  <th className="py-2 pr-4">Driver</th>
                  <th className="py-2 pr-4">Origin</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--eh-border)] font-mono-data">
                {instances.map((i) => (
                  <tr key={i.id}>
                    <td className="py-2.5 pr-4 text-[var(--eh-accent)]">{i.shortId}</td>
                    <td className="py-2.5 pr-4 font-sans">{i.username}</td>
                    <td className="py-2.5 pr-4">{i.challengeId}</td>
                    <td className="py-2.5 pr-4 uppercase">{i.driver}</td>
                    <td className="py-2.5 pr-4">{i.accessUrl}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => void handleStopInstance(i.id)}
                        aria-label={`Stop ${i.shortId}`}
                        className="inline-flex min-h-9 items-center gap-1 rounded border border-red-500/40 bg-red-950/40 px-2.5 text-xs text-red-200 hover:bg-red-900/50"
                      >
                        <Trash2 className="size-3.5" />
                        <span>Stop</span>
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
