"use client";

import Link from "next/link";
import { ArrowRight, Terminal } from "lucide-react";

const ASCII_BANNER = `  _____ _____ _   _ ___ ____    _    _       _   _    _    ____ _  _____ _   _  ____
 | ____|_   _| | | |_ _/ ___|  / \\  | |     | | | |  / \\  / ___| |/ /_ _| \\ | |/ ___|
 |  _|   | | | |_| || | |     / _ \\ | |     | |_| | / _ \\| |   | ' / | ||  \\| | |  _
 | |___  | | |  _  || | |___ / ___ \\| |___  |  _  |/ ___ \\ |___| . \\ | || |\\  | |_| |
 |_____| |_| |_| |_|___\\____/_/   \\_\\_____| |_| |_/_/   \\_\\____|_|\\_\\___|_| \\_|\\____|`;

export function BannerHero({
  topicsCount,
  challengesCount,
}: {
  topicsCount: number;
  challengesCount: number;
}) {
  return (
    <section className="rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-6">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-2xl space-y-3">
          <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
            Ethical Hacking Learning Range
          </h1>
          <p className="text-sm leading-relaxed text-[var(--eh-text-secondary)] text-pretty">
            Structured field manuals, isolated Docker and K3s attack labs, and guided walkthroughs covering Web
            applications, Cloud IAM/IMDS metadata, and Network pivoting.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/topics"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[var(--eh-accent)] px-4 text-sm font-semibold text-slate-950 transition-colors hover:bg-[var(--eh-accent-hover)] active:scale-[0.98]"
            >
              <span>Browse {topicsCount} Topics</span>
              <ArrowRight className="size-4" />
            </Link>
            <Link
              href="/contribute"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-4 text-sm font-medium text-[var(--eh-text-primary)] hover:bg-[#1e2736]"
            >
              <Terminal className="size-4 text-[var(--eh-accent)]" />
              <span>Share a Challenge ({challengesCount} live)</span>
            </Link>
          </div>
        </div>

        <div className="overflow-x-auto rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] p-4">
          <pre
            aria-label="Ethical Hacking banner"
            className="font-mono-data text-[10px] leading-tight text-[var(--eh-accent)] sm:text-[11px]"
          >
            {ASCII_BANNER}
          </pre>
          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--eh-border)] pt-2 font-mono-data text-[11px] text-[var(--eh-text-tertiary)]">
            <span>WEB · CLOUD · NET LABS</span>
            <span>EH&#123;...&#125; · DOCKER + K3S</span>
          </div>
        </div>
      </div>
    </section>
  );
}
