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
    apiFetch<LeaderboardRow[]>("/api/v1/progress/leaderboard")
      .then(setBoard)
      .catch(() => {});
    if (user) {
      apiFetch<UserProgress>("/api/v1/progress/me")
        .then(setProgress)
        .catch(() => {});
    } else {
      setProgress(null);
    }
  }, [user]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
          Skill Matrix &amp; Improvement
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
          Tracks Web, Cloud, and Network mastery alongside Independent vs. Guided solves and shared contributions.
        </p>
      </div>

      {!user ? (
        <div className="eh-panel p-8 text-center">
          <p className="text-sm text-[var(--eh-text-secondary)]">
            Sign in to view your personal skill matrix and recent lab completions.
          </p>
          <button type="button" onClick={openAuthModal} className="eh-btn eh-btn-primary mt-4 min-h-11">
            Sign in
          </button>
        </div>
      ) : (
        progress && (
          <>
            <RunningLabsPanel compactWhenEmpty />

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="eh-panel eh-edge-violet p-5">
                <div className="flex items-center gap-2 text-xs eh-text-violet">
                  <Award className="size-4" aria-hidden="true" />
                  <span>Total Score</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold text-[var(--eh-text-primary)]">
                  {progress.totalPoints}
                </div>
              </div>
              <div className="eh-panel eh-edge-success p-5">
                <div className="flex items-center gap-2 text-xs eh-text-success">
                  <ShieldCheck className="size-4" aria-hidden="true" />
                  <span>Independent / Guided</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold">
                  <span className="eh-text-success">{progress.independentSolves}</span>{" "}
                  <span className="text-sm text-[var(--eh-text-muted)]">/</span>{" "}
                  <span className="eh-text-warn">{progress.guidedSolves}</span>
                </div>
              </div>
              <div className="eh-panel eh-edge-info p-5">
                <div className="flex items-center gap-2 text-xs eh-text-info">
                  <BookCheck className="size-4" aria-hidden="true" />
                  <span>Modules Completed</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold eh-text-info">
                  {progress.docsCompleted}
                  <span className="text-sm font-normal text-[var(--eh-text-tertiary)]">/{progress.totalDocs}</span>
                </div>
              </div>
              <div className="eh-panel eh-edge-warn p-5">
                <div className="flex items-center gap-2 text-xs eh-text-warn">
                  <Compass className="size-4" aria-hidden="true" />
                  <span>Contributed Labs</span>
                </div>
                <div className="mt-2 font-mono-data text-2xl font-bold text-[var(--eh-text-primary)]">
                  {progress.contributedChallenges}
                </div>
              </div>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <section className="eh-panel space-y-4 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">Skill Tags Breakdown</h2>
                  <span className="text-[11px] text-[var(--eh-text-muted)]">Click a tag to filter labs</span>
                </div>
                <div className="space-y-1.5">
                  {progress.tagMastery.map((tag) => (
                    <Link
                      key={tag.tag}
                      href={`/?tags=${encodeURIComponent(tag.tag)}`}
                      className="block space-y-1 border border-transparent p-1.5 transition-colors hover:border-[var(--eh-border)] hover:bg-[var(--eh-inset)]"
                    >
                      <div className="flex items-center justify-between font-mono-data text-xs">
                        <span className="eh-text-info">#{tag.tag}</span>
                        <span className="text-[var(--eh-text-tertiary)]">
                          {tag.solved}/{tag.total} ({tag.percent}%)
                        </span>
                      </div>
                      <div className="eh-progress">
                        <div
                          className={`eh-progress-bar h-full ${tag.percent === 100 ? "eh-bar-success" : "eh-bar-info"}`}
                          style={{ width: `${tag.percent}%` }}
                        />
                      </div>
                    </Link>
                  ))}
                </div>
              </section>

              <section className="eh-panel space-y-4 p-5">
                <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">Recent Completions</h2>
                {progress.recentSolves.length === 0 ? (
                  <p className="text-xs text-[var(--eh-text-tertiary)]">No labs solved yet.</p>
                ) : (
                  <div className="divide-y divide-[var(--eh-border)]">
                    {progress.recentSolves.map((s) => (
                      <div key={s.challengeId} className="flex items-center justify-between gap-2 py-2.5 text-xs">
                        <div className="min-w-0">
                          <div className="font-medium text-[var(--eh-text-primary)]">{s.title}</div>
                          <div className="mt-1 flex items-center gap-2 font-mono-data text-[11px]">
                            <span className="text-[var(--eh-text-tertiary)]">{s.pillar.toUpperCase()}</span>
                            <span className={`eh-badge ${s.isGuided ? "eh-badge-warn" : "eh-badge-success"}`}>
                              {s.isGuided ? "Guided" : "Independent"}
                            </span>
                          </div>
                        </div>
                        <span className="shrink-0 font-mono-data font-semibold eh-text-success">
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

      <section className="eh-panel p-5">
        <h2 className="mb-3 text-base font-semibold text-[var(--eh-text-primary)]">Club Study Leaderboard</h2>
        {board.length === 0 ? (
          <p className="text-xs text-[var(--eh-text-tertiary)]">No ranked solves yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--eh-border)] text-[var(--eh-text-tertiary)]">
                  <th className="py-2 pr-4 font-medium">Rank</th>
                  <th className="py-2 pr-4 font-medium">Member</th>
                  <th className="py-2 pr-4 font-medium">Independent</th>
                  <th className="py-2 pr-4 font-medium">Guided</th>
                  <th className="py-2 text-right font-medium">Points</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--eh-border)] font-mono-data">
                {board.map((row) => (
                  <tr key={row.username}>
                    <td className="py-2.5 pr-4 text-[var(--eh-text-tertiary)]">#{row.rank}</td>
                    <td className="py-2.5 pr-4 font-sans font-medium text-[var(--eh-text-primary)]">
                      {row.username}
                    </td>
                    <td className="py-2.5 pr-4">{row.independentSolves}</td>
                    <td className="py-2.5 pr-4 text-[var(--eh-text-tertiary)]">{row.guidedSolves}</td>
                    <td className="py-2.5 text-right eh-text-accent">{row.totalPoints}</td>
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
