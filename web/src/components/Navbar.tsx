"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, GitBranch, LayoutDashboard, LogOut, Shield, Terminal, TrendingUp } from "lucide-react";
import { useAuth } from "./AuthProvider";

export function Navbar() {
  const pathname = usePathname();
  const { user, openAuthModal, logout } = useAuth();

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
            <span className="flex size-8 items-center justify-center rounded-lg border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] text-[var(--eh-accent)]">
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

        <div className="flex items-center gap-3">
          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 py-1.5 text-xs font-medium text-[var(--eh-text-secondary)] sm:inline-flex">
                {user.username}
                <span className="ml-2 text-[var(--eh-accent)]">{user.role}</span>
              </span>
              <button
                type="button"
                onClick={() => void logout()}
                aria-label="Sign out"
                className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-1)] px-3 text-xs font-medium text-[var(--eh-text-secondary)] hover:border-[var(--eh-border-strong)] hover:text-[var(--eh-text-primary)]"
              >
                <LogOut className="size-3.5" />
                <span>Sign out</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={openAuthModal}
              className="min-h-10 rounded-lg bg-[var(--eh-accent)] px-4 text-sm font-semibold text-slate-950 transition-colors hover:bg-[var(--eh-accent-hover)] active:scale-[0.98]"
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
