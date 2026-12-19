"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Terminal } from "lucide-react";
import { BANNER_BOOT_LINES, BANNER_FOOTER, BANNER_TAGLINES } from "@/lib/banner";

export function BannerHero({
  topicsCount,
  challengesCount,
}: {
  topicsCount: number;
  challengesCount: number;
}) {
  const [taglineIndex, setTaglineIndex] = useState(0);
  const [typedLength, setTypedLength] = useState(BANNER_TAGLINES[0].length);
  const [motionOk, setMotionOk] = useState(false);

  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setMotionOk(!query.matches);
    sync();
    query.addEventListener("change", sync);
    return () => query.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    const current = BANNER_TAGLINES[taglineIndex] ?? BANNER_TAGLINES[0];
    if (!motionOk) {
      setTypedLength(current.length);
      return;
    }

    setTypedLength(0);
    let index = 0;
    const typeTimer = window.setInterval(() => {
      index += 1;
      setTypedLength(Math.min(index, current.length));
      if (index >= current.length) window.clearInterval(typeTimer);
    }, 26);
    const holdTimer = window.setTimeout(() => {
      setTaglineIndex((previous) => (previous + 1) % BANNER_TAGLINES.length);
    }, Math.max(4800, current.length * 26 + 2600));

    return () => {
      window.clearInterval(typeTimer);
      window.clearTimeout(holdTimer);
    };
  }, [taglineIndex, motionOk]);

  const currentTagline = BANNER_TAGLINES[taglineIndex] ?? BANNER_TAGLINES[0];
  const displayTagline = motionOk ? currentTagline.slice(0, typedLength) : currentTagline;

  return (
    <section
      aria-labelledby="hero-heading"
      className="eh-panel-raised p-5 sm:p-7 lg:p-8"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--eh-border)] pb-3">
        <span className="eh-kicker">Ethical Hacking // Field Range</span>
        <span className="eh-kicker hidden sm:inline">Web · Cloud · Network</span>
      </div>

      <div className="mt-6 grid gap-8 lg:grid-cols-12 lg:items-center">
        <div className="space-y-5 lg:col-span-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="eh-badge eh-badge-live">
              <span className="eh-live-dot" aria-hidden="true" />
              Authorized labs only
            </span>
            <span className="eh-badge eh-badge-neutral">{topicsCount} topic tracks</span>
            <span className="eh-badge eh-badge-neutral">{challengesCount} hands-on labs</span>
          </div>

          <div className="space-y-3">
            <h1
              id="hero-heading"
              className="text-3xl font-bold leading-[1.02] tracking-[-0.03em] text-balance text-[var(--eh-text-primary)] sm:text-4xl lg:text-[2.85rem]"
            >
              Ethical Hacking
              <span className="block text-[var(--eh-accent)]">Learning Range</span>
            </h1>
            <p className="max-w-[60ch] text-sm leading-relaxed text-[var(--eh-text-secondary)] text-pretty sm:text-base">
              Structured field manuals, isolated Docker and K3s labs, and guided walkthroughs covering Web
              applications, Cloud IAM/IMDS metadata, and Network pivoting.
            </p>
          </div>

          <div
            aria-label="Ethical hacking tagline"
            className="flex min-h-[3.5rem] items-start gap-2 border-l-2 border-[var(--eh-accent)] bg-[var(--eh-surface-2)] px-3 py-2.5"
          >
            <span className="font-mono-data text-xs font-semibold text-[var(--eh-accent)]" aria-hidden="true">
              &raquo;
            </span>
            <p className="font-mono-data text-[11px] leading-relaxed text-[var(--eh-text-secondary)] sm:text-xs">
              {displayTagline}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <Link href="/topics" className="eh-btn eh-btn-primary min-h-11">
              <span>Browse {topicsCount} Topics</span>
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
            <Link href="/contribute" className="eh-btn eh-btn-secondary min-h-11">
              <Terminal className="size-4" aria-hidden="true" />
              <span>Share a Challenge ({challengesCount} labs)</span>
            </Link>
          </div>

          <p className="flex items-start gap-2 text-xs leading-relaxed text-[var(--eh-text-tertiary)]">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-[var(--eh-success-fg)]" aria-hidden="true" />
            <span>Every environment is isolated, short-lived, and delivers its flag per session.</span>
          </p>
        </div>

        <div className="lg:col-span-6">
          <div className="eh-terminal min-w-0 overflow-hidden">
            <div className="eh-terminal-header flex items-center justify-between gap-3 px-3 py-2">
              <div className="flex items-center gap-1.5" aria-hidden="true">
                <span className="eh-terminal-square" />
                <span className="eh-terminal-square" />
                <span className="eh-terminal-square eh-terminal-square-fill" />
              </div>
              <span className="truncate font-mono-data text-[10px] text-[var(--eh-term-dim)]">
                operator@ethical-hacking:~$ ./ethical_hacking_banner.py
              </span>
            </div>

            <div className="space-y-4 p-4 sm:p-5">
              <p className="font-mono-data text-2xl font-bold leading-none tracking-[-0.02em] text-[var(--eh-term-green)] sm:text-3xl lg:text-[2.1rem]">
                Ethical Hacking
              </p>

              <div className="border-t border-[var(--eh-term-border)] pt-3">
                <p className="min-h-[2.75rem] font-mono-data text-[11px] leading-relaxed text-[var(--eh-term-amber)] sm:text-xs">
                  <span className="text-[var(--eh-term-green)]" aria-hidden="true">
                    &raquo;{" "}
                  </span>
                  {displayTagline}
                  <span className="eh-cursor ml-1" aria-hidden="true" />
                </p>
              </div>

              <div className="grid gap-1.5 font-mono-data text-[10px] leading-relaxed sm:text-[11px]">
                {BANNER_BOOT_LINES.map((line) => (
                  <div key={line} className="flex items-center gap-2">
                    <span className="shrink-0 text-[var(--eh-term-green)]">[ OK ]</span>
                    <span className="text-[var(--eh-term-dim)]">{line}</span>
                  </div>
                ))}
              </div>

              <div className="space-y-1.5 border-t border-[var(--eh-term-border)] pt-3">
                <div className="flex items-center justify-between font-mono-data text-[10px] text-[var(--eh-term-dim)]">
                  <span>Scope check</span>
                  <span className="text-[var(--eh-term-cyan)]">100%</span>
                </div>
                <div className="h-2 overflow-hidden border border-[var(--eh-term-border)] bg-[var(--eh-term-surface)]">
                  <div className="eh-boot-progress h-full w-full bg-[var(--eh-term-green)]" />
                </div>
              </div>

              <p className="border-t border-[var(--eh-term-border)] pt-3 font-mono-data text-[10px] text-[var(--eh-term-dim)] sm:text-[11px]">
                {BANNER_FOOTER}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
