"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, FileText } from "lucide-react";
import { apiFetch, ChallengeDetail, TopicDetail } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { LabDock } from "@/components/LabDock";
import { MarkdownView } from "@/components/MarkdownView";

export default function TopicWorkspacePage() {
  const params = useParams<{ slug: string }>();
  const searchParams = useSearchParams();
  const { user, openAuthModal } = useAuth();

  const [topic, setTopic] = useState<TopicDetail | null>(null);
  const [activeDocSlug, setActiveDocSlug] = useState<string>("");
  const [selectedChallengeId, setSelectedChallengeId] = useState<string>("");
  const [challengeDetail, setChallengeDetail] = useState<ChallengeDetail | null>(null);
  const [loading, setLoading] = useState(true);

  const loadTopic = useCallback(async () => {
    if (!params.slug) return;
    const data = await apiFetch<TopicDetail>(`/api/v1/topics/${params.slug}`);
    setTopic(data);
    setActiveDocSlug((prev) => prev || data.docs[0]?.slug || "");
    const qsChal = searchParams.get("challenge");
    setSelectedChallengeId((prev) => qsChal || prev || data.challenges[0]?.id || "");
    setLoading(false);
  }, [params.slug, searchParams]);

  const loadChallengeDetail = useCallback(async (cid: string) => {
    if (!cid) {
      setChallengeDetail(null);
      return;
    }
    const detail = await apiFetch<ChallengeDetail>(`/api/v1/challenges/${cid}`);
    setChallengeDetail(detail);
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
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
        <div className="h-96 animate-pulse rounded-xl bg-[var(--eh-surface-1)]" />
      </div>
    );
  }

  if (!topic) {
    return (
      <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-8 text-center">
        <p className="text-sm text-[var(--eh-text-secondary)]">Topic not found.</p>
        <Link href="/topics" className="mt-3 inline-block text-xs text-[var(--eh-accent)] underline">
          Return to topics
        </Link>
      </div>
    );
  }

  const currentDoc = topic.docs.find((d) => d.slug === activeDocSlug) ?? topic.docs[0];

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/topics"
          className="inline-flex min-h-9 items-center gap-1.5 text-xs font-medium text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
        >
          <ArrowLeft className="size-3.5" />
          <span>All Topics</span>
        </Link>
        <div className="mt-2 flex flex-wrap items-baseline justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-balance">{topic.title}</h1>
            <p className="mt-1 max-w-3xl text-sm text-[var(--eh-text-tertiary)] text-pretty">{topic.summary}</p>
          </div>
          <span className="rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-1 font-mono-data text-xs uppercase text-[var(--eh-accent)]">
            {topic.pillar}
          </span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-2">
            {topic.docs.map((doc) => {
              const active = doc.slug === currentDoc?.slug;
              return (
                <button
                  key={doc.id}
                  type="button"
                  onClick={() => setActiveDocSlug(doc.slug)}
                  className={`inline-flex min-h-10 items-center gap-1.5 rounded-lg px-3 text-xs font-medium transition-colors ${
                    active
                      ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                      : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                  }`}
                >
                  <FileText className="size-3.5" />
                  <span>{doc.title}</span>
                  {doc.completed && <CheckCircle2 className="size-3.5 text-[var(--eh-accent)]" />}
                </button>
              );
            })}
          </div>

          {currentDoc && (
            <article className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-6">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--eh-border)] pb-3 text-xs text-[var(--eh-text-tertiary)]">
                <div className="flex items-center gap-3 font-mono-data">
                  <span>{currentDoc.readTimeMinutes} min read</span>
                  <span>{currentDoc.difficulty}</span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleMarkDocComplete(currentDoc.slug)}
                  className={`inline-flex min-h-9 items-center gap-1.5 rounded-lg px-3 font-medium ${
                    currentDoc.completed
                      ? "border border-emerald-500/30 bg-emerald-950/40 text-emerald-300"
                      : "border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)] hover:bg-[#1e2736]"
                  }`}
                >
                  <CheckCircle2 className="size-3.5" />
                  <span>{currentDoc.completed ? "Completed" : "Mark module complete"}</span>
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
                <div className="flex flex-wrap gap-1.5 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-2">
                  {topic.challenges.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setSelectedChallengeId(c.id)}
                      className={`min-h-10 rounded-lg px-3 text-xs font-medium ${
                        c.id === selectedChallengeId
                          ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                          : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                      }`}
                    >
                      {c.title}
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
            <div className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-6">
              <h3 className="text-sm font-semibold">Reference Topic Module</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
                This topic focuses on foundational attack methodology and defense checklists. Ready to contribute a
                hands-on container or K3s lab for it?
              </p>
              <Link
                href="/contribute"
                className="mt-4 inline-flex min-h-10 items-center rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-3 text-xs font-medium text-[var(--eh-text-primary)]"
              >
                Scaffold a lab with ehctl
              </Link>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
