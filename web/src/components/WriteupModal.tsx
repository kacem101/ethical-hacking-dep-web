"use client";

import { useState } from "react";
import * as AlertDialog from "@radix-ui/react-alert-dialog";
import * as Dialog from "@radix-ui/react-dialog";
import * as Tabs from "@radix-ui/react-tabs";
import { BookOpenCheck, FileX2, MessageSquarePlus, X } from "lucide-react";
import { apiFetch, ApiProblemError, StudyNote, WriteupData } from "@/lib/api";
import { writeupMeta } from "@/lib/semantic";
import { useAuth } from "./AuthProvider";
import { MarkdownView } from "./MarkdownView";

export function WriteupModal({
  challengeId,
  challengeTitle,
  isSolved,
  alreadyRevealed,
  hasWriteup = true,
  studyNotesCount = 0,
  onRevealed,
}: {
  challengeId: string;
  challengeTitle: string;
  isSolved: boolean;
  alreadyRevealed: boolean;
  hasWriteup?: boolean;
  studyNotesCount?: number;
  onRevealed?: () => Promise<void> | void;
}) {
  const { user, openAuthModal } = useAuth();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [open, setOpen] = useState(false);
  const [writeup, setWriteup] = useState<WriteupData | null>(null);
  const [notes, setNotes] = useState<StudyNote[]>([]);
  const [loading, setLoading] = useState(false);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteBody, setNoteBody] = useState("");
  const [noteErr, setNoteErr] = useState<string | null>(null);

  const loadAndOpen = async (recordReveal: boolean) => {
    setLoading(true);
    try {
      const endpoint =
        recordReveal && user
          ? `/api/v1/challenges/${challengeId}/writeup/reveal`
          : `/api/v1/challenges/${challengeId}/writeup`;
      const method = recordReveal && user ? "POST" : "GET";
      const [wu, noteList] = await Promise.all([
        apiFetch<WriteupData>(endpoint, { method }),
        apiFetch<StudyNote[]>(`/api/v1/challenges/${challengeId}/notes`),
      ]);
      setWriteup(wu);
      setNotes(noteList);
      setOpen(true);
      if (recordReveal && onRevealed) {
        await onRevealed();
      }
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerClick = () => {
    if (!hasWriteup || isSolved || alreadyRevealed) {
      void loadAndOpen(false);
    } else {
      setConfirmOpen(true);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      openAuthModal();
      return;
    }
    setNoteErr(null);
    try {
      const created = await apiFetch<StudyNote>(`/api/v1/challenges/${challengeId}/notes`, {
        method: "POST",
        body: JSON.stringify({ title: noteTitle, markdownBody: noteBody }),
      });
      setNotes((prev) => [created, ...prev]);
      setNoteTitle("");
      setNoteBody("");
    } catch (err) {
      setNoteErr(err instanceof ApiProblemError ? err.detail : "Failed to save study note.");
    }
  };

  const wu = writeupMeta({ hasWriteup, isSolved, writeupRevealed: alreadyRevealed });
  const triggerLabel = !hasWriteup
    ? studyNotesCount > 0
      ? `Notes (${studyNotesCount})`
      : "No Writeup · Notes"
    : alreadyRevealed && !isSolved
      ? "Writeup (Revealed)"
      : isSolved
        ? "Walkthrough"
        : "Show Writeup";

  return (
    <>
      <button
        type="button"
        onClick={handleTriggerClick}
        disabled={loading}
        className={`inline-flex min-h-10 items-center gap-1.5 rounded-lg border px-3 text-xs font-medium transition-colors ${wu.buttonClass}`}
      >
        {hasWriteup ? (
          <BookOpenCheck className="size-3.5" />
        ) : (
          <FileX2 className="size-3.5" />
        )}
        <span>{loading ? "Loading..." : triggerLabel}</span>
        {hasWriteup && studyNotesCount > 0 && (
          <span className="ml-0.5 rounded bg-black/30 px-1.5 py-0.5 font-mono-data text-[10px]">
            {studyNotesCount} notes
          </span>
        )}
      </button>

      <AlertDialog.Root open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialog.Portal>
          <AlertDialog.Overlay className="fixed inset-0 z-40 bg-black/75" />
          <AlertDialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-xl border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] p-5 shadow-xl">
            <AlertDialog.Title className="text-base font-semibold">Reveal official writeup?</AlertDialog.Title>
            <AlertDialog.Description className="mt-1.5 text-xs leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
              Studying the walkthrough for &ldquo;{challengeTitle}&rdquo; is encouraged whenever you are learning a new
              technique. Solving after revealing is recorded in your Skill Matrix as a{" "}
              <strong className="text-[var(--eh-text-secondary)]">Guided Solve</strong>.
            </AlertDialog.Description>
            <div className="mt-4 flex justify-end gap-2">
              <AlertDialog.Cancel asChild>
                <button
                  type="button"
                  className="min-h-10 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-3 text-xs font-medium"
                >
                  Keep trying
                </button>
              </AlertDialog.Cancel>
              <AlertDialog.Action asChild>
                <button
                  type="button"
                  onClick={() => {
                    setConfirmOpen(false);
                    void loadAndOpen(true);
                  }}
                  className="min-h-10 rounded-lg bg-[var(--eh-cta-bg)] px-3 text-xs font-semibold text-[var(--eh-cta-fg)] hover:bg-[var(--eh-cta-hover)]"
                >
                  Show Walkthrough
                </button>
              </AlertDialog.Action>
            </div>
          </AlertDialog.Content>
        </AlertDialog.Portal>
      </AlertDialog.Root>

      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-black/80" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 flex max-h-[86dvh] w-[95vw] max-w-3xl -translate-x-1/2 -translate-y-1/2 flex-col rounded-xl border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] shadow-2xl focus:outline-none">
            <div className="flex items-center justify-between border-b border-[var(--eh-border)] px-6 py-4">
              <div>
                <Dialog.Title className="text-base font-semibold text-balance">{challengeTitle}</Dialog.Title>
                <Dialog.Description className="text-xs text-[var(--eh-text-tertiary)]">
                  Walkthrough (`solution/WRITEUP.md`) and shared member study notes
                </Dialog.Description>
              </div>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Close writeup dialog"
                  className="inline-flex size-10 items-center justify-center rounded-lg text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
                >
                  <X className="size-4" />
                </button>
              </Dialog.Close>
            </div>

            <Tabs.Root defaultValue={hasWriteup ? "official" : "notes"} className="flex min-h-0 flex-1 flex-col">
              <Tabs.List className="flex gap-2 border-b border-[var(--eh-border)] bg-[var(--eh-inset)] px-6 py-2">
                <Tabs.Trigger
                  value="official"
                  className="min-h-9 rounded-md px-3 text-xs font-medium text-[var(--eh-text-tertiary)] data-[state=active]:bg-[var(--eh-surface-2)] data-[state=active]:text-[var(--eh-text-primary)]"
                >
                  Official Writeup
                </Tabs.Trigger>
                <Tabs.Trigger
                  value="notes"
                  className="min-h-9 rounded-md px-3 text-xs font-medium text-[var(--eh-text-tertiary)] data-[state=active]:bg-[var(--eh-surface-2)] data-[state=active]:text-[var(--eh-text-primary)]"
                >
                  Study Notes ({notes.length})
                </Tabs.Trigger>
              </Tabs.List>

              <div className="flex-1 overflow-y-auto px-6 py-5">
                <Tabs.Content value="official">
                  {writeup && <MarkdownView content={writeup.markdownBody} />}
                </Tabs.Content>

                <Tabs.Content value="notes" className="space-y-6">
                  <form onSubmit={handleAddNote} className="space-y-3 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] p-4">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[var(--eh-text-primary)]">
                      <MessageSquarePlus className="size-4 text-[var(--eh-accent)]" />
                      <span>Share a Study Note or Alternative Technique</span>
                    </div>
                    <input
                      type="text"
                      required
                      value={noteTitle}
                      onChange={(e) => setNoteTitle(e.target.value)}
                      placeholder="Short summary (e.g. Bypassing via curl + jq)"
                      className="h-10 w-full rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 text-xs text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                    />
                    <textarea
                      required
                      rows={4}
                      value={noteBody}
                      onChange={(e) => setNoteBody(e.target.value)}
                      placeholder="Markdown notes, takeaways, or remediation tips..."
                      className="w-full rounded-md border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-3 font-mono-data text-xs text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                    />
                    {noteErr && <p className="text-xs text-red-300">{noteErr}</p>}
                    <button
                      type="submit"
                      className="min-h-10 rounded-lg bg-[var(--eh-cta-bg)] px-4 text-xs font-semibold text-[var(--eh-cta-fg)] hover:bg-[var(--eh-cta-hover)]"
                    >
                      Post Study Note
                    </button>
                  </form>

                  {notes.length === 0 ? (
                    <p className="text-xs text-[var(--eh-text-tertiary)]">
                      No peer study notes yet. Be the first member to share your notes!
                    </p>
                  ) : (
                    <div className="space-y-4">
                      {notes.map((n) => (
                        <article
                          key={n.id}
                          className="rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-2)] p-4"
                        >
                          <div className="mb-2 flex items-center justify-between gap-2 text-xs">
                            <span className="font-semibold text-[var(--eh-text-primary)]">{n.title}</span>
                            <span className="font-mono-data text-[var(--eh-text-tertiary)]">@{n.authorUsername}</span>
                          </div>
                          <MarkdownView content={n.markdownBody} />
                        </article>
                      ))}
                    </div>
                  )}
                </Tabs.Content>
              </div>
            </Tabs.Root>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  );
}
