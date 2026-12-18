"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, BookCheck, FileText, RefreshCw, ShieldCheck } from "lucide-react";
import { apiFetch, ApiProblemError, ChallengeDetail, TopicDetail } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { LabDock } from "@/components/LabDock";
import { MarkdownView } from "@/components/MarkdownView";
import { RunningLabsPanel } from "@/components/RunningLabsPanel";

function TopicWorkspaceContent() {
  const params = useParams<{ slug: string }>();
  const searchParams = useSearchParams();
  const { user, openAuthModal } = useAuth();

  const [topic, setTopic] = useState<TopicDetail | null>(null);
  const [activeDocSlug, setActiveDocSlug] = useState<string>("");
  const [selectedChallengeId, setSelectedChallengeId] = useState<string>("");
  const [challengeDetail, setChallengeDetail] = useState<ChallengeDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const loadTopic = useCallback(async () => {
    if (!params.slug) return;
    try {
      setLoadError(null);
      const data = await apiFetch<TopicDetail>(`/api/v1/topics/${params.slug}`);
      setTopic(data);
      const qsDoc = searchParams.get("doc");
      setActiveDocSlug((prev) => qsDoc || prev || data.docs[0]?.slug || "");
      const qsChal = searchParams.get("challenge");
      setSelectedChallengeId((prev) => qsChal || prev || data.challenges[0]?.id || "");
    } catch (err) {
      setTopic(null);
      setLoadError(
        err instanceof ApiProblemError
          ? err.detail || err.title
          : "Unable to load this topic. Check that the range API is reachable and try again."
      );
    } finally {
      setLoading(false);
    }
  }, [params.slug, searchParams]);

  const loadChallengeDetail = useCallback(async (cid: string) => {
    if (!cid) {
      setChallengeDetail(null);
      return;
    }
    try {
      const detail = await apiFetch<ChallengeDetail>(`/api/v1/challenges/${cid}`);
      setChallengeDetail(detail);
    } catch {
      setChallengeDetail(null);
    }
  }, []);

  useEffect(() => {
    void loadTopic();
  }, [loadTopic]);

  useEffect(() => {
    if (selectedChallengeId) {
      void loadChallengeDetail(selectedChallengeId);
    }
  }, [selectedChallengeId, loadChallengeDetail, user]);

  const handleMarkDocComplete = async (docSlug: string) => {
    if (!user) {
      openAuthModal();
      return;
    }
    if (!topic) return;
    await apiFetch(`/api/v1/topics/${topic.id}/docs/${docSlug}/complete`, { method: "POST" });
    await loadTopic();
  };

  if (loading) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading topic workspace">
        <div className="eh-panel h-24 animate-pulse" />
        <div className="eh-panel h-96 animate-pulse" />
      </div>
    );
  }

  if (!topic) {
    return (
      <div className="eh-panel p-8 text-center">
        <p className="text-sm text-[var(--eh-text-secondary)]">
          {loadError ?? "Topic not found."}
        </p>
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          <button
            type="button"
            onClick={() => {
              setLoading(true);
              void loadTopic();
            }}
            className="eh-btn eh-btn-primary"
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            <span>Retry</span>
          </button>
          <Link href="/topics" className="eh-btn eh-btn-secondary">
            Return to topics
          </Link>
        </div>
      </div>
    );
  }

  const currentDoc = topic.docs.find((d) => d.slug === activeDocSlug) ?? topic.docs[0];
  const docsRead = topic.docs.filter((d) => d.completed).length;
  const labsSolved = topic.challenges.filter((c) => c.isSolved).length;

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/topics"
          className="inline-flex min-h-10 items-center gap-1.5 text-xs font-medium text-[var(--eh-text-tertiary)] transition-colors hover:text-[var(--eh-text-primary)]"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          <span>All Topics</span>
        </Link>
        <div className="mt-1 flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
              {topic.title}
            </h1>
            <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
              {topic.summary}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 font-mono-data text-xs">
            <span className="eh-badge eh-badge-info">
              {docsRead}/{topic.docs.length} modules read
            </span>
            {topic.challenges.length > 0 && (
              <span className="eh-badge eh-badge-success">
                {labsSolved}/{topic.challenges.length} labs solved
              </span>
            )}
            <span className="eh-badge eh-badge-neutral uppercase">{topic.pillar}</span>
          </div>
        </div>
      </div>

      <RunningLabsPanel
        compactWhenEmpty
        onChanged={async () => {
          await loadTopic();
          if (selectedChallengeId) {
            await loadChallengeDetail(selectedChallengeId);
          }
        }}
      />

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <div
            aria-label="Reading modules"
            className="flex flex-wrap items-center gap-1.5 border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-2"
          >
            {topic.docs.map((doc) => {
              const active = doc.slug === currentDoc?.slug;
              return (
                <button
                  key={doc.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setActiveDocSlug(doc.slug)}
                  className={`inline-flex min-h-10 items-center gap-1.5 border px-3 text-xs font-medium transition-colors ${
                    active
                      ? "border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                      : doc.completed
                        ? "border-[var(--eh-info-border)] bg-[var(--eh-info-bg)] text-[var(--eh-info-fg)] hover:border-[var(--eh-info-fg)]"
                        : "border-transparent text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-secondary)]"
                  }`}
                >
                  {doc.completed ? (
                    <BookCheck className="size-3.5" aria-hidden="true" />
                  ) : (
                    <FileText className="size-3.5" aria-hidden="true" />
                  )}
                  <span>{doc.title}</span>
                </button>
              );
            })}
          </div>

          {currentDoc && (
            <article className="eh-panel p-6">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--eh-border)] pb-3 text-xs text-[var(--eh-text-tertiary)]">
                <div className="flex items-center gap-3 font-mono-data">
                  <span>{currentDoc.readTimeMinutes} min read</span>
                  <span className="uppercase">{currentDoc.difficulty}</span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleMarkDocComplete(currentDoc.slug)}
                  className={`eh-btn eh-btn-sm ${
                    currentDoc.completed
                      ? "border-[var(--eh-info-border)] bg-[var(--eh-info-bg)] text-[var(--eh-info-fg)] hover:border-[var(--eh-info-fg)]"
                      : "eh-btn-secondary"
                  }`}
                >
                  <BookCheck className="size-3.5" aria-hidden="true" />
                  <span>{currentDoc.completed ? "Module Read" : "Mark module complete"}</span>
                </button>
              </div>
              <MarkdownView content={currentDoc.markdownBody} />
            </article>
          )}
        </section>

        <aside className="space-y-4 lg:col-span-5">
          {topic.challenges.length > 0 ? (
            <>
              {topic.challenges.length > 1 && (
                <div
                  aria-label="Select challenge lab"
                  className="flex flex-wrap gap-1.5 border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-2"
                >
                  {topic.challenges.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      aria-pressed={c.id === selectedChallengeId}
                      onClick={() => setSelectedChallengeId(c.id)}
                      className={`inline-flex min-h-10 items-center gap-1.5 border px-3 text-xs font-medium transition-colors ${
                        c.id === selectedChallengeId
                          ? "border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                          : "border-transparent text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-secondary)]"
                      }`}
                    >
                      {c.activeInstance && (
                        <span className="eh-live-dot text-[var(--eh-live-fg)]" aria-hidden="true" />
                      )}
                      {c.isSolved && (
                        <ShieldCheck
                          className={`size-3.5 ${
                            c.isGuidedSolve
                              ? "text-[var(--eh-warning-fg)]"
                              : "text-[var(--eh-success-fg)]"
                          }`}
                          aria-hidden="true"
                        />
                      )}
                      <span>{c.title}</span>
                    </button>
                  ))}
                </div>
              )}

              {challengeDetail && (
                <LabDock
                  challenge={challengeDetail}
                  onUpdated={async () => {
                    await loadTopic();
                    await loadChallengeDetail(challengeDetail.id);
                  }}
                />
              )}
            </>
          ) : (
            <div className="eh-panel p-6">
              <h3 className="text-sm font-semibold text-[var(--eh-text-primary)]">Reference Topic Module</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                This topic focuses on foundational attack methodology and defense checklists. Ready to contribute a
                hands-on container or K3s lab for it?
              </p>
              <Link href="/contribute" className="eh-btn eh-btn-secondary mt-4">
                Scaffold a lab with ehctl
              </Link>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

export default function TopicWorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-4" role="status" aria-label="Loading topic workspace">
          <div className="eh-panel h-24 animate-pulse" />
          <div className="eh-panel h-96 animate-pulse" />
        </div>
      }
    >
      <TopicWorkspaceContent />
    </Suspense>
  );
}
