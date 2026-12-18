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
      const qs = new URLSearchParams();
      if (filters.q.trim()) qs.set("q", filters.q.trim());
      if (filters.tags.length > 0) qs.set("tags", filters.tags.join(","));
      if (filters.pillar !== "all") qs.set("pillar", filters.pillar);
      if (filters.status !== "all") qs.set("completion", filters.status);

      const res = await apiFetch<CatalogSearchResponse>(`/api/v1/search?${qs.toString()}`);
      setTopics(res.topics);
      setAvailableTags(res.availableTags);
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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-balance">Topic Tracks</h1>
          <p className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">
            Structured field manuals separated clearly from hands-on lab mastery and writeup readiness.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 font-mono-data text-[11px]">
          <span className="inline-flex items-center gap-1 rounded border border-sky-500/35 bg-sky-950/45 px-2 py-0.5 text-sky-300">
            <BookOpen className="size-3" /> Modules Read
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-emerald-500/35 bg-emerald-950/45 px-2 py-0.5 text-emerald-300">
            <ShieldCheck className="size-3" /> Labs Solved
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-violet-500/35 bg-violet-950/40 px-2 py-0.5 text-violet-300">
            <FileCheck2 className="size-3" /> Writeups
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
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-36 animate-pulse rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)]"
            />
          ))}
        </div>
      ) : topics.length === 0 ? (
        <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
          <p className="text-sm text-[var(--eh-text-secondary)]">
            {filtersActive ? "No topics match your search or completion filter." : "No topics synced yet."}
          </p>
          <div className="mt-3 flex justify-center gap-2">
            {filtersActive && (
              <button
                type="button"
                onClick={() => updateFilters(DEFAULT_CATALOG_FILTERS)}
                className="inline-flex min-h-10 items-center rounded-lg bg-[var(--eh-cta-bg)] px-4 text-xs font-semibold text-[var(--eh-cta-fg)]"
              >
                Reset filters
              </button>
            )}
            <Link
              href="/contribute"
              className="inline-flex min-h-10 items-center rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-4 text-xs font-medium text-[var(--eh-text-primary)]"
            >
              Create a topic
            </Link>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {topics.map((t) => {
            const Icon = t.pillar === "cloud" ? Cloud : t.pillar === "net" ? Network : Globe;
            const iconColor =
              t.pillar === "cloud" ? "text-sky-400" : t.pillar === "net" ? "text-amber-400" : "text-emerald-400";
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
              <div
                key={t.id}
                className={`rounded-xl border bg-[var(--eh-surface-1)] p-5 transition-colors hover:border-[var(--eh-border-strong)] ${
                  fullyDone
                    ? "border-emerald-500/40 border-l-2 border-l-emerald-400"
                    : allDocsDone
                      ? "border-[var(--eh-border)] border-l-2 border-l-sky-400"
                      : "border-[var(--eh-border)]"
                }`}
              >
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                  <div className="flex-1 space-y-2.5">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <Icon className={`size-4 ${iconColor}`} />
                      <span className="font-mono-data text-xs text-[var(--eh-text-muted)]">
                        {String(t.order).padStart(2, "0")}
                      </span>
                      <Link
                        href={`/topics/${t.id}`}
                        className="text-base font-semibold text-[var(--eh-text-primary)] hover:text-sky-300"
                      >
                        {t.title}
                      </Link>
                      {liveCount > 0 && (
                        <span className="inline-flex items-center gap-1 rounded border border-teal-500/45 bg-teal-950/60 px-2 py-0.5 font-mono-data text-[10px] text-teal-200">
                          <span className="size-1.5 animate-pulse rounded-full bg-teal-400" />
                          <span>{liveCount} LIVE LAB</span>
                        </span>
                      )}
                      {t.challengesCount === 0 ? (
                        <span className="rounded border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2 py-0.5 text-[10px] text-[var(--eh-text-muted)]">
                          Docs Reference Track
                        </span>
                      ) : (
                        <span
                          className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] ${
                            writeupsCount > 0
                              ? "border-violet-500/35 bg-violet-950/45 text-violet-300"
                              : "border-dashed border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)]"
                          }`}
                        >
                          <FileCheck2 className="size-3" />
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
                      <div className="rounded-lg border border-sky-500/20 bg-[var(--eh-inset)] px-3 py-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="inline-flex items-center gap-1.5 font-medium text-sky-300">
                            {allDocsDone ? <BookCheck className="size-3.5" /> : <BookOpen className="size-3.5" />}
                            <span>Reading Modules</span>
                          </span>
                          <span className="font-mono-data text-[var(--eh-text-secondary)]">
                            {t.docsCompleted}/{t.docsCount} read
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[var(--eh-surface-1)]">
                          <div className="h-full rounded-full bg-sky-400" style={{ width: `${docsPct}%` }} />
                        </div>
                      </div>

                      <div className="rounded-lg border border-emerald-500/20 bg-[var(--eh-inset)] px-3 py-2">
                        <div className="flex items-center justify-between text-[11px]">
                          <span
                            className={`inline-flex items-center gap-1.5 font-medium ${
                              allLabsDone ? "text-emerald-300" : "text-[var(--eh-text-secondary)]"
                            }`}
                          >
                            <CheckCircle2
                              className={`size-3.5 ${allLabsDone ? "text-emerald-400" : "text-[var(--eh-text-muted)]"}`}
                            />
                            <span>Lab Challenges</span>
                          </span>
                          <span className="font-mono-data text-[var(--eh-text-secondary)]">
                            {t.challengesCount === 0
                              ? "—"
                              : `${t.challengesSolved}/${t.challengesCount}${guidedCount > 0 ? ` (${indepCount} ind · ${guidedCount} g)` : " solved"}`}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[var(--eh-surface-1)]">
                          <div className="h-full rounded-full bg-emerald-400" style={{ width: `${labsPct}%` }} />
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
                              className={`rounded border px-2 py-0.5 font-mono-data text-[11px] transition-colors ${
                                selected
                                  ? "border-sky-400/60 bg-sky-950/55 text-sky-200"
                                  : "border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)] hover:border-sky-500/40 hover:text-sky-300"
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
                    className="inline-flex min-h-10 shrink-0 items-center gap-1.5 self-start rounded-lg bg-[var(--eh-cta-bg)] px-3.5 text-xs font-semibold text-[var(--eh-cta-fg)] transition-colors hover:bg-[var(--eh-cta-hover)] sm:self-center"
                  >
                    <span>Open Field Manual</span>
                    <ArrowRight className="size-4" />
                  </Link>
                </div>
              </div>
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
        <div className="space-y-3">
          <div className="h-24 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
          <div className="h-44 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
        </div>
      }
    >
      <TopicsContent />
    </Suspense>
  );
}
