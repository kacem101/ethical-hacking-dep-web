"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Cloud, Globe, Network } from "lucide-react";
import { apiFetch, ChallengeSummary, TopicSummary, UserProgress } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { BannerHero } from "@/components/BannerHero";
import { WriteupModal } from "@/components/WriteupModal";

function PillarIcon({ pillar }: { pillar: string }) {
  if (pillar === "cloud") return <Cloud className="size-4 text-[var(--eh-cloud)]" />;
  if (pillar === "net") return <Network className="size-4 text-[var(--eh-warning)]" />;
  return <Globe className="size-4 text-[var(--eh-accent)]" />;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [challenges, setChallenges] = useState<ChallengeSummary[]>([]);
  const [progress, setProgress] = useState<UserProgress | null>(null);
  const [pillarFilter, setPillarFilter] = useState<"all" | "web" | "cloud" | "net">("all");
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tList, cList] = await Promise.all([
        apiFetch<TopicSummary[]>("/api/v1/topics"),
        apiFetch<ChallengeSummary[]>("/api/v1/challenges"),
      ]);
      setTopics(tList);
      setChallenges(cList);
      if (user) {
        try {
          const p = await apiFetch<UserProgress>("/api/v1/progress/me");
          setProgress(p);
        } catch {
          setProgress(null);
        }
      } else {
        setProgress(null);
      }
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredChallenges =
    pillarFilter === "all" ? challenges : challenges.filter((c) => c.pillar === pillarFilter);

  return (
    <div className="space-y-8">
      <BannerHero topicsCount={topics.length} challengesCount={challenges.length} />

      {progress && (
        <section aria-label="Learning progress summary" className="grid gap-4 sm:grid-cols-3">
          {progress.pillars.map((p) => {
            const pct = p.totalCount === 0 ? 0 : Math.round((100 * p.solvedCount) / p.totalCount);
            return (
              <div
                key={p.pillar}
                className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-semibold capitalize">
                    <PillarIcon pillar={p.pillar} />
                    <span>{p.pillar} Track</span>
                  </div>
                  <span className="font-mono-data text-xs text-[var(--eh-text-tertiary)]">
                    {p.solvedCount}/{p.totalCount} solved
                  </span>
                </div>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-[var(--eh-inset)]">
                  <div
                    className="h-full rounded-full bg-[var(--eh-accent)]"
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <div className="mt-2 flex items-center justify-between font-mono-data text-xs text-[var(--eh-text-tertiary)]">
                  <span>{p.earnedPoints} pts earned</span>
                  <span>{pct}%</span>
                </div>
              </div>
            );
          })}
        </section>
      )}

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold tracking-tight text-balance">Hands-on Challenges &amp; Walkthroughs</h2>
          <div className="flex items-center gap-1 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-1">
            {(["all", "web", "cloud", "net"] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPillarFilter(p)}
                className={`min-h-9 rounded-md px-3 text-xs font-medium capitalize transition-colors ${
                  pillarFilter === p
                    ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                    : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                }`}
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-44 animate-pulse rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)]"
              />
            ))}
          </div>
        ) : filteredChallenges.length === 0 ? (
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
            <p className="text-sm text-[var(--eh-text-secondary)]">No challenges found for this filter yet.</p>
            <Link
              href="/contribute"
              className="mt-3 inline-flex min-h-10 items-center rounded-lg bg-[var(--eh-accent)] px-4 text-xs font-semibold text-slate-950"
            >
              Add a challenge template
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {filteredChallenges.map((c) => (
              <article
                key={c.id}
                className="flex flex-col justify-between rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-2">
                      <PillarIcon pillar={c.pillar} />
                      <h3 className="text-base font-semibold text-balance text-[var(--eh-text-primary)]">
                        {c.title}
                      </h3>
                    </div>
                    <span className="shrink-0 rounded border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2 py-0.5 font-mono-data text-xs text-[var(--eh-text-secondary)]">
                      {c.points} pts
                    </span>
                  </div>

                  <p className="mt-2 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                    {c.summary}
                  </p>

                  <div className="mt-3 flex flex-wrap items-center gap-1.5 font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
                    <span className="rounded bg-[var(--eh-inset)] px-2 py-0.5 uppercase">{c.driver}</span>
                    <span className="rounded bg-[var(--eh-inset)] px-2 py-0.5">{c.difficulty}</span>
                    {c.isSolved && (
                      <span className="rounded bg-emerald-950/60 px-2 py-0.5 text-emerald-300">
                        {c.isGuidedSolve ? "SOLVED · GUIDED" : "SOLVED"}
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--eh-border)] pt-3">
                  <WriteupModal
                    challengeId={c.id}
                    challengeTitle={c.title}
                    isSolved={c.isSolved}
                    alreadyRevealed={c.writeupRevealed}
                    onRevealed={loadData}
                  />

                  <Link
                    href={`/topics/${c.topicId}?challenge=${encodeURIComponent(c.id)}`}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[var(--eh-accent)] px-3.5 text-xs font-semibold text-slate-950 hover:bg-[var(--eh-accent-hover)]"
                  >
                    <span>Open Topic &amp; Lab</span>
                    <ArrowUpRight className="size-3.5" />
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
