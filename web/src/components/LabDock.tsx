"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import * as AlertDialog from "@radix-ui/react-alert-dialog";
import { Check, Clock, Copy, ExternalLink, Flag, Lightbulb, Play, Plus, Square } from "lucide-react";
import {
  API_BASE,
  apiFetch,
  ApiProblemError,
  ChallengeDetail,
  LabInstance,
} from "@/lib/api";
import {
  challengeSolveMeta,
  difficultyBadgeClass,
  driverBadgeClass,
  formatCountdown,
  writeupMeta,
} from "@/lib/semantic";
import { useActiveInstances } from "./ActiveInstancesProvider";
import { useAuth } from "./AuthProvider";
import { WriteupModal } from "./WriteupModal";

export function LabDock({
  challenge,
  onUpdated,
}: {
  challenge: ChallengeDetail;
  onUpdated: () => Promise<void> | void;
}) {
  const { user, openAuthModal } = useAuth();
  const { refreshInstances } = useActiveInstances();
  const [instance, setInstance] = useState<LabInstance | null>(challenge.activeInstance ?? null);
  const [launching, setLaunching] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [stopDialogOpen, setStopDialogOpen] = useState(false);
  const [events, setEvents] = useState<string[]>([]);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [flagInput, setFlagInput] = useState("");
  const [flagFeedback, setFlagFeedback] = useState<{ ok: boolean; msg: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    setInstance(challenge.activeInstance ?? null);
    setFlagFeedback(null);
    setError(null);
  }, [challenge]);

  useEffect(() => {
    if (!instance || instance.status !== "running") return;
    const id = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(id);
  }, [instance]);

  useEffect(() => {
    if (!instance || instance.status !== "running") return;
    const es = new EventSource(`${API_BASE}/api/v1/instances/${instance.id}/events`, {
      withCredentials: true,
    });
    const handler = (ev: MessageEvent) => {
      try {
        const parsed = JSON.parse(ev.data) as { message?: string; status?: string };
        if (parsed.message) {
          setEvents((prev) => [...prev.slice(-24), parsed.message!]);
        }
        if (parsed.status === "expired") {
          setInstance(null);
          void refreshInstances();
        }
      } catch {
        setEvents((prev) => [...prev.slice(-24), ev.data]);
      }
    };
    es.addEventListener("lab", handler);
    es.addEventListener("log", handler);
    es.onerror = () => {
      es.close();
    };
    return () => es.close();
  }, [instance, refreshInstances]);

  const remainingLabel = useMemo(() => {
    if (!instance) return "--:--";
    return formatCountdown(instance.expiresAtUtc, nowMs);
  }, [instance, nowMs]);

  const copyText = (key: string, val: string) => {
    void navigator.clipboard.writeText(val);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const handleLaunch = async () => {
    if (!user) {
      openAuthModal();
      return;
    }
    setError(null);
    setLaunching(true);
    setEvents(["Requesting isolated lab environment..."]);
    try {
      const created = await apiFetch<LabInstance>(`/api/v1/challenges/${challenge.id}/instances`, {
        method: "POST",
      });
      setInstance(created);
      await refreshInstances();
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Unable to launch lab.");
    } finally {
      setLaunching(false);
    }
  };

  const handleExtend = async () => {
    if (!instance) return;
    try {
      const updated = await apiFetch<LabInstance>(`/api/v1/instances/${instance.id}/extend`, { method: "POST" });
      setInstance(updated);
      await refreshInstances();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail : "Failed to extend TTL.");
    }
  };

  const handleStop = async () => {
    if (!instance) return;
    setStopping(true);
    try {
      await apiFetch<void>(`/api/v1/instances/${instance.id}`, { method: "DELETE" });
      setInstance(null);
      setEvents([]);
      setStopDialogOpen(false);
      await refreshInstances();
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail : "Failed to stop lab.");
    } finally {
      setStopping(false);
    }
  };

  const handleUnlockHint = async (hintId: string) => {
    if (!user) {
      openAuthModal();
      return;
    }
    try {
      await apiFetch(`/api/v1/challenges/${challenge.id}/hints/${hintId}/unlock`, { method: "POST" });
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail : "Unable to unlock hint.");
    }
  };

  const handleSubmitFlag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      openAuthModal();
      return;
    }
    if (!flagInput.trim()) return;
    setFlagFeedback(null);
    try {
      const res = await apiFetch<{ correct: boolean; message: string }>(
        `/api/v1/challenges/${challenge.id}/submit`,
        {
          method: "POST",
          body: JSON.stringify({ flag: flagInput.trim() }),
        }
      );
      setFlagFeedback({ ok: res.correct, msg: res.message });
      if (res.correct) {
        setFlagInput("");
        await onUpdated();
      }
    } catch (err) {
      setFlagFeedback({
        ok: false,
        msg: err instanceof ApiProblemError ? err.detail || err.title : "Flag check failed.",
      });
    }
  };

  const solveState = challengeSolveMeta(challenge);
  const wuState = writeupMeta(challenge);

  return (
    <div className="space-y-4 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-semibold text-balance text-[var(--eh-text-primary)]">{challenge.title}</h3>
            <span className={`rounded-md border px-2 py-0.5 font-mono-data text-[11px] font-medium ${solveState.badgeClass}`}>
              {solveState.label}
            </span>
            <span className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${wuState.badgeClass}`}>
              {wuState.label}
            </span>
          </div>
          <p className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">{challenge.summary}</p>
        </div>

        <WriteupModal
          challengeId={challenge.id}
          challengeTitle={challenge.title}
          isSolved={challenge.isSolved}
          alreadyRevealed={challenge.writeupRevealed}
          hasWriteup={challenge.hasWriteup ?? true}
          studyNotesCount={challenge.studyNotesCount ?? 0}
          onRevealed={onUpdated}
        />
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--eh-text-tertiary)]">
        <span className={`rounded border px-2 py-1 font-mono-data uppercase ${driverBadgeClass(challenge.driver)}`}>
          {challenge.driver}
        </span>
        <span className="rounded border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2 py-1 font-mono-data text-[var(--eh-text-secondary)]">
          {challenge.points} pts
        </span>
        <span className={`rounded border px-2 py-1 capitalize ${difficultyBadgeClass(challenge.difficulty)}`}>
          {challenge.difficulty}
        </span>
        {challenge.tags.map((t) => (
          <Link
            key={t}
            href={`/?tags=${encodeURIComponent(t)}`}
            className="rounded border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2 py-1 font-mono-data text-sky-300/90 transition-colors hover:border-sky-500/40 hover:bg-sky-950/35"
          >
            #{t}
          </Link>
        ))}
      </div>

      {!instance ? (
        <div className="rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] p-4">
          <p className="text-xs text-[var(--eh-text-tertiary)] text-pretty">
            Launches an isolated {challenge.driver.toUpperCase()} environment ({challenge.ttlMinutes} min TTL) with
            per-session dynamic flag delivery.
          </p>
          <button
            type="button"
            onClick={() => void handleLaunch()}
            disabled={launching}
            className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-lg bg-[var(--eh-cta-bg)] px-4 text-sm font-semibold text-[var(--eh-cta-fg)] transition-colors hover:bg-[var(--eh-cta-hover)] disabled:opacity-50 active:scale-[0.98]"
          >
            <Play className="size-4" />
            <span>{launching ? "Provisioning lab..." : "Launch Lab Instance"}</span>
          </button>
        </div>
      ) : (
        <div className="space-y-3 rounded-lg border border-teal-500/35 bg-[var(--eh-inset)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-teal-400 opacity-75" />
                <span className="relative inline-flex size-2 rounded-full bg-teal-400" />
              </span>
              <span className="font-mono-data text-xs font-semibold text-teal-300">
                RUNNING · {instance.shortId}
              </span>
            </div>
            <div className="flex items-center gap-1.5 font-mono-data text-xs text-amber-300">
              <Clock className="size-3.5" />
              <span>TTL {remainingLabel}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-2">
            <a
              href={instance.accessUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 font-mono-data text-xs text-teal-300 hover:underline"
            >
              <span>{instance.accessUrl}</span>
              <ExternalLink className="size-3.5" />
            </a>
            <button
              type="button"
              onClick={() => copyText("url", instance.accessUrl)}
              aria-label="Copy target URL"
              className="inline-flex min-h-9 items-center gap-1 rounded px-2 text-xs text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
            >
              {copiedKey === "url" ? <Check className="size-3.5 text-[var(--eh-accent)]" /> : <Copy className="size-3.5" />}
              <span>{copiedKey === "url" ? "Copied" : "Copy"}</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-2">
            <code className="truncate font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
              curl -H &quot;Host: {instance.hostHeader}&quot; http://127.0.0.1:8080/
            </code>
            <button
              type="button"
              onClick={() => copyText("curl", `curl -H "Host: ${instance.hostHeader}" http://127.0.0.1:8080/`)}
              aria-label="Copy CLI curl command"
              className="inline-flex min-h-9 items-center gap-1 rounded px-2 text-xs text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
            >
              {copiedKey === "curl" ? <Check className="size-3.5 text-[var(--eh-accent)]" /> : <Copy className="size-3.5" />}
              <span>CLI</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handleExtend()}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-3 text-xs font-medium text-[var(--eh-text-primary)] hover:bg-[#1d2635]"
            >
              <Plus className="size-3.5" />
              <span>Extend +30m</span>
            </button>

            <AlertDialog.Root open={stopDialogOpen} onOpenChange={setStopDialogOpen}>
              <AlertDialog.Trigger asChild>
                <button
                  type="button"
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-red-500/40 bg-red-950/40 px-3 text-xs font-medium text-red-200 hover:bg-red-900/50"
                >
                  <Square className="size-3.5" />
                  <span>Stop Lab</span>
                </button>
              </AlertDialog.Trigger>
              <AlertDialog.Portal>
                <AlertDialog.Overlay className="fixed inset-0 z-40 bg-black/75" />
                <AlertDialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-sm -translate-x-1/2 -translate-y-1/2 rounded-xl border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] p-5 shadow-xl">
                  <AlertDialog.Title className="text-base font-semibold">Stop lab instance?</AlertDialog.Title>
                  <AlertDialog.Description className="mt-1.5 text-xs text-[var(--eh-text-tertiary)] text-pretty">
                    Tearing down {instance.shortId} destroys container/namespace state and invalidates its dynamic flag.
                  </AlertDialog.Description>
                  <div className="mt-4 flex justify-end gap-2">
                    <AlertDialog.Cancel asChild>
                      <button
                        type="button"
                        className="min-h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-3 text-xs font-medium"
                      >
                        Keep running
                      </button>
                    </AlertDialog.Cancel>
                    <AlertDialog.Action asChild>
                      <button
                        type="button"
                        disabled={stopping}
                        onClick={() => void handleStop()}
                        className="min-h-10 rounded-lg bg-red-600 px-3 text-xs font-semibold text-white hover:bg-red-500"
                      >
                        {stopping ? "Stopping..." : "Stop & Clean"}
                      </button>
                    </AlertDialog.Action>
                  </div>
                </AlertDialog.Content>
              </AlertDialog.Portal>
            </AlertDialog.Root>
          </div>

          {events.length > 0 && (
            <div className="max-h-28 overflow-y-auto rounded border border-[var(--eh-border)] bg-[var(--eh-canvas)] p-2 font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
              {events.map((line, idx) => (
                <div key={idx}>{line}</div>
              ))}
            </div>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="rounded-lg border border-red-500/30 bg-red-950/40 px-3 py-2 text-xs text-red-200">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmitFlag} className="flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={flagInput}
          onChange={(e) => setFlagInput(e.target.value)}
          placeholder="EH{enter_captured_flag}"
          className="h-11 flex-1 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 font-mono-data text-sm text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
        />
        <button
          type="submit"
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-4 text-sm font-semibold text-[var(--eh-text-primary)] hover:bg-[#1e2736]"
        >
          <Flag className="size-4 text-[var(--eh-accent)]" />
          <span>Submit Flag</span>
        </button>
      </form>

      {flagFeedback && (
        <p
          role="status"
          className={`rounded-lg border px-3 py-2 text-xs ${
            flagFeedback.ok
              ? "border-emerald-500/40 bg-emerald-950/40 text-emerald-200"
              : "border-amber-500/40 bg-amber-950/40 text-amber-200"
          }`}
        >
          {flagFeedback.msg}
        </p>
      )}

      {challenge.hints.length > 0 && (
        <div className="space-y-2 border-t border-[var(--eh-border)] pt-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--eh-text-secondary)]">
            <Lightbulb className="size-3.5 text-[var(--eh-warning)]" />
            <span>Hints</span>
          </div>
          <div className="space-y-2">
            {challenge.hints.map((h) => (
              <div
                key={h.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 py-2 text-xs"
              >
                {h.unlocked ? (
                  <span className="text-[var(--eh-text-secondary)]">{h.text}</span>
                ) : (
                  <>
                    <span className="text-[var(--eh-text-tertiary)]">
                      Hint locked ({h.costPoints} pts deduction if unlocked)
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleUnlockHint(h.id)}
                      className="min-h-8 rounded border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-2.5 text-xs font-medium text-[var(--eh-text-primary)] hover:bg-[#1e2736]"
                    >
                      Unlock hint
                    </button>
                  </>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
