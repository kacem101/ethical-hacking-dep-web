"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRight,
  BookCheck,
  BookOpen,
  CheckCircle2,
  Cloud,
  FileCheck2,
  Globe,
  Network,
  ShieldCheck,
} from "lucide-react";
import { apiFetch, CatalogSearchResponse, TagFacet, TopicSummary } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import {
  CatalogFilterState,
  CatalogSearchBar,
  DEFAULT_CATALOG_FILTERS,
  hasActiveCatalogFilters,
} from "@/components/CatalogSearchBar";
import { RunningLabsPanel } from "@/components/RunningLabsPanel";

function TopicsContent() {
  const { user } = useAuth();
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
      difficulty: "all",
      driver: "all",
      status: searchParams.get("completion") ?? searchParams.get("status") ?? "all",
      writeup: "all",
    }),
    [searchParams]
  );

  const [filters, setFilters] = useState<CatalogFilterState>(initialFilters);
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [availableTags, setAvailableTags] = useState<TagFacet[]>([]);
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
      if (next.status !== "all") params.set("completion", next.status);
      const qs = params.toString();
      router.replace(qs ? `/topics?${qs}` : "/topics", { scroll: false });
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

  const loadTopics = useCallback(async () => {
    setLoading(true);
    try {
      setLoadError(null);
      const qs = new URLSearchParams();
      if (filters.q.trim()) qs.set("q", filters.q.trim());
      if (filters.tags.length > 0) qs.set("tags", filters.tags.join(","));
      if (filters.pillar !== "all") qs.set("pillar", filters.pillar);
      if (filters.status !== "all") qs.set("completion", filters.status);

      const res = await apiFetch<CatalogSearchResponse>(`/api/v1/search?${qs.toString()}`);
      setTopics(res.topics);
      setAvailableTags(res.availableTags);
    } catch {
      setTopics([]);
      setLoadError("Unable to load topic tracks. Check that the range API is reachable and try again.");
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadTopics();
    }, filters.q ? 140 : 0);
    return () => clearTimeout(timer);
  }, [loadTopics, filters.q, user?.id]);

  const filtersActive = hasActiveCatalogFilters(filters);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
            Topic Tracks
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
            Structured field manuals separated clearly from hands-on lab mastery and writeup readiness.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 font-mono-data text-[11px]">
          <span className="eh-badge eh-badge-info">
            <BookOpen className="size-3" aria-hidden="true" /> Modules Read
          </span>
          <span className="eh-badge eh-badge-success">
            <ShieldCheck className="size-3" aria-hidden="true" /> Labs Solved
          </span>
          <span className="eh-badge eh-badge-violet">
            <FileCheck2 className="size-3" aria-hidden="true" /> Writeups
          </span>
        </div>
      </div>

      <RunningLabsPanel compactWhenEmpty onChanged={loadTopics} />

      <CatalogSearchBar
        filters={filters}
        onChange={updateFilters}
        availableTags={availableTags}
        mode="topics"
        summaryLabel={`Showing ${topics.length} topic${topics.length === 1 ? "" : "s"}`}
      />

      {loading ? (
        <div className="space-y-3" role="status" aria-label="Loading topics">
          {[1, 2, 3].map((n) => (
            <div key={n} className="eh-panel h-36 animate-pulse" />
          ))}
        </div>
      ) : loadError ? (
        <div className="eh-panel p-8 text-center">
          <p role="alert" className="text-sm text-[var(--eh-text-secondary)]">
            {loadError}
          </p>
          <button
            type="button"
            onClick={() => void loadTopics()}
            className="eh-btn eh-btn-primary mt-3"
          >
            Retry
          </button>
        </div>
      ) : topics.length === 0 ? (
        <div className="eh-panel p-8 text-center">
          <p className="text-sm text-[var(--eh-text-secondary)]">
            {filtersActive ? "No topics match your search or completion filter." : "No topics synced yet."}
          </p>
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            {filtersActive && (
              <button
                type="button"
                onClick={() => updateFilters(DEFAULT_CATALOG_FILTERS)}
                className="eh-btn eh-btn-primary"
              >
                Reset filters
              </button>
            )}
            <Link href="/contribute" className="eh-btn eh-btn-secondary">
              Create a topic
            </Link>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {topics.map((t) => {
            const Icon = t.pillar === "cloud" ? Cloud : t.pillar === "net" ? Network : Globe;
            const iconClass =
              t.pillar === "cloud"
                ? "eh-text-cloud"
                : t.pillar === "net"
                  ? "eh-text-net"
                  : "eh-text-web";
            const allDocsDone = t.docsCount > 0 && t.docsCompleted === t.docsCount;
            const allLabsDone = t.challengesCount > 0 && t.challengesSolved === t.challengesCount;
            const fullyDone =
              (t.docsCount > 0 || t.challengesCount > 0) &&
              t.docsCompleted === t.docsCount &&
              t.challengesSolved === t.challengesCount;
            const docsPct = t.docsCount === 0 ? 0 : Math.round((100 * t.docsCompleted) / t.docsCount);
            const labsPct = t.challengesCount === 0 ? 0 : Math.round((100 * t.challengesSolved) / t.challengesCount);
            const indepCount = t.independentChallengesSolved ?? t.challengesSolved;
            const guidedCount = t.guidedChallengesSolved ?? 0;
            const writeupsCount = t.challengesWithWriteupCount ?? t.challengesCount;
            const liveCount = t.activeInstancesCount ?? 0;

            return (
              <article
                key={t.id}
                className={`eh-panel p-5 transition-colors hover:border-[var(--eh-border-strong)] ${
                  fullyDone ? "eh-edge-left-success" : allDocsDone ? "eh-edge-left-info" : ""
                }`}
              >
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                  <div className="min-w-0 flex-1 space-y-2.5">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <Icon className={`size-4 shrink-0 ${iconClass}`} aria-hidden="true" />
                      <span className="font-mono-data text-xs text-[var(--eh-text-muted)]">
                        {String(t.order).padStart(2, "0")}
                      </span>
                      <Link
                        href={`/topics/${t.id}`}
                        className="text-base font-semibold text-[var(--eh-text-primary)] transition-colors hover:text-[var(--eh-accent)]"
                      >
                        {t.title}
                      </Link>
                      {liveCount > 0 && (
                        <span className="eh-badge eh-badge-live">
                          <span className="eh-live-dot" aria-hidden="true" />
                          <span>{liveCount} LIVE LAB</span>
                        </span>
                      )}
                      {t.challengesCount === 0 ? (
                        <span className="eh-badge eh-badge-neutral">Docs Reference Track</span>
                      ) : (
                        <span
                          className={`eh-badge ${
                            writeupsCount > 0 ? "eh-badge-violet" : "eh-badge-dashed"
                          }`}
                        >
                          <FileCheck2 className="size-3" aria-hidden="true" />
                          <span>
                            {writeupsCount}/{t.challengesCount} writeups
                          </span>
                        </span>
                      )}
                    </div>

                    <p className="max-w-3xl text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                      {t.summary}
                    </p>

                    <div className="grid max-w-xl gap-3 pt-1 sm:grid-cols-2">
                      <div className="border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 py-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="inline-flex items-center gap-1.5 font-medium eh-text-info">
                            {allDocsDone ? (
                              <BookCheck className="size-3.5" aria-hidden="true" />
                            ) : (
                              <BookOpen className="size-3.5" aria-hidden="true" />
                            )}
                            <span>Reading Modules</span>
                          </span>
                          <span className="font-mono-data text-[var(--eh-text-secondary)]">
                            {t.docsCompleted}/{t.docsCount} read
                          </span>
                        </div>
                        <div className="eh-progress mt-1.5">
                          <div className="eh-progress-bar eh-bar-info h-full" style={{ width: `${docsPct}%` }} />
                        </div>
                      </div>

                      <div className="border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 py-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span
                            className={`inline-flex items-center gap-1.5 font-medium ${
                              allLabsDone ? "eh-text-success" : "text-[var(--eh-text-secondary)]"
                            }`}
                          >
                            <CheckCircle2
                              className={`size-3.5 ${
                                allLabsDone
                                  ? "text-[var(--eh-success-fg)]"
                                  : "text-[var(--eh-text-muted)]"
                              }`}
                              aria-hidden="true"
                            />
                            <span>Lab Challenges</span>
                          </span>
                          <span className="font-mono-data text-[var(--eh-text-secondary)]">
                            {t.challengesCount === 0
                              ? "—"
                              : `${t.challengesSolved}/${t.challengesCount}${guidedCount > 0 ? ` (${indepCount} ind · ${guidedCount} g)` : " solved"}`}
                          </span>
                        </div>
                        <div className="eh-progress mt-1.5">
                          <div
                            className="eh-progress-bar eh-bar-success h-full"
                            style={{ width: `${labsPct}%` }}
                          />
                        </div>
                      </div>
                    </div>

                    {t.skillTags.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-1">
                        {t.skillTags.map((tag) => {
                          const selected = filters.tags.some((st) => st.toLowerCase() === tag.toLowerCase());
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

                  <Link
                    href={`/topics/${t.id}`}
                    className="eh-btn eh-btn-primary shrink-0 gap-1.5 self-start sm:self-center"
                  >
                    <span>Open Field Manual</span>
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Link>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function TopicsIndexPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" role="status" aria-label="Loading topics">
          <div className="eh-panel h-24 animate-pulse" />
          <div className="eh-panel h-44 animate-pulse" />
        </div>
      }
    >
      <TopicsContent />
    </Suspense>
  );
}
