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
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import {
  apiFetch,
  ApiProblemError,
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
  if (pillar === "cloud") return <Cloud className="size-4 shrink-0 eh-text-cloud" aria-hidden="true" />;
  if (pillar === "net") return <Network className="size-4 shrink-0 eh-text-net" aria-hidden="true" />;
  return <Globe className="size-4 shrink-0 eh-text-web" aria-hidden="true" />;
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
  const [loadError, setLoadError] = useState<string | null>(null);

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
      setLoadError(null);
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
    } catch (err) {
      setLoadError(
        err instanceof ApiProblemError
          ? err.detail || err.title
          : "Unable to load the range catalog. Check that the control plane is reachable and try again."
      );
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
  const docsProgressPct =
    progress && progress.totalDocs > 0 ? Math.round((100 * progress.docsCompleted) / progress.totalDocs) : 0;
  const showMatchedDocs = filtersActive || filters.q.trim().length > 0 || filters.tags.length > 0;

  return (
    <div className="space-y-6">
      <BannerHero
        topicsCount={catalogTotals?.topics ?? topics.length}
        challengesCount={catalogTotals?.challenges ?? challenges.length}
      />

      <RunningLabsPanel onChanged={loadData} />

      {progress && (
        <section aria-label="Learning progress breakdown" className="grid gap-3 lg:grid-cols-12">
          <div className="grid gap-3 sm:grid-cols-3 lg:col-span-5">
            <div className="eh-panel eh-edge-info p-4">
              <div className="flex items-center justify-between text-xs eh-text-info">
                <span className="font-medium">Modules Read</span>
                <BookCheck className="size-4" aria-hidden="true" />
              </div>
              <div className="mt-2 font-mono-data text-xl font-bold text-[var(--eh-text-primary)]">
                {progress.docsCompleted}
                <span className="text-sm font-normal text-[var(--eh-text-tertiary)]">/{progress.totalDocs}</span>
              </div>
              <div className="eh-progress mt-2">
                <div className="eh-progress-bar eh-bar-info h-full" style={{ width: `${docsProgressPct}%` }} />
              </div>
            </div>

            <div className="eh-panel eh-edge-success p-4">
              <div className="flex items-center justify-between text-xs eh-text-success">
                <span className="font-medium">Independent Solves</span>
                <ShieldCheck className="size-4" aria-hidden="true" />
              </div>
              <div className="mt-2 font-mono-data text-xl font-bold text-[var(--eh-text-primary)]">
                {progress.independentSolves}
              </div>
              <p className="mt-1 text-[11px] text-[var(--eh-text-muted)]">Solved without revealing writeup</p>
            </div>

            <div className="eh-panel eh-edge-warn p-4">
              <div className="flex items-center justify-between text-xs eh-text-warn">
                <span className="font-medium">Guided Solves</span>
                <Compass className="size-4" aria-hidden="true" />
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
              const barClass =
                p.pillar === "cloud" ? "eh-bar-info" : p.pillar === "net" ? "eh-bar-warn" : "eh-bar-success";
              return (
                <div key={p.pillar} className="eh-panel p-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-sm font-semibold capitalize text-[var(--eh-text-primary)]">
                      <PillarIcon pillar={p.pillar} />
                      <span>{p.pillar} Track</span>
                    </div>
                    <span className="font-mono-data text-xs text-[var(--eh-text-tertiary)]">
                      {p.solvedCount}/{p.totalCount}
                    </span>
                  </div>
                  <div className="eh-progress mt-3">
                    <div className={`eh-progress-bar h-full ${barClass}`} style={{ width: `${pct}%` }} />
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
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-sm font-semibold eh-text-info">
              <BookOpen className="size-4" aria-hidden="true" />
              <span>Matching Reading Modules ({docs.length})</span>
            </h2>
            <Link
              href="/topics"
              className="text-xs font-medium text-[var(--eh-text-tertiary)] transition-colors hover:text-[var(--eh-info-fg)]"
            >
              Open Topic Tracks →
            </Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {docs.slice(0, 6).map((d) => (
              <Link
                key={d.id}
                href={`/topics/${encodeURIComponent(d.topicId)}?doc=${encodeURIComponent(d.slug)}`}
                className={`eh-panel flex flex-col justify-between gap-2 p-4 transition-colors hover:bg-[var(--eh-surface-2)] ${
                  d.completed ? "eh-edge-left-info" : "hover:border-[var(--eh-border-strong)]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[11px] font-medium text-[var(--eh-text-muted)]">{d.topicTitle}</div>
                    <h3 className="mt-0.5 text-sm font-semibold text-balance text-[var(--eh-text-primary)]">
                      {d.title}
                    </h3>
                  </div>
                  <span
                    className={`eh-badge shrink-0 ${d.completed ? "eh-badge-info" : "eh-badge-neutral"}`}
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
          <h2 className="text-xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)]">
            Hands-on Challenges &amp; Walkthroughs
          </h2>
          <div className="flex flex-wrap items-center gap-1.5 font-mono-data text-[11px]">
            <span className="eh-badge eh-badge-success">Independent</span>
            <span className="eh-badge eh-badge-warn">Guided</span>
            <span className="eh-badge eh-badge-violet">Writeup Ready</span>
            <span className="eh-badge eh-badge-live">Live Instance</span>
          </div>
        </div>

        {loading ? (
          <div className="grid gap-4 md:grid-cols-2" role="status" aria-label="Loading challenges">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="eh-panel h-48 animate-pulse" />
            ))}
          </div>
        ) : loadError ? (
          <div className="eh-panel p-8 text-center">
            <p role="alert" className="text-sm text-[var(--eh-text-secondary)]">
              {loadError}
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <button
                type="button"
                onClick={() => void loadData()}
                className="eh-btn eh-btn-primary"
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                <span>Retry</span>
              </button>
              {filtersActive && (
                <button
                  type="button"
                  onClick={() => updateFilters(DEFAULT_CATALOG_FILTERS)}
                  className="eh-btn eh-btn-secondary"
                >
                  Reset Search Filters
                </button>
              )}
            </div>
          </div>
        ) : challenges.length === 0 ? (
          <div className="eh-panel p-8 text-center">
            <p className="text-sm text-[var(--eh-text-secondary)]">
              No challenges match your current keywords or filters.
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {filtersActive && (
                <button
                  type="button"
                  onClick={() => updateFilters(DEFAULT_CATALOG_FILTERS)}
                  className="eh-btn eh-btn-primary"
                >
                  Reset Search Filters
                </button>
              )}
              <Link href="/contribute" className="eh-btn eh-btn-secondary">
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
                  className={`eh-panel flex flex-col justify-between gap-4 p-5 ${solve.cardAccentClass}`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 space-y-1">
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
                      <span className="eh-badge eh-badge-neutral shrink-0 font-mono-data">
                        {c.points} pts
                      </span>
                    </div>

                    <p className="mt-2.5 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                      {c.summary}
                    </p>

                    <div className="mt-3 flex flex-wrap items-center gap-1.5">
                      <span className={`${driverBadgeClass(c.driver)} uppercase`}>{c.driver}</span>
                      <span className={`${difficultyBadgeClass(c.difficulty)} capitalize`}>{c.difficulty}</span>
                      <span className={solve.badgeClass}>{solve.label}</span>
                      <span className={wu.badgeClass}>
                        {wu.available ? (
                          <FileCheck2 className="size-3" aria-hidden="true" />
                        ) : (
                          <FileX2 className="size-3" aria-hidden="true" />
                        )}
                        <span>{wu.label}</span>
                      </span>
                      {c.activeInstance && (
                        <a
                          href={c.activeInstance.accessUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="eh-badge eh-badge-live min-h-7 hover:underline"
                        >
                          <span className="eh-live-dot" aria-hidden="true" />
                          <span>LIVE · {c.activeInstance.shortId}</span>
                          <ExternalLink className="size-2.5" aria-hidden="true" />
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
                              aria-pressed={selected}
                              className={`eh-badge min-h-7 transition-colors ${
                                selected
                                  ? "eh-badge-info"
                                  : "eh-badge-neutral hover:border-[var(--eh-border-strong)] hover:text-[var(--eh-text-primary)]"
                              }`}
                            >
                              #{tag}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--eh-border)] pt-3">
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
                      className="eh-btn eh-btn-primary gap-1.5"
                    >
                      <span>{c.activeInstance ? "Manage Live Lab" : "Open Topic & Lab"}</span>
                      <ArrowUpRight className="size-3.5" aria-hidden="true" />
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
        <div className="space-y-4" role="status" aria-label="Loading dashboard">
          <div className="eh-panel h-44 animate-pulse" />
          <div className="eh-panel h-32 animate-pulse" />
        </div>
      }
    >
      <DashboardContent />
    </Suspense>
  );
}
