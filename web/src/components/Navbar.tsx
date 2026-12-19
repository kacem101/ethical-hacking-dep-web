"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BookOpen,
  Clock,
  ExternalLink,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Plus,
  Square,
  Terminal,
  TrendingUp,
} from "lucide-react";
import { formatCountdown } from "@/lib/semantic";
import { useActiveInstances } from "./ActiveInstancesProvider";
import { useAuth } from "./AuthProvider";
import { ThemeToggle } from "./ThemeToggle";

export function Navbar() {
  const pathname = usePathname();
  const { user, openAuthModal, logout } = useAuth();
  const {
    instances,
    activeCount,
    maxActiveInstances,
    nowMs,
    busyId,
    lastError,
    extendInstance,
    stopInstance,
  } = useActiveInstances();
  const [trayOpen, setTrayOpen] = useState(false);
  const trayRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!trayOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setTrayOpen(false);
    };
    const onMouseDown = (e: MouseEvent) => {
      if (trayRef.current && !trayRef.current.contains(e.target as Node)) {
        setTrayOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mousedown", onMouseDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("mousedown", onMouseDown);
    };
  }, [trayOpen]);

  const links = [
    { href: "/", label: "Dashboard", icon: LayoutDashboard },
    { href: "/topics", label: "Topics", icon: BookOpen },
    { href: "/progress", label: "Skill Matrix", icon: TrendingUp },
    { href: "/contribute", label: "Contribute", icon: GitBranch },
  ];

  if (user?.role === "admin") {
    links.push({ href: "/admin", label: "Admin", icon: Terminal });
  }

  return (
    <header className="sticky top-0 z-30 border-b border-[var(--eh-border)] bg-[var(--eh-canvas)]">
      <div className="mx-auto flex h-16 max-w-[1380px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-5">
          <Link href="/" className="flex min-h-11 shrink-0 items-center gap-2.5">
            <span className="flex size-9 shrink-0 items-center justify-center border border-[var(--eh-cta-bg)] bg-[var(--eh-cta-bg)] font-mono-data text-[11px] font-bold tracking-[-0.05em] text-[var(--eh-cta-fg)]">
              EH
            </span>
            <span className="hidden flex-col leading-none sm:flex">
              <span className="text-sm font-bold tracking-tight text-[var(--eh-text-primary)]">
                Ethical Hacking
              </span>
              <span className="mt-1 font-mono-data text-[9px] uppercase tracking-[0.16em] text-[var(--eh-text-tertiary)]">
                Field Range
              </span>
            </span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
            {links.map((item) => {
              const Icon = item.icon;
              const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex min-h-10 items-center gap-2 border-b-2 px-3 text-sm font-medium transition-colors ${
                    active
                      ? "border-[var(--eh-accent)] bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                      : "border-transparent text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-1)] hover:text-[var(--eh-text-primary)]"
                  }`}
                >
                  <Icon className="size-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <ThemeToggle />

          {user ? (
            <>
              <div ref={trayRef} className="relative">
                <button
                  type="button"
                  onClick={() => setTrayOpen((prev) => !prev)}
                  aria-expanded={trayOpen}
                  aria-label="Running lab instances"
                  className={`eh-btn eh-btn-sm ${
                    activeCount > 0
                      ? "border-[var(--eh-live-border)] bg-[var(--eh-live-bg)] text-[var(--eh-live-fg)]"
                      : "eh-btn-ghost"
                  }`}
                >
                  {activeCount > 0 ? (
                    <span className="eh-live-dot" aria-hidden="true" />
                  ) : (
                    <Activity className="size-3.5" aria-hidden="true" />
                  )}
                  <span className="font-mono-data">
                    {activeCount}/{maxActiveInstances} labs
                  </span>
                </button>

                {trayOpen && (
                  <div
                    role="region"
                    aria-label="Running labs drawer"
                    className="eh-panel-raised absolute right-0 top-12 z-40 max-h-[min(72dvh,36rem)] w-[min(92vw,25rem)] overflow-y-auto p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2 border-b border-[var(--eh-border)] pb-2">
                      <span className="eh-kicker text-[var(--eh-text-secondary)]">
                        Active Lab Instances ({activeCount}/{maxActiveInstances})
                      </span>
                      <Link
                        href="/topics"
                        onClick={() => setTrayOpen(false)}
                        className="shrink-0 text-[11px] font-semibold text-[var(--eh-accent)] hover:underline"
                      >
                        Browse topics &rarr;
                      </Link>
                    </div>

                    {lastError && (
                      <p role="alert" className="eh-alert eh-alert-danger mt-2.5">
                        {lastError}
                      </p>
                    )}

                    {instances.length === 0 ? (
                      <p className="py-5 text-center text-xs text-[var(--eh-text-tertiary)]">
                        No lab containers or K3s pods running right now.
                      </p>
                    ) : (
                      <div className="mt-2.5 space-y-2.5">
                        {instances.map((inst) => {
                          const isBusy = busyId === inst.id;
                          return (
                            <div
                              key={inst.id}
                              className="eh-edge-left-live eh-panel-inset space-y-2 p-2.5"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <Link
                                  href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                                  onClick={() => setTrayOpen(false)}
                                  className="text-xs font-semibold text-[var(--eh-text-primary)] hover:text-[var(--eh-live-fg)]"
                                >
                                  {inst.challengeTitle}
                                </Link>
                                <span className="inline-flex shrink-0 items-center gap-1 font-mono-data text-[11px] text-[var(--eh-warning-fg)]">
                                  <Clock className="size-3" aria-hidden="true" />
                                  {formatCountdown(inst.expiresAtUtc, nowMs)}
                                </span>
                              </div>

                              <div className="flex items-center justify-between gap-2 font-mono-data text-[11px]">
                                <span className="uppercase text-[var(--eh-live-fg)]">
                                  {inst.driver} · {inst.shortId}
                                </span>
                                <a
                                  href={inst.accessUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-[var(--eh-accent)] hover:underline"
                                >
                                  <span>Open Lab</span>
                                  <ExternalLink className="size-3" aria-hidden="true" />
                                </a>
                              </div>

                              <div className="flex items-center justify-end gap-1.5 border-t border-[var(--eh-border)] pt-2">
                                <button
                                  type="button"
                                  disabled={isBusy}
                                  onClick={() => void extendInstance(inst.id)}
                                  className="eh-btn eh-btn-ghost eh-btn-xs"
                                >
                                  <Plus className="size-3" aria-hidden="true" />
                                  <span>+30m</span>
                                </button>
                                <button
                                  type="button"
                                  disabled={isBusy}
                                  onClick={() => void stopInstance(inst.id)}
                                  className="eh-btn eh-btn-danger eh-btn-xs"
                                >
                                  <Square className="size-3" aria-hidden="true" />
                                  <span>{isBusy ? "Stopping..." : "Stop"}</span>
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <span className="eh-badge eh-badge-neutral hidden min-h-10 items-center px-3 lg:inline-flex">
                <span className="font-sans text-xs font-medium normal-case text-[var(--eh-text-primary)]">
                  {user.username}
                </span>
                <span className="text-[var(--eh-text-tertiary)]">{user.role}</span>
              </span>

              <button
                type="button"
                onClick={() => void logout()}
                aria-label="Sign out"
                className="eh-btn eh-btn-ghost eh-btn-sm"
              >
                <LogOut className="size-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={openAuthModal}
              className="eh-btn eh-btn-primary eh-btn-sm"
            >
              Sign in
            </button>
          )}
        </div>
      </div>

      <nav
        aria-label="Mobile navigation"
        className="flex items-center gap-1 overflow-x-auto border-t border-[var(--eh-border)] px-4 py-1.5 md:hidden"
      >
        {links.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`min-h-10 shrink-0 border-b-2 px-3 py-2 text-xs font-medium ${
                active
                  ? "border-[var(--eh-accent)] bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                  : "border-transparent text-[var(--eh-text-tertiary)]"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}
