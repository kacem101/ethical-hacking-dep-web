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
  Shield,
  Square,
  Terminal,
  TrendingUp,
} from "lucide-react";
import { formatCountdown } from "@/lib/semantic";
import { useActiveInstances } from "./ActiveInstancesProvider";
import { useAuth } from "./AuthProvider";

export function Navbar() {
  const pathname = usePathname();
  const { user, openAuthModal, logout } = useAuth();
  const {
    instances,
    activeCount,
    maxActiveInstances,
    nowMs,
    busyId,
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
    <header className="sticky top-0 z-30 border-b border-[var(--eh-border)] bg-[var(--eh-canvas)]/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-[1380px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-6">
          <Link
            href="/"
            className="flex min-h-11 items-center gap-2.5 text-sm font-semibold tracking-tight text-[var(--eh-text-primary)]"
          >
            <span className="flex size-8 items-center justify-center rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] text-sky-400">
              <Shield className="size-4" />
            </span>
            <span>Ethical Hacking</span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
            {links.map((item) => {
              const Icon = item.icon;
              const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium transition-colors ${
                    active
                      ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                      : "text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-1)] hover:text-[var(--eh-text-secondary)]"
                  }`}
                >
                  <Icon className="size-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          {user ? (
            <>
              <div ref={trayRef} className="relative">
                <button
                  type="button"
                  onClick={() => setTrayOpen((prev) => !prev)}
                  aria-expanded={trayOpen}
                  aria-label="Running lab instances"
                  className={`inline-flex min-h-10 items-center gap-2 rounded-lg border px-3 text-xs font-medium transition-colors ${
                    activeCount > 0
                      ? "border-teal-500/40 bg-teal-950/40 text-teal-200 hover:bg-teal-950/65"
                      : "border-[var(--eh-border)] bg-[var(--eh-surface-1)] text-[var(--eh-text-tertiary)] hover:border-[var(--eh-border-strong)] hover:text-[var(--eh-text-secondary)]"
                  }`}
                >
                  {activeCount > 0 ? (
                    <span className="relative flex size-2">
                      <span className="absolute inline-flex size-full animate-ping rounded-full bg-teal-400 opacity-75" />
                      <span className="relative inline-flex size-2 rounded-full bg-teal-400" />
                    </span>
                  ) : (
                    <Activity className="size-3.5" />
                  )}
                  <span className="font-mono-data">
                    {activeCount}/{maxActiveInstances} labs
                  </span>
                </button>

                {trayOpen && (
                  <div
                    role="region"
                    aria-label="Running labs drawer"
                    className="absolute right-0 top-12 z-40 w-[min(92vw,24rem)] rounded-xl border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] p-3.5 shadow-2xl"
                  >
                    <div className="flex items-center justify-between border-b border-[var(--eh-border)] pb-2">
                      <span className="text-xs font-semibold text-[var(--eh-text-primary)]">
                        Active Lab Instances ({activeCount}/{maxActiveInstances})
                      </span>
                      <Link
                        href="/topics"
                        onClick={() => setTrayOpen(false)}
                        className="text-[11px] font-medium text-sky-300 hover:underline"
                      >
                        Browse topics →
                      </Link>
                    </div>

                    {instances.length === 0 ? (
                      <p className="py-4 text-center text-xs text-[var(--eh-text-tertiary)]">
                        No lab containers or K3s pods running right now.
                      </p>
                    ) : (
                      <div className="mt-2.5 space-y-2.5">
                        {instances.map((inst) => (
                          <div
                            key={inst.id}
                            className="space-y-2 rounded-lg border border-teal-500/25 bg-[var(--eh-inset)] p-2.5"
                          >
                            <div className="flex items-start justify-between gap-2">
                              <Link
                                href={`/topics/${encodeURIComponent(inst.topicId)}?challenge=${encodeURIComponent(inst.challengeId)}`}
                                onClick={() => setTrayOpen(false)}
                                className="text-xs font-semibold text-[var(--eh-text-primary)] hover:text-teal-300"
                              >
                                {inst.challengeTitle}
                              </Link>
                              <span className="inline-flex shrink-0 items-center gap-1 font-mono-data text-[11px] text-amber-300">
                                <Clock className="size-3" />
                                {formatCountdown(inst.expiresAtUtc, nowMs)}
                              </span>
                            </div>

                            <div className="flex items-center justify-between gap-2 font-mono-data text-[11px]">
                              <span className="text-teal-300">
                                {inst.driver.toUpperCase()} · {inst.shortId}
                              </span>
                              <a
                                href={inst.accessUrl}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 text-sky-300 hover:underline"
                              >
                                <span>Open Lab</span>
                                <ExternalLink className="size-3" />
                              </a>
                            </div>

                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                type="button"
                                disabled={busyId === inst.id}
                                onClick={() => void extendInstance(inst.id)}
                                className="inline-flex min-h-7 items-center gap-1 rounded border border-[var(--eh-border-strong)] bg-[var(--eh-surface-2)] px-2 text-[11px] text-[var(--eh-text-secondary)] hover:text-[var(--eh-text-primary)] disabled:opacity-50"
                              >
                                <Plus className="size-3" />
                                <span>+30m</span>
                              </button>
                              <button
                                type="button"
                                disabled={busyId === inst.id}
                                onClick={() => void stopInstance(inst.id)}
                                className="inline-flex min-h-7 items-center gap-1 rounded border border-red-500/35 bg-red-950/40 px-2 text-[11px] text-red-200 hover:bg-red-900/50 disabled:opacity-50"
                              >
                                <Square className="size-3" />
                                <span>{busyId === inst.id ? "..." : "Stop"}</span>
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <span className="hidden rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-1.5 text-xs font-medium text-[var(--eh-text-secondary)] sm:inline-flex">
                {user.username}
                <span className="ml-2 font-mono-data text-[var(--eh-text-tertiary)]">{user.role}</span>
              </span>
              <button
                type="button"
                onClick={() => void logout()}
                aria-label="Sign out"
                className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 text-xs font-medium text-[var(--eh-text-secondary)] hover:border-[var(--eh-border-strong)] hover:text-[var(--eh-text-primary)]"
              >
                <LogOut className="size-3.5" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={openAuthModal}
              className="min-h-10 rounded-lg bg-[var(--eh-cta-bg)] px-4 text-sm font-semibold text-[var(--eh-cta-fg)] transition-colors hover:bg-[var(--eh-cta-hover)] active:scale-[0.98]"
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
              className={`min-h-10 shrink-0 rounded-md px-3 py-2 text-xs font-medium ${
                active
                  ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                  : "text-[var(--eh-text-tertiary)]"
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
