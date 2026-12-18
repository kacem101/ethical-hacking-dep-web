"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowUpRight,
  BookCheck,
  BookOpen,
  Cloud,
  Compass,
  ExternalLink,
  FileCheck2,
  FileX2,
  Globe,
  Network,
  ShieldCheck,
} from "lucide-react";
import {
  apiFetch,
  CatalogSearchResponse,
  ChallengeSummary,
  DocSearchResult,
  TagFacet,
  TopicSummary,
  UserProgress,
} from "@/lib/api";
import {
  challengeSolveMeta,
  difficultyBadgeClass,
  driverBadgeClass,
  writeupMeta,
} from "@/lib/semantic";
import { useActiveInstances } from "@/components/ActiveInstancesProvider";
import { useAuth } from "@/components/AuthProvider";
import { BannerHero } from "@/components/BannerHero";
import {
  CatalogFilterState,
  CatalogSearchBar,
  DEFAULT_CATALOG_FILTERS,
  hasActiveCatalogFilters,
} from "@/components/CatalogSearchBar";
import { RunningLabsPanel } from "@/components/RunningLabsPanel";
import { WriteupModal } from "@/components/WriteupModal";

function PillarIcon({ pillar }: { pillar: string }) {
  if (pillar === "cloud") return <Cloud className="size-4 text-sky-400" />;
  if (pillar === "net") return <Network className="size-4 text-amber-400" />;
  return <Globe className="size-4 text-emerald-400" />;
}

function DashboardContent() {
  const { user } = useAuth();
  const { activeCount } = useActiveInstances();
  const router = useRouter();
  const searchParams = useSearchParams();

  const initialFilters: CatalogFilterState = useMemo(
    () => ({
      q: searchParams.get("q") ?? "",
      tags: (searchParams.get("tags") ?? searchParams.get("tag") ?? "")
        .split(",")
        .map((t) => t.trim().replace(/^#/, ""))
        .filter(Boolean),
      pillar: (searchParams.get("pillar") as CatalogFilterState["pillar"]) || "all",
      difficulty: (searchParams.get("difficulty") as CatalogFilterState["difficulty"]) || "all",
      driver: (searchParams.get("driver") as CatalogFilterState["driver"]) || "all",
      status: searchParams.get("status") ?? "all",
      writeup: searchParams.get("writeup") ?? "all",
    }),
    [searchParams]
  );

  const [filters, setFilters] = useState<CatalogFilterState>(initialFilters);
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [docs, setDocs] = useState<DocSearchResult[]>([]);
  const [challenges, setChallenges] = useState<ChallengeSummary[]>([]);
  const [availableTags, setAvailableTags] = useState<TagFacet[]>([]);
  const [catalogTotals, setCatalogTotals] = useState<{ topics: number; challenges: number } | null>(null);
  const totalsFetchedRef = useRef(false);
  const [progress, setProgress] = useState<UserProgress | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setFilters(initialFilters);
  }, [initialFilters]);

  const updateFilters = useCallback(
    (next: CatalogFilterState) => {
      setFilters(next);
      const params = new URLSearchParams();
      if (next.q.trim()) params.set("q", next.q.trim());
      if (next.tags.length > 0) params.set("tags", next.tags.join(","));
      if (next.pillar !== "all") params.set("pillar", next.pillar);
      if (next.difficulty !== "all") params.set("difficulty", next.difficulty);
      if (next.driver !== "all") params.set("driver", next.driver);
      if (next.status !== "all") params.set("status", next.status);
      if (next.writeup !== "all") params.set("writeup", next.writeup);
      const qs = params.toString();
      router.replace(qs ? `/?${qs}` : "/", { scroll: false });
    },
    [router]
  );

  const toggleTag = (tag: string) => {
    const exists = filters.tags.some((t) => t.toLowerCase() === tag.toLowerCase());
    const nextTags = exists
      ? filters.tags.filter((t) => t.toLowerCase() !== tag.toLowerCase())
      : [...filters.tags, tag];
    updateFilters({ ...filters, tags: nextTags });
  };

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (filters.q.trim()) qs.set("q", filters.q.trim());
      if (filters.tags.length > 0) qs.set("tags", filters.tags.join(","));
      if (filters.pillar !== "all") qs.set("pillar", filters.pillar);
      if (filters.difficulty !== "all") qs.set("difficulty", filters.difficulty);
      if (filters.driver !== "all") qs.set("driver", filters.driver);
      if (filters.status !== "all") qs.set("status", filters.status);
      if (filters.writeup !== "all") qs.set("writeup", filters.writeup);

      const searchData = await apiFetch<CatalogSearchResponse>(`/api/v1/search?${qs.toString()}`);
      setTopics(searchData.topics);
      setDocs(searchData.docs);
      setChallenges(searchData.challenges);
      setAvailableTags(searchData.availableTags);

      if (!hasActiveCatalogFilters(filters)) {
        totalsFetchedRef.current = true;
        setCatalogTotals({ topics: searchData.topics.length, challenges: searchData.challenges.length });
      } else if (!totalsFetchedRef.current) {
        totalsFetchedRef.current = true;
        const allCatalog = await apiFetch<CatalogSearchResponse>("/api/v1/search");
        setCatalogTotals({ topics: allCatalog.topics.length, challenges: allCatalog.challenges.length });
      }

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
  }, [filters, user]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData();
    }, filters.q ? 140 : 0);
    return () => clearTimeout(timer);
  }, [loadData, filters.q]);

  const filtersActive = hasActiveCatalogFilters(filters);
  const totalSolvedAll = progress ? progress.independentSolves + progress.guidedSolves : 0;
  const showMatchedDocs = filtersActive || filters.q.trim().length > 0 || filters.tags.length > 0;

  return (
    <div className="space-y-6">
      <BannerHero
        topicsCount={catalogTotals?.topics ?? topics.length}
        challengesCount={catalogTotals?.challenges ?? challenges.length}
      />

      <RunningLabsPanel onChanged={loadData} />

      {progress && (
        <section aria-label="Learning progress breakdown" className="grid gap-4 lg:grid-cols-12">
          <div className="grid gap-3 sm:grid-cols-3 lg:col-span-5">
            <div className="rounded-xl border border-sky-500/30 bg-[var(--eh-surface-1)] p-4">
              <div className="flex items-center justify-between text-xs text-sky-300">
                <span className="font-medium">Modules Read</span>
                <BookCheck className="size-4" />
              </div>
              <div className="mt-2 font-mono-data text-xl font-bold text-[var(--eh-text-primary)]">
                {progress.docsCompleted}
                <span className="text-sm font-normal text-[var(--eh-text-tertiary)]">/{progress.totalDocs}</span>
              </div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[var(--eh-inset)]">
                <div
                  className="h-full rounded-full bg-sky-400"
                  style={{
                    width: `${progress.totalDocs === 0 ? 0 : Math.round((100 * progress.docsCompleted) / progress.totalDocs)}%`,
                  }}
                />
              </div>
            </div>

            <div className="rounded-xl border border-emerald-500/30 bg-[var(--eh-surface-1)] p-4">
              <div className="flex items-center justify-between text-xs text-emerald-300">
                <span className="font-medium">Independent Solves</span>
                <ShieldCheck className="size-4" />
              </div>
              <div className="mt-2 font-mono-data text-xl font-bold text-[var(--eh-text-primary)]">
                {progress.independentSolves}
              </div>
              <p className="mt-1 text-[11px] text-[var(--eh-text-muted)]">Solved without revealing writeup</p>
            </div>

            <div className="rounded-xl border border-amber-500/30 bg-[var(--eh-surface-1)] p-4">
              <div className="flex items-center justify-between text-xs text-amber-300">
                <span className="font-medium">Guided Solves</span>
                <Compass className="size-4" />
              </div>
              <div className="mt-2 font-mono-data text-xl font-bold text-[var(--eh-text-primary)]">
                {progress.guidedSolves}
              </div>
              <p className="mt-1 text-[11px] text-[var(--eh-text-muted)]">
                {totalSolvedAll} total labs · {activeCount} live
              </p>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3 lg:col-span-7">
            {progress.pillars.map((p) => {
              const pct = p.totalCount === 0 ? 0 : Math.round((100 * p.solvedCount) / p.totalCount);
              const barColor =
                p.pillar === "cloud" ? "bg-sky-400" : p.pillar === "net" ? "bg-amber-400" : "bg-emerald-400";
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
                      {p.solvedCount}/{p.totalCount}
                    </span>
                  </div>
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[var(--eh-inset)]">
                    <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                  </div>
                  <div className="mt-2 flex items-center justify-between font-mono-data text-xs text-[var(--eh-text-tertiary)]">
                    <span>{p.earnedPoints} pts</span>
                    <span>{pct}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      <CatalogSearchBar
        filters={filters}
        onChange={updateFilters}
        availableTags={availableTags}
        mode="dashboard"
        summaryLabel={`${challenges.length} challenge${challenges.length === 1 ? "" : "s"} · ${docs.length} reading module${docs.length === 1 ? "" : "s"} · ${topics.length} topic${topics.length === 1 ? "" : "s"}`}
      />

      {showMatchedDocs && docs.length > 0 && (
        <section aria-label="Matching reading modules" className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-sky-300">
              <BookOpen className="size-4" />
              <span>Matching Reading Modules ({docs.length})</span>
            </h2>
            <Link href="/topics" className="text-xs font-medium text-[var(--eh-text-tertiary)] hover:text-sky-300">
              Open Topic Tracks →
            </Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {docs.slice(0, 6).map((d) => (
              <Link
                key={d.id}
                href={`/topics/${encodeURIComponent(d.topicId)}?doc=${encodeURIComponent(d.slug)}`}
                className={`flex flex-col justify-between gap-2 rounded-xl border bg-[var(--eh-surface-1)] p-4 transition-colors hover:bg-[var(--eh-surface-2)] ${
                  d.completed
                    ? "border-sky-500/40 border-l-2 border-l-sky-400"
                    : "border-[var(--eh-border)] hover:border-[var(--eh-border-strong)]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-[11px] font-medium text-[var(--eh-text-muted)]">{d.topicTitle}</div>
                    <h3 className="mt-0.5 text-sm font-semibold text-[var(--eh-text-primary)]">{d.title}</h3>
                  </div>
                  <span
                    className={`shrink-0 rounded border px-1.5 py-0.5 font-mono-data text-[10px] ${
                      d.completed
                        ? "border-sky-500/40 bg-sky-950/55 text-sky-200"
                        : "border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)]"
                    }`}
                  >
                    {d.completed ? "MODULE READ" : "UNREAD"}
                  </span>
                </div>
                <div className="flex items-center gap-2 font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
                  <span>{d.readTimeMinutes} min read</span>
                  <span>·</span>
                  <span className="capitalize">{d.difficulty}</span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold tracking-tight text-balance">Hands-on Challenges &amp; Walkthroughs</h2>
          <div className="flex flex-wrap items-center gap-2 font-mono-data text-[11px]">
            <span className="inline-flex items-center gap-1 rounded border border-emerald-500/35 bg-emerald-950/45 px-2 py-0.5 text-emerald-300">
              Independent
            </span>
            <span className="inline-flex items-center gap-1 rounded border border-amber-500/35 bg-amber-950/40 px-2 py-0.5 text-amber-300">
              Guided
            </span>
            <span className="inline-flex items-center gap-1 rounded border border-violet-500/35 bg-violet-950/40 px-2 py-0.5 text-violet-300">
              Writeup Ready
            </span>
            <span className="inline-flex items-center gap-1 rounded border border-teal-500/35 bg-teal-950/40 px-2 py-0.5 text-teal-300">
              Live Instance
            </span>
          </div>
        </div>

        {loading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-48 animate-pulse rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)]"
              />
            ))}
          </div>
        ) : challenges.length === 0 ? (
          <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
            <p className="text-sm text-[var(--eh-text-secondary)]">
              No challenges match your current keywords or filters.
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {filtersActive && (
                <button
                  type="button"
                  onClick={() => updateFilters(DEFAULT_CATALOG_FILTERS)}
                  className="inline-flex min-h-10 items-center rounded-lg bg-[var(--eh-cta-bg)] px-4 text-xs font-semibold text-[var(--eh-cta-fg)]"
                >
                  Reset Search Filters
                </button>
              )}
              <Link
                href="/contribute"
                className="inline-flex min-h-10 items-center rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-4 text-xs font-medium text-[var(--eh-text-primary)]"
              >
                Add a challenge template
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {challenges.map((c) => {
              const solve = challengeSolveMeta(c);
              const wu = writeupMeta({
                hasWriteup: c.hasWriteup ?? true,
                isSolved: c.isSolved,
                writeupRevealed: c.writeupRevealed,
              });
              return (
                <article
                  key={c.id}
                  className={`flex flex-col justify-between rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5 ${solve.cardAccentClass}`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <PillarIcon pillar={c.pillar} />
                          <h3 className="text-base font-semibold text-balance text-[var(--eh-text-primary)]">
                            {c.title}
                          </h3>
                        </div>
                        {c.topicTitle && (
                          <div className="text-[11px] text-[var(--eh-text-muted)]">{c.topicTitle}</div>
                        )}
                      </div>
                      <span className="shrink-0 rounded border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-2 py-0.5 font-mono-data text-xs text-[var(--eh-text-secondary)]">
                        {c.points} pts
                      </span>
                    </div>

                    <p className="mt-2.5 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                      {c.summary}
                    </p>

                    <div className="mt-3 flex flex-wrap items-center gap-1.5 font-mono-data text-[11px]">
                      <span className={`rounded border px-2 py-0.5 uppercase ${driverBadgeClass(c.driver)}`}>
                        {c.driver}
                      </span>
                      <span className={`rounded border px-2 py-0.5 capitalize ${difficultyBadgeClass(c.difficulty)}`}>
                        {c.difficulty}
                      </span>
                      <span className={`rounded border px-2 py-0.5 ${solve.badgeClass}`}>{solve.label}</span>
                      <span
                        className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-sans ${wu.badgeClass}`}
                      >
                        {wu.available ? <FileCheck2 className="size-3" /> : <FileX2 className="size-3" />}
                        <span>{wu.label}</span>
                      </span>
                      {c.activeInstance && (
                        <a
                          href={c.activeInstance.accessUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded border border-teal-500/45 bg-teal-950/60 px-2 py-0.5 text-teal-200 hover:underline"
                        >
                          <span className="size-1.5 animate-pulse rounded-full bg-teal-400" />
                          <span>LIVE · {c.activeInstance.shortId}</span>
                          <ExternalLink className="size-2.5" />
                        </a>
                      )}
                    </div>

                    {c.tags.length > 0 && (
                      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                        {c.tags.map((tag) => {
                          const selected = filters.tags.some((t) => t.toLowerCase() === tag.toLowerCase());
                          return (
                            <button
                              key={tag}
                              type="button"
                              onClick={() => toggleTag(tag)}
                              className={`rounded border px-1.5 py-0.5 font-mono-data text-[11px] transition-colors ${
                                selected
                                  ? "border-sky-400/60 bg-sky-950/55 text-sky-200"
                                  : "border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)] hover:border-sky-500/35 hover:text-sky-300"
                              }`}
                            >
                              #{tag}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--eh-border)] pt-3">
                    <WriteupModal
                      challengeId={c.id}
                      challengeTitle={c.title}
                      isSolved={c.isSolved}
                      alreadyRevealed={c.writeupRevealed}
                      hasWriteup={c.hasWriteup ?? true}
                      studyNotesCount={c.studyNotesCount ?? 0}
                      onRevealed={loadData}
                    />

                    <Link
                      href={`/topics/${c.topicId}?challenge=${encodeURIComponent(c.id)}`}
                      className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[var(--eh-cta-bg)] px-3.5 text-xs font-semibold text-[var(--eh-cta-fg)] transition-colors hover:bg-[var(--eh-cta-hover)]"
                    >
                      <span>{c.activeInstance ? "Manage Live Lab" : "Open Topic & Lab"}</span>
                      <ArrowUpRight className="size-3.5" />
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-4">
          <div className="h-44 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
          <div className="h-32 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
        </div>
      }
    >
      <DashboardContent />
    </Suspense>
  );
}
