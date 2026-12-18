"use client";

import { useRef } from "react";
import { Filter, Search, Tag, X } from "lucide-react";
import { TagFacet } from "@/lib/api";

export interface CatalogFilterState {
  q: string;
  tags: string[];
  pillar: "all" | "web" | "cloud" | "net";
  difficulty: "all" | "easy" | "medium" | "hard";
  driver: "all" | "docker" | "k3s";
  status: string;
  writeup: string;
}

export const DEFAULT_CATALOG_FILTERS: CatalogFilterState = {
  q: "",
  tags: [],
  pillar: "all",
  difficulty: "all",
  driver: "all",
  status: "all",
  writeup: "all",
};

export function hasActiveCatalogFilters(f: CatalogFilterState): boolean {
  return (
    f.q.trim().length > 0 ||
    f.tags.length > 0 ||
    f.pillar !== "all" ||
    f.difficulty !== "all" ||
    f.driver !== "all" ||
    f.status !== "all" ||
    f.writeup !== "all"
  );
}

export function CatalogSearchBar({
  filters,
  onChange,
  availableTags,
  mode = "dashboard",
  summaryLabel,
}: {
  filters: CatalogFilterState;
  onChange: (next: CatalogFilterState) => void;
  availableTags: TagFacet[];
  mode?: "dashboard" | "topics";
  summaryLabel?: string;
}) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const active = hasActiveCatalogFilters(filters);

  const toggleTag = (tag: string) => {
    const exists = filters.tags.some((t) => t.toLowerCase() === tag.toLowerCase());
    const nextTags = exists
      ? filters.tags.filter((t) => t.toLowerCase() !== tag.toLowerCase())
      : [...filters.tags, tag];
    onChange({ ...filters, tags: nextTags });
  };

  return (
    <section
      aria-label="Search and filter catalog"
      className="space-y-3 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-4"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <div className="relative flex-1">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-[var(--eh-text-muted)]"
          />
          <input
            ref={inputRef}
            type="search"
            value={filters.q}
            onChange={(e) => onChange({ ...filters, q: e.target.value })}
            placeholder="Search by keyword, topic, reading module, author, or #tag..."
            aria-label="Search topics, modules, and challenges"
            className="h-11 w-full rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-inset)] pl-9 pr-9 text-sm text-[var(--eh-text-primary)] placeholder:text-[var(--eh-text-muted)] focus:border-sky-400 focus:outline-none"
          />
          {filters.q && (
            <button
              type="button"
              onClick={() => {
                onChange({ ...filters, q: "" });
                inputRef.current?.focus();
              }}
              aria-label="Clear search query"
              className="absolute right-2.5 top-1/2 inline-flex size-7 -translate-y-1/2 items-center justify-center rounded text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
            >
              <X className="size-3.5" />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] p-1">
            {(["all", "web", "cloud", "net"] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => onChange({ ...filters, pillar: p })}
                className={`min-h-8 rounded-md px-2.5 text-xs font-medium capitalize transition-colors ${
                  filters.pillar === p
                    ? "bg-[var(--eh-cta-bg)] text-[var(--eh-cta-fg)]"
                    : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                }`}
              >
                {p}
              </button>
            ))}
          </div>

          {mode === "dashboard" ? (
            <>
              <select
                aria-label="Filter by difficulty"
                value={filters.difficulty}
                onChange={(e) =>
                  onChange({ ...filters, difficulty: e.target.value as CatalogFilterState["difficulty"] })
                }
                className="h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2.5 text-xs text-[var(--eh-text-secondary)] focus:border-sky-400 focus:outline-none"
              >
                <option value="all">Difficulty: All</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>

              <select
                aria-label="Filter by runtime driver"
                value={filters.driver}
                onChange={(e) => onChange({ ...filters, driver: e.target.value as CatalogFilterState["driver"] })}
                className="h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2.5 text-xs text-[var(--eh-text-secondary)] focus:border-sky-400 focus:outline-none"
              >
                <option value="all">Runtime: All</option>
                <option value="docker">Docker</option>
                <option value="k3s">K3s</option>
              </select>

              <select
                aria-label="Filter by challenge progress status"
                value={filters.status}
                onChange={(e) => onChange({ ...filters, status: e.target.value })}
                className="h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2.5 text-xs text-[var(--eh-text-secondary)] focus:border-sky-400 focus:outline-none"
              >
                <option value="all">Progress: All</option>
                <option value="unsolved">Unsolved / Todo</option>
                <option value="running">Running Live</option>
                <option value="solved">All Solved</option>
                <option value="independent">Solved (Independent)</option>
                <option value="guided">Solved (Guided)</option>
              </select>

              <select
                aria-label="Filter by writeup availability"
                value={filters.writeup}
                onChange={(e) => onChange({ ...filters, writeup: e.target.value })}
                className="h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2.5 text-xs text-[var(--eh-text-secondary)] focus:border-sky-400 focus:outline-none"
              >
                <option value="all">Writeups: All</option>
                <option value="available">Writeup Available</option>
                <option value="revealed">Writeup Revealed</option>
                <option value="unavailable">No Official Writeup</option>
                <option value="notes">Has Study Notes</option>
              </select>
            </>
          ) : (
            <select
              aria-label="Filter topics by completion status"
              value={filters.status}
              onChange={(e) => onChange({ ...filters, status: e.target.value })}
              className="h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-2.5 text-xs text-[var(--eh-text-secondary)] focus:border-sky-400 focus:outline-none"
            >
              <option value="all">Completion: All</option>
              <option value="not_started">Not Started</option>
              <option value="in_progress">In Progress</option>
              <option value="modules_done">All Modules Read</option>
              <option value="labs_done">All Labs Solved</option>
              <option value="running">Has Running Lab</option>
              <option value="completed">100% Complete (Modules + Labs)</option>
            </select>
          )}
        </div>
      </div>

      {availableTags.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="inline-flex items-center gap-1 pr-1 text-[11px] font-medium text-[var(--eh-text-muted)]">
            <Tag className="size-3" />
            <span>Tags:</span>
          </span>
          {availableTags.map((t) => {
            const selected = filters.tags.some((st) => st.toLowerCase() === t.tag.toLowerCase());
            return (
              <button
                key={t.tag}
                type="button"
                onClick={() => toggleTag(t.tag)}
                aria-pressed={selected}
                className={`inline-flex min-h-7 items-center gap-1 rounded-md border px-2 py-0.5 font-mono-data text-[11px] transition-colors ${
                  selected
                    ? "border-sky-400/60 bg-sky-950/60 text-sky-200"
                    : "border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-tertiary)] hover:border-[var(--eh-border-strong)] hover:text-[var(--eh-text-secondary)]"
                }`}
              >
                <span>#{t.tag}</span>
                <span className="text-[10px] opacity-70">
                  {mode === "topics" ? t.topicCount || t.challengeCount : t.challengeCount || t.topicCount}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {(summaryLabel || active) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--eh-border)] pt-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-[var(--eh-text-tertiary)]">
            <Filter className="size-3.5" />
            <span>{summaryLabel}</span>
          </div>
          {active && (
            <button
              type="button"
              onClick={() => onChange(DEFAULT_CATALOG_FILTERS)}
              className="inline-flex min-h-7 items-center gap-1 rounded-md border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-2.5 text-[11px] font-medium text-[var(--eh-text-primary)] hover:bg-[#1e2736]"
            >
              <X className="size-3" />
              <span>Clear filters</span>
            </button>
          )}
        </div>
      )}
    </section>
  );
}
