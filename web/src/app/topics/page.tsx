"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, Cloud, Globe, Network } from "lucide-react";
import { apiFetch, TopicSummary } from "@/lib/api";

export default function TopicsIndexPage() {
  const [topics, setTopics] = useState<TopicSummary[]>([]);
  const [filter, setFilter] = useState<"all" | "web" | "cloud" | "net">("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<TopicSummary[]>("/api/v1/topics")
      .then(setTopics)
      .finally(() => setLoading(false));
  }, []);

  const visible = filter === "all" ? topics : topics.filter((t) => t.pillar === filter);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-balance">Topic Tracks</h1>
          <p className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">
            Each topic pairs structured reading modules with isolated Docker or K3s challenge labs.
          </p>
        </div>

        <div className="flex items-center gap-1 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-1">
          {(["all", "web", "cloud", "net"] as const).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setFilter(p)}
              className={`min-h-9 rounded-md px-3 text-xs font-medium capitalize ${
                filter === p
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
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-32 animate-pulse rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)]"
            />
          ))}
        </div>
      ) : visible.length === 0 ? (
        <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
          <p className="text-sm text-[var(--eh-text-secondary)]">No topics synced yet.</p>
          <Link
            href="/contribute"
            className="mt-3 inline-flex min-h-10 items-center rounded-lg bg-[var(--eh-accent)] px-4 text-xs font-semibold text-slate-950"
          >
            Create your first topic
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {visible.map((t) => {
            const Icon = t.pillar === "cloud" ? Cloud : t.pillar === "net" ? Network : Globe;
            return (
              <Link
                key={t.id}
                href={`/topics/${t.id}`}
                className="flex flex-col justify-between gap-4 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-5 transition-colors hover:border-[var(--eh-border-strong)] hover:bg-[var(--eh-surface-2)] sm:flex-row sm:items-center"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Icon className="size-4 text-[var(--eh-accent)]" />
                    <span className="font-mono-data text-xs text-[var(--eh-text-tertiary)]">
                      {String(t.order).padStart(2, "0")}
                    </span>
                    <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">{t.title}</h2>
                  </div>
                  <p className="max-w-2xl text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                    {t.summary}
                  </p>
                  <div className="flex flex-wrap items-center gap-2 font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
                    <span className="inline-flex items-center gap-1 rounded bg-[var(--eh-inset)] px-2 py-0.5">
                      <BookOpen className="size-3" />
                      {t.docsCompleted}/{t.docsCount} docs
                    </span>
                    <span className="rounded bg-[var(--eh-inset)] px-2 py-0.5">
                      {t.challengesSolved}/{t.challengesCount} labs
                    </span>
                    {t.skillTags.map((tag) => (
                      <span key={tag} className="rounded bg-[var(--eh-inset)] px-2 py-0.5">
                        #{tag}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold text-[var(--eh-accent)]">
                  <span>Open Field Manual</span>
                  <ArrowRight className="size-4" />
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
