"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Check,
  Clock,
  Copy,
  ExternalLink,
  Plus,
  RefreshCw,
  Square,
} from "lucide-react";
import { driverBadgeClass, formatCountdown } from "@/lib/semantic";
import { useActiveInstances } from "./ActiveInstancesProvider";
import { useAuth } from "./AuthProvider";

export function RunningLabsPanel({
  onChanged,
  compactWhenEmpty = false,
}: {
  onChanged?: () => Promise<void> | void;
  compactWhenEmpty?: boolean;
}) {
  const { user } = useAuth();
  const {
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
  } = useActiveInstances();
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [confirmStopId, setConfirmStopId] = useState<string | null>(null);

  if (!user) return null;

  const copyText = (key: string, value: string) => {
    void navigator.clipboard.writeText(value);
    setCopiedId(key);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleStop = async (id: string) => {
    await stopInstance(id);
    setConfirmStopId(null);
    if (onChanged) await onChanged();
  };

  const handleExtend = async (id: string) => {
    await extendInstance(id);
    if (onChanged) await onChanged();
  };

  if (instances.length === 0) {
    if (compactWhenEmpty) return null;
    return (
      <section
        aria-label="Running lab instances"
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-4 py-3 text-xs"
      >
        <div className="flex items-center gap-2.5 text-[var(--eh-text-tertiary)]">
          <Activity className="size-4 text-[var(--eh-text-muted)]" />
          <span>
            <strong className="font-semibold text-[var(--eh-text-secondary)]">Running Labs:</strong>{" "}
            <span className="font-mono-data">0 / {maxActiveInstances}</span> active slots used. Launch any lab inside a
            topic workspace to track live URLs and TTL here.
          </span>
        </div>
        <button
          type="button"
          onClick={() => void refreshInstances()}
          className="inline-flex min-h-8 items-center gap-1 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2.5 text-[11px] font-medium text-[var(--eh-text-secondary)] hover:border-[var(--eh-border-strong)]"
        >
          <RefreshCw className={`size-3 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </section>
    );
  }

  return (
    <section
      aria-label="Running lab instances"
      className="space-y-3 rounded-xl border border-teal-500/35 bg-[var(--eh-surface-1)] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="relative flex size-2.5">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-teal-400 opacity-75" />
            <span className="relative inline-flex size-2.5 rounded-full bg-teal-400" />
          </span>
          <h2 className="text-sm font-semibold text-[var(--eh-text-primary)]">Your Running Lab Instances</h2>
          <span className="rounded-md border border-teal-500/35 bg-teal-950/50 px-2 py-0.5 font-mono-data text-[11px] font-medium text-teal-300">
            {activeCount} / {maxActiveInstances} active
          </span>
          {activeCount >= maxActiveInstances && (
            <span className="rounded-md border border-amber-500/35 bg-amber-950/45 px-2 py-0.5 text-[11px] font-medium text-amber-300">
              Quota full — stop a lab to launch another
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => void refreshInstances()}
          className="inline-flex min-h-8 items-center gap-1 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2.5 text-[11px] font-medium text-[var(--eh-text-secondary)] hover:border-[var(--eh-border-strong)]"
        >
          <RefreshCw className={`size-3 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </div>

      {lastError && (
        <p role="alert" className="rounded-lg border border-red-500/35 bg-red-950/40 px-3 py-2 text-xs text-red-200">
          {lastError}
        </p>
      )}

      <div className="grid gap-3 md:grid-cols-2">
        {instances.map((inst) => {
          const isBusy = busyId === inst.id;
          const isConfirming = confirmStopId === inst.id;
          return (
            <div
              key={inst.id}
              className="flex flex-col justify-between gap-3 rounded-lg border border-teal-500/25 bg-[var(--eh-inset)] p-3.5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                      className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--eh-text-primary)] hover:text-teal-300"
                    >
                      <span>{inst.challengeTitle}</span>
                      <ArrowUpRight className="size-3.5" />
                    </Link>
                    <span
                      className={`rounded border px-1.5 py-0.5 font-mono-data text-[10px] uppercase ${driverBadgeClass(inst.driver)}`}
                    >
                      {inst.driver}
                    </span>
                    <span className="rounded border border-teal-500/30 bg-teal-950/50 px-1.5 py-0.5 font-mono-data text-[10px] text-teal-300">
                      {inst.status.toUpperCase()} · {inst.shortId}
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-1 font-mono-data text-xs text-amber-300">
                  <Clock className="size-3.5" />
                  <span>{formatCountdown(inst.expiresAtUtc, nowMs)}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-2.5 py-1.5">
                <a
                  href={inst.accessUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-w-0 items-center gap-1.5 truncate font-mono-data text-xs text-teal-300 hover:underline"
                >
                  <span className="truncate">{inst.accessUrl}</span>
                  <ExternalLink className="size-3 shrink-0" />
                </a>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => copyText(`url-${inst.id}`, inst.accessUrl)}
                    className="inline-flex min-h-7 items-center gap-1 rounded px-2 text-[11px] text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
                  >
                    {copiedId === `url-${inst.id}` ? (
                      <Check className="size-3 text-teal-300" />
                    ) : (
                      <Copy className="size-3" />
                    )}
                    <span>{copiedId === `url-${inst.id}` ? "Copied" : "URL"}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      copyText(`cli-${inst.id}`, `curl -H "Host: ${inst.hostHeader}" http://127.0.0.1:8080/`)
                    }
                    className="inline-flex min-h-7 items-center gap-1 rounded px-2 text-[11px] text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
                  >
                    {copiedId === `cli-${inst.id}` ? (
                      <Check className="size-3 text-teal-300" />
                    ) : (
                      <Copy className="size-3" />
                    )}
                    <span>curl</span>
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <Link
                  href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                  className="text-[11px] font-medium text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
                >
                  Submit Flag / Console →
                </Link>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleExtend(inst.id)}
                    className="inline-flex min-h-8 items-center gap-1 rounded-md border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-2.5 text-[11px] font-medium text-[var(--eh-text-secondary)] hover:text-[var(--eh-text-primary)] disabled:opacity-50"
                  >
                    <Plus className="size-3" />
                    <span>+30m</span>
                  </button>
                  {isConfirming ? (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleStop(inst.id)}
                        className="min-h-8 rounded-md bg-red-600 px-2.5 text-[11px] font-semibold text-white hover:bg-red-500 disabled:opacity-50"
                      >
                        {isBusy ? "Stopping..." : "Confirm Stop"}
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmStopId(null)}
                        className="min-h-8 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2 text-[11px] text-[var(--eh-text-tertiary)]"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => setConfirmStopId(inst.id)}
                      className="inline-flex min-h-8 items-center gap-1 rounded-md border border-red-500/35 bg-red-950/40 px-2.5 text-[11px] font-medium text-red-200 hover:bg-red-900/50 disabled:opacity-50"
                    >
                      <Square className="size-3" />
                      <span>Stop</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
