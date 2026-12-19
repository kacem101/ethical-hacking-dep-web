"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import * as AlertDialog from "@radix-ui/react-alert-dialog";
import {
  Check,
  Clock,
  Compass,
  Copy,
  ExternalLink,
  Flag,
  Lightbulb,
  Lock,
  Play,
  Plus,
  Search,
  Square,
} from "lucide-react";
import {
  API_BASE,
  apiFetch,
  ApiProblemError,
  ChallengeDetail,
  ChallengeGuideState,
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
  const [guideState, setGuideState] = useState<ChallengeGuideState | null>(challenge.mindsetGuide ?? null);
  const [guideConfirmOpen, setGuideConfirmOpen] = useState(false);
  const [guideBusy, setGuideBusy] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    setInstance(challenge.activeInstance ?? null);
    setGuideState(challenge.mindsetGuide ?? null);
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
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Failed to extend TTL.");
    }
  };

  const handleStop = async () => {
    if (!instance) return;
    setError(null);
    setStopping(true);
    try {
      await apiFetch<void>(`/api/v1/instances/${instance.id}`, { method: "DELETE" });
      setStopDialogOpen(false);
      setInstance(null);
      setEvents([]);
      await refreshInstances();
      await onUpdated();
    } catch (err) {
      setStopDialogOpen(false);
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Failed to stop lab.");
    } finally {
      setStopping(false);
    }
  };

  const handleUnlockHint = async (hintId: string) => {
    if (!user) {
      openAuthModal();
      return;
    }
    setError(null);
    try {
      await apiFetch(`/api/v1/challenges/${challenge.id}/hints/${hintId}/unlock`, { method: "POST" });
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Unable to unlock hint.");
    }
  };

  const handleEnableGuide = async () => {
    if (!user) {
      openAuthModal();
      return;
    }
    setGuideBusy(true);
    setError(null);
    try {
      const next = await apiFetch<ChallengeGuideState>(`/api/v1/challenges/${challenge.id}/guide/enable`, {
        method: "POST",
      });
      setGuideState(next);
      setGuideConfirmOpen(false);
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Unable to enable Guided Mindset Mode.");
    } finally {
      setGuideBusy(false);
    }
  };

  const handleNextGuideStep = async () => {
    if (!user) {
      openAuthModal();
      return;
    }
    setGuideBusy(true);
    setError(null);
    try {
      const next = await apiFetch<ChallengeGuideState>(`/api/v1/challenges/${challenge.id}/guide/next`, {
        method: "POST",
      });
      setGuideState(next);
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Unable to unlock next reasoning step.");
    } finally {
      setGuideBusy(false);
    }
  };

  const handleSubmitFlag = async (e: FormEvent) => {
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
    <div className="eh-panel space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-semibold text-balance text-[var(--eh-text-primary)]">
              {challenge.title}
            </h3>
            <span className={solveState.badgeClass}>{solveState.label}</span>
            <span className={wuState.badgeClass}>{wuState.label}</span>
          </div>
          <p className="mt-1.5 text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
            {challenge.summary}
          </p>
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
        <span className={`${driverBadgeClass(challenge.driver)} uppercase`}>{challenge.driver}</span>
        <span className="eh-badge eh-badge-neutral">{challenge.points} pts</span>
        <span className={`${difficultyBadgeClass(challenge.difficulty)} capitalize`}>
          {challenge.difficulty}
        </span>
        {challenge.tags.map((t) => (
          <Link
            key={t}
            href={`/?tags=${encodeURIComponent(t)}`}
            className="eh-badge eh-badge-neutral min-h-7 text-[var(--eh-info-fg)] transition-colors hover:border-[var(--eh-info-fg)]"
          >
            #{t}
          </Link>
        ))}
      </div>

      {!instance ? (
        <div className="eh-panel-inset eh-edge-accent p-4">
          <p className="text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
            Launches an isolated {challenge.driver.toUpperCase()} environment ({challenge.ttlMinutes} min TTL)
            with per-session dynamic flag delivery.
          </p>
          <button
            type="button"
            onClick={() => void handleLaunch()}
            disabled={launching}
            className="eh-btn eh-btn-primary mt-3 min-h-11"
          >
            <Play className="size-4" aria-hidden="true" />
            <span>{launching ? "Provisioning lab..." : "Launch Lab Instance"}</span>
          </button>
        </div>
      ) : (
        <div className="eh-panel-inset eh-edge-left-live space-y-3 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="eh-live-dot text-[var(--eh-live-fg)]" aria-hidden="true" />
              <span className="font-mono-data text-xs font-semibold uppercase text-[var(--eh-live-fg)]">
                RUNNING · {instance.shortId}
              </span>
            </div>
            <div className="flex items-center gap-1.5 font-mono-data text-xs text-[var(--eh-warning-fg)]">
              <Clock className="size-3.5" aria-hidden="true" />
              <span>TTL {remainingLabel}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-2">
            <a
              href={instance.accessUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-w-0 items-center gap-1.5 font-mono-data text-xs text-[var(--eh-live-fg)] hover:underline"
            >
              <span className="truncate">{instance.accessUrl}</span>
              <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => copyText("url", instance.accessUrl)}
              aria-label="Copy target URL"
              className="eh-btn eh-btn-ghost eh-btn-xs"
            >
              {copiedKey === "url" ? (
                <Check className="size-3.5 text-[var(--eh-accent)]" aria-hidden="true" />
              ) : (
                <Copy className="size-3.5" aria-hidden="true" />
              )}
              <span>{copiedKey === "url" ? "Copied" : "Copy"}</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-2">
            <code className="min-w-0 truncate font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
              curl -H &quot;Host: {instance.hostHeader}&quot; http://127.0.0.1:8080/
            </code>
            <button
              type="button"
              onClick={() => copyText("curl", `curl -H "Host: ${instance.hostHeader}" http://127.0.0.1:8080/`)}
              aria-label="Copy CLI curl command"
              className="eh-btn eh-btn-ghost eh-btn-xs"
            >
              {copiedKey === "curl" ? (
                <Check className="size-3.5 text-[var(--eh-accent)]" aria-hidden="true" />
              ) : (
                <Copy className="size-3.5" aria-hidden="true" />
              )}
              <span>CLI</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handleExtend()}
              className="eh-btn eh-btn-secondary"
            >
              <Plus className="size-3.5" aria-hidden="true" />
              <span>Extend +30m</span>
            </button>

            <AlertDialog.Root
              open={stopDialogOpen}
              onOpenChange={(nextOpen) => {
                if (!stopping) setStopDialogOpen(nextOpen);
              }}
            >
              <AlertDialog.Trigger asChild>
                <button
                  type="button"
                  disabled={stopping}
                  className="eh-btn eh-btn-danger"
                >
                  <Square className="size-3.5" aria-hidden="true" />
                  <span>{stopping ? "Stopping..." : "Stop Lab"}</span>
                </button>
              </AlertDialog.Trigger>
              <AlertDialog.Portal>
                <AlertDialog.Overlay className="eh-overlay" />
                <AlertDialog.Content className="eh-dialog w-[92vw] max-w-sm p-5">
                  <AlertDialog.Title className="text-base font-semibold text-[var(--eh-text-primary)]">
                    Stop lab instance?
                  </AlertDialog.Title>
                  <AlertDialog.Description className="mt-2 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                    Tearing down {instance.shortId} destroys container/namespace state and invalidates its dynamic
                    flag.
                  </AlertDialog.Description>
                  <div className="mt-4 flex justify-end gap-2">
                    <AlertDialog.Cancel asChild>
                      <button
                        type="button"
                        disabled={stopping}
                        className="eh-btn eh-btn-ghost eh-btn-sm"
                      >
                        Keep running
                      </button>
                    </AlertDialog.Cancel>
                    <AlertDialog.Action asChild>
                      <button
                        type="button"
                        disabled={stopping}
                        onClick={(e) => {
                          e.preventDefault();
                          void handleStop();
                        }}
                        className="eh-btn eh-btn-danger-solid eh-btn-sm"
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
            <div className="max-h-28 overflow-y-auto border border-[var(--eh-border)] bg-[var(--eh-canvas)] p-2 font-mono-data text-[11px] leading-relaxed text-[var(--eh-text-tertiary)]">
              {events.map((line, idx) => (
                <div key={idx}>{line}</div>
              ))}
            </div>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="eh-alert eh-alert-danger">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmitFlag} className="flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={flagInput}
          onChange={(e) => setFlagInput(e.target.value)}
          placeholder="EH{enter_captured_flag}"
          aria-label="Flag value"
          className="eh-input h-11 flex-1 font-mono-data"
        />
        <button type="submit" className="eh-btn eh-btn-secondary min-h-11">
          <Flag className="size-4 text-[var(--eh-accent)]" aria-hidden="true" />
          <span>Submit Flag</span>
        </button>
      </form>

      {flagFeedback && (
        <p role="status" className={`eh-alert ${flagFeedback.ok ? "eh-alert-success" : "eh-alert-warn"}`}>
          {flagFeedback.msg}
        </p>
      )}

      {guideState && guideState.totalCount > 0 && (
        <div className="space-y-3 border-t border-[var(--eh-border)] pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium text-[var(--eh-text-secondary)]">
              <Compass className="size-3.5 text-[var(--eh-info-fg)]" aria-hidden="true" />
              <span>Guided Mindset Mode</span>
              <span className="eh-badge eh-badge-neutral">
                {guideState.mindsetModeActive || challenge.isSolved
                  ? `${guideState.unlockedCount}/${guideState.totalCount} steps`
                  : "Blackbox default"}
              </span>
            </div>

            {!guideState.mindsetModeActive && !challenge.isSolved && (
              <AlertDialog.Root open={guideConfirmOpen} onOpenChange={setGuideConfirmOpen}>
                <AlertDialog.Trigger asChild>
                  <button type="button" className="eh-btn eh-btn-secondary eh-btn-sm">
                    Enable Mindset Coach
                  </button>
                </AlertDialog.Trigger>
                <AlertDialog.Portal>
                  <AlertDialog.Overlay className="eh-overlay" />
                  <AlertDialog.Content className="eh-dialog w-[92vw] max-w-md p-5">
                    <AlertDialog.Title className="text-base font-semibold text-[var(--eh-text-primary)]">
                      Switch to Guided Mindset Mode?
                    </AlertDialog.Title>
                    <AlertDialog.Description className="mt-2 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                      Guided Mindset unlocks progressive Recon, Search Keyword, and Hypothesis checkpoints without
                      spoiling solutions. Completing this lab after activating coaching records a{" "}
                      <strong className="text-[var(--eh-text-secondary)]">Guided Solve</strong>.
                    </AlertDialog.Description>
                    <div className="mt-4 flex justify-end gap-2">
                      <AlertDialog.Cancel asChild>
                        <button type="button" className="eh-btn eh-btn-ghost eh-btn-sm">
                          Stay Blackbox
                        </button>
                      </AlertDialog.Cancel>
                      <AlertDialog.Action asChild>
                        <button
                          type="button"
                          disabled={guideBusy}
                          onClick={() => void handleEnableGuide()}
                          className="eh-btn eh-btn-primary eh-btn-sm"
                        >
                          {guideBusy ? "Enabling..." : "Unlock Step 1"}
                        </button>
                      </AlertDialog.Action>
                    </div>
                  </AlertDialog.Content>
                </AlertDialog.Portal>
              </AlertDialog.Root>
            )}
          </div>

          {!guideState.mindsetModeActive && !challenge.isSolved ? (
            <p className="text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
              Explore headers, JS bundles, and responses independently first — or activate Guided Mindset Mode
              for non-spoiler research prompts ({guideState.totalCount} phases).
            </p>
          ) : (
            <div className="space-y-2">
              {guideState.steps.map((step, idx) => (
                <div
                  key={step.id}
                  className="border border-[var(--eh-border)] bg-[var(--eh-inset)] p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="eh-badge eh-badge-info uppercase">
                        {idx + 1}. {step.phase}
                      </span>
                      <span className="font-semibold text-[var(--eh-text-primary)]">{step.title}</span>
                    </div>
                    {!step.unlocked && (
                      <Lock className="size-3.5 text-[var(--eh-text-muted)]" aria-label="Locked" />
                    )}
                  </div>

                  {step.unlocked ? (
                    <div className="mt-2 space-y-2">
                      <p className="leading-relaxed text-[var(--eh-text-secondary)] text-pretty">{step.prompt}</p>
                      {step.searchKeywords.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="inline-flex items-center gap-1 font-mono-data text-[10px] text-[var(--eh-text-muted)]">
                            <Search className="size-3" aria-hidden="true" /> Search:
                          </span>
                          {step.searchKeywords.map((kw) => (
                            <span key={kw} className="eh-badge eh-badge-warn">
                              {kw}
                            </span>
                          ))}
                        </div>
                      )}
                      {step.checkpointQuestion && (
                        <p className="border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-2.5 py-1.5 text-[11px] leading-relaxed text-[var(--eh-text-tertiary)]">
                          <strong className="text-[var(--eh-text-secondary)]">Check:</strong>{" "}
                          {step.checkpointQuestion}
                        </p>
                      )}
                    </div>
                  ) : (
                    <p className="mt-1.5 text-[11px] text-[var(--eh-text-muted)]">
                      Locked phase — unlock step by step only when needed.
                    </p>
                  )}
                </div>
              ))}

              {!challenge.isSolved && guideState.unlockedCount < guideState.totalCount && (
                <button
                  type="button"
                  disabled={guideBusy}
                  onClick={() => void handleNextGuideStep()}
                  className="eh-btn eh-btn-secondary eh-btn-sm"
                >
                  {guideBusy
                    ? "Unlocking..."
                    : `Reveal Next Reasoning Step (${guideState.unlockedCount}/${guideState.totalCount})`}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {challenge.hints.length > 0 && (
        <div className="space-y-2 border-t border-[var(--eh-border)] pt-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--eh-text-secondary)]">
            <Lightbulb className="size-3.5 text-[var(--eh-warning-fg)]" aria-hidden="true" />
            <span>Hints</span>
          </div>
          <div className="space-y-2">
            {challenge.hints.map((h) => (
              <div
                key={h.id}
                className="flex flex-wrap items-center justify-between gap-2 border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 py-2 text-xs"
              >
                {h.unlocked ? (
                  <span className="leading-relaxed text-[var(--eh-text-secondary)]">{h.text}</span>
                ) : (
                  <>
                    <span className="text-[var(--eh-text-tertiary)]">
                      Hint locked ({h.costPoints} pts deduction if unlocked)
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleUnlockHint(h.id)}
                      className="eh-btn eh-btn-secondary eh-btn-xs"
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
