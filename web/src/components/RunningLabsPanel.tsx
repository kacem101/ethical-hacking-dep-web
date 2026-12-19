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
    try {
      await stopInstance(id);
      if (onChanged) await onChanged();
    } finally {
      setConfirmStopId(null);
    }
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
        className="eh-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs"
      >
        <div className="flex items-start gap-2.5 text-[var(--eh-text-tertiary)]">
          <Activity className="mt-0.5 size-4 shrink-0 text-[var(--eh-text-muted)]" aria-hidden="true" />
          <span className="leading-relaxed">
            <strong className="font-semibold text-[var(--eh-text-secondary)]">Running Labs:</strong>{" "}
            <span className="font-mono-data">0 / {maxActiveInstances}</span> active slots used. Launch any
            lab inside a topic workspace to track live URLs and TTL here.
          </span>
        </div>
        <button
          type="button"
          onClick={() => void refreshInstances()}
          className="eh-btn eh-btn-ghost eh-btn-sm"
        >
          <RefreshCw className={`size-3 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </section>
    );
  }

  return (
    <section
      aria-label="Running lab instances"
      className="eh-panel eh-edge-live space-y-3 p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="eh-live-dot text-[var(--eh-live-fg)]" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-[var(--eh-text-primary)]">Your Running Lab Instances</h2>
          <span className="eh-badge eh-badge-live">
            {activeCount} / {maxActiveInstances} active
          </span>
          {activeCount >= maxActiveInstances && (
            <span className="eh-badge eh-badge-warn">Quota full — stop a lab to launch another</span>
          )}
        </div>
        <button
          type="button"
          onClick={() => void refreshInstances()}
          className="eh-btn eh-btn-ghost eh-btn-sm"
        >
          <RefreshCw className={`size-3 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>

      {lastError && (
        <p role="alert" className="eh-alert eh-alert-danger">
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
              className="eh-panel-inset eh-edge-left-live flex flex-col justify-between gap-3 p-3.5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                    className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--eh-text-primary)] hover:text-[var(--eh-live-fg)]"
                  >
                    <span>{inst.challengeTitle}</span>
                    <ArrowUpRight className="size-3.5" aria-hidden="true" />
                  </Link>
                  <span className={driverBadgeClass(inst.driver)}>{inst.driver}</span>
                  <span className="eh-badge eh-badge-live uppercase">
                    {inst.status} · {inst.shortId}
                  </span>
                </div>
                <div className="flex items-center gap-1 font-mono-data text-xs text-[var(--eh-warning-fg)]">
                  <Clock className="size-3.5" aria-hidden="true" />
                  <span>{formatCountdown(inst.expiresAtUtc, nowMs)}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-2.5 py-1.5">
                <a
                  href={inst.accessUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-w-0 items-center gap-1.5 font-mono-data text-xs text-[var(--eh-live-fg)] hover:underline"
                >
                  <span className="truncate">{inst.accessUrl}</span>
                  <ExternalLink className="size-3 shrink-0" aria-hidden="true" />
                </a>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => copyText(`url-${inst.id}`, inst.accessUrl)}
                    className="eh-btn eh-btn-ghost eh-btn-xs"
                  >
                    {copiedId === `url-${inst.id}` ? (
                      <Check className="size-3 text-[var(--eh-accent)]" aria-hidden="true" />
                    ) : (
                      <Copy className="size-3" aria-hidden="true" />
                    )}
                    <span>{copiedId === `url-${inst.id}` ? "Copied" : "URL"}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      copyText(`cli-${inst.id}`, `curl -H "Host: ${inst.hostHeader}" http://127.0.0.1:8080/`)
                    }
                    className="eh-btn eh-btn-ghost eh-btn-xs"
                  >
                    {copiedId === `cli-${inst.id}` ? (
                      <Check className="size-3 text-[var(--eh-accent)]" aria-hidden="true" />
                    ) : (
                      <Copy className="size-3" aria-hidden="true" />
                    )}
                    <span>{copiedId === `cli-${inst.id}` ? "Copied" : "curl"}</span>
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <Link
                  href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                  className="text-[11px] font-medium text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
                >
                  Submit Flag / Console &rarr;
                </Link>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleExtend(inst.id)}
                    className="eh-btn eh-btn-secondary eh-btn-sm"
                  >
                    <Plus className="size-3" aria-hidden="true" />
                    <span>+30m</span>
                  </button>
                  {isConfirming ? (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleStop(inst.id)}
                        className="eh-btn eh-btn-danger-solid eh-btn-sm"
                      >
                        {isBusy ? "Stopping..." : "Confirm Stop"}
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setConfirmStopId(null)}
                        className="eh-btn eh-btn-ghost eh-btn-sm"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => setConfirmStopId(inst.id)}
                      className="eh-btn eh-btn-danger eh-btn-sm"
                    >
                      <Square className="size-3" aria-hidden="true" />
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
