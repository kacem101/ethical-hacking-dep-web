"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Award, BookCheck, Compass, ShieldCheck } from "lucide-react";
import { apiFetch, UserProgress } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { RunningLabsPanel } from "@/components/RunningLabsPanel";

interface LeaderboardRow {
  rank: number;
  username: string;
  totalPoints: number;
  independentSolves: number;
  guidedSolves: number;
}

export default function ProgressPage() {
  const { user, openAuthModal } = useAuth();
  const [progress, setProgress] = useState<UserProgress | null>(null);
  const [board, setBoard] = useState<LeaderboardRow[]>([]);

  useEffect(() => {
    apiFetch<LeaderboardRow[]>("/api/v1/progress/leaderboard").then(setBoard).catch(() => {});
    if (user) {
      apiFetch<UserProgress>("/api/v1/progress/me").then(setProgress).catch(() => {});
    }
  }, [user]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-balance">Skill Matrix &amp; Improvement</h1>
        <p className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">
          Tracks Web, Cloud, and Network mastery alongside Independent vs. Guided solves and shared contributions.
        </p>
      </div>

      {!user ? (
        <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
          <p className="text-sm text-[var(--eh-text-secondary)]">
            Sign in to view your personal skill matrix and recent lab completions.
          </p>
          <button
            type="button"
            onClick={openAuthModal}
            className="mt-4 min-h-11 rounded-lg bg-[var(--eh-cta-bg)] px-5 text-sm font-semibold text-[var(--eh-cta-fg)] hover:bg-[var(--eh-cta-hover)]"
          >
            Sign in
          </button>
        </div>
      ) : (
        progress && (
          <>
            <RunningLabsPanel compactWhenEmpty />

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
                <div className="flex items-center gap-2 text-xs text-[var(--eh-text-tertiary)]">
                  <Award className="size-4 text-violet-300" />
                  <span>Total Score</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold">{progress.totalPoints}</div>
              </div>
              <div className="rounded-xl border border-emerald-500/30 bg-[var(--eh-surface-1)] p-5">
                <div className="flex items-center gap-2 text-xs text-emerald-300">
                  <ShieldCheck className="size-4" />
                  <span>Independent / Guided</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold">
                  <span className="text-emerald-300">{progress.independentSolves}</span>{" "}
                  <span className="text-sm text-[var(--eh-text-muted)]">/</span>{" "}
                  <span className="text-amber-300">{progress.guidedSolves}</span>
                </div>
              </div>
              <div className="rounded-xl border border-sky-500/30 bg-[var(--eh-surface-1)] p-5">
                <div className="flex items-center gap-2 text-xs text-sky-300">
                  <BookCheck className="size-4" />
                  <span>Modules Completed</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold text-sky-200">
                  {progress.docsCompleted}
                  <span className="text-sm font-normal text-[var(--eh-text-tertiary)]">/{progress.totalDocs}</span>
                </div>
              </div>
              <div className="rounded-xl border border-amber-500/30 bg-[var(--eh-surface-1)] p-5">
                <div className="flex items-center gap-2 text-xs text-amber-300">
                  <Compass className="size-4" />
                  <span>Contributed Labs</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold">{progress.contributedChallenges}</div>
              </div>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <section className="space-y-4 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold">Skill Tags Breakdown</h2>
                  <span className="text-[11px] text-[var(--eh-text-muted)]">Click a tag to filter labs</span>
                </div>
                <div className="space-y-3">
                  {progress.tagMastery.map((tag) => (
                    <Link
                      key={tag.tag}
                      href={`/?tags=${encodeURIComponent(tag.tag)}`}
                      className="block space-y-1 rounded-md p-1 transition-colors hover:bg-[var(--eh-inset)]"
                    >
                      <div className="flex items-center justify-between font-mono-data text-xs">
                        <span className="text-sky-300">#{tag.tag}</span>
                        <span className="text-[var(--eh-text-tertiary)]">
                          {tag.solved}/{tag.total} ({tag.percent}%)
                        </span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-[var(--eh-inset)]">
                        <div
                          className={`h-full ${tag.percent === 100 ? "bg-emerald-400" : "bg-sky-400"}`}
                          style={{ width: `${tag.percent}%` }}
                        />
                      </div>
                    </Link>
                  ))}
                </div>
              </section>

              <section className="space-y-4 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
                <h2 className="text-base font-semibold">Recent Completions</h2>
                {progress.recentSolves.length === 0 ? (
                  <p className="text-xs text-[var(--eh-text-tertiary)]">No labs solved yet.</p>
                ) : (
                  <div className="divide-y divide-[var(--eh-border)]">
                    {progress.recentSolves.map((s) => (
                      <div key={s.challengeId} className="flex items-center justify-between py-2.5 text-xs">
                        <div>
                          <div className="font-medium text-[var(--eh-text-primary)]">{s.title}</div>
                          <div className="mt-0.5 flex items-center gap-2 font-mono-data text-[11px]">
                            <span className="text-[var(--eh-text-tertiary)]">{s.pillar.toUpperCase()}</span>
                            <span
                              className={`rounded border px-1.5 py-0.25 text-[10px] ${
                                s.isGuided
                                  ? "border-amber-500/35 bg-amber-950/40 text-amber-300"
                                  : "border-emerald-500/35 bg-emerald-950/45 text-emerald-300"
                              }`}
                            >
                              {s.isGuided ? "Guided" : "Independent"}
                            </span>
                          </div>
                        </div>
                        <span className="font-mono-data font-semibold text-emerald-300">
                          +{s.pointsAwarded}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          </>
        )
      )}

      <section className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5">
        <h2 className="mb-3 text-base font-semibold">Club Study Leaderboard</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--eh-border)] text-[var(--eh-text-tertiary)]">
                <th className="py-2 pr-4">Rank</th>
                <th className="py-2 pr-4">Member</th>
                <th className="py-2 pr-4">Independent</th>
                <th className="py-2 pr-4">Guided</th>
                <th className="py-2 text-right">Points</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--eh-border)] font-mono-data">
              {board.map((row) => (
                <tr key={row.username}>
                  <td className="py-2.5 pr-4 text-[var(--eh-text-tertiary)]">#{row.rank}</td>
                  <td className="py-2.5 pr-4 font-sans font-medium text-[var(--eh-text-primary)]">{row.username}</td>
                  <td className="py-2.5 pr-4">{row.independentSolves}</td>
                  <td className="py-2.5 pr-4 text-[var(--eh-text-tertiary)]">{row.guidedSolves}</td>
                  <td className="py-2.5 text-right text-[var(--eh-accent)]">{row.totalPoints}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
