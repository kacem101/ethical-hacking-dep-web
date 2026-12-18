"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { apiFetch, ApiProblemError, UserProfile } from "@/lib/api";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  refreshUser: () => Promise<void>;
  openAuthModal: () => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [mode, setMode] = useState<"login" | "register">("login");

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [github, setGithub] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const refreshUser = useCallback(async () => {
    try {
      const profile = await apiFetch<UserProfile>("/api/v1/auth/me");
      setUser(profile);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const logout = useCallback(async () => {
    try {
      await apiFetch<void>("/api/v1/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        const res = await apiFetch<{ user: UserProfile }>("/api/v1/auth/login", {
          method: "POST",
          body: JSON.stringify({ usernameOrEmail: username, password }),
        });
        setUser(res.user);
      } else {
        const res = await apiFetch<{ user: UserProfile }>("/api/v1/auth/register", {
          method: "POST",
          body: JSON.stringify({
            username,
            email,
            password,
            gitHubHandle: github || null,
          }),
        });
        setUser(res.user);
      }
      setModalOpen(false);
      setPassword("");
    } catch (err) {
      setError(err instanceof ApiProblemError ? err.detail || err.title : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        refreshUser,
        openAuthModal: () => {
          setError(null);
          setModalOpen(true);
        },
        logout,
      }}
    >
      {children}

      <Dialog.Root open={modalOpen} onOpenChange={setModalOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-black/75" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[94vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-xl border border-[var(--eh-border-strong)] bg-[var(--eh-surface-1)] p-6 shadow-xl focus:outline-none">
            <div className="flex items-center justify-between gap-4">
              <Dialog.Title className="text-lg font-semibold text-balance">
                {mode === "login" ? "Sign in to Ethical Hacking" : "Create member account"}
              </Dialog.Title>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Close authentication dialog"
                  className="inline-flex size-10 items-center justify-center rounded-lg text-[var(--eh-text-tertiary)] hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
                >
                  <X className="size-4" />
                </button>
              </Dialog.Close>
            </div>

            <Dialog.Description className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">
              {mode === "login"
                ? "Sign in to launch isolated labs, submit EH{...} flags, and track your skill matrix."
                : "First registered account on a fresh node becomes Admin for range operations."}
            </Dialog.Description>

            <div className="mt-4 grid grid-cols-2 gap-2 rounded-lg bg-[var(--eh-inset)] p-1 border border-[var(--eh-border)]">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`min-h-10 rounded-md text-sm font-medium transition-colors ${
                  mode === "login"
                    ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                    : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={`min-h-10 rounded-md text-sm font-medium transition-colors ${
                  mode === "register"
                    ? "bg-[var(--eh-surface-2)] text-[var(--eh-text-primary)]"
                    : "text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-secondary)]"
                }`}
              >
                Register
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-4 space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--eh-text-secondary)]">
                  {mode === "login" ? "Username or email" : "Username"}
                </label>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="handle"
                  className="h-11 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-sm text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                />
              </div>

              {mode === "register" && (
                <>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--eh-text-secondary)]">
                      Email
                    </label>
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="member@club.org"
                      className="h-11 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-sm text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[var(--eh-text-secondary)]">
                      GitHub handle (optional, links PR contributions)
                    </label>
                    <input
                      type="text"
                      value={github}
                      onChange={(e) => setGithub(e.target.value)}
                      placeholder="@octocat"
                      className="h-11 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-sm text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--eh-text-secondary)]">
                  Password (min 8 chars)
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-11 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-sm text-[var(--eh-text-primary)] focus:border-[var(--eh-accent)] focus:outline-none"
                />
              </div>

              {error && (
                <p role="alert" className="rounded-lg border border-red-500/30 bg-red-950/40 px-3 py-2 text-xs text-red-300">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="mt-2 h-11 w-full rounded-lg bg-[var(--eh-accent)] text-sm font-semibold text-slate-950 transition-colors hover:bg-[var(--eh-accent-hover)] disabled:opacity-50 active:scale-[0.98]"
              >
                {submitting ? "Working..." : mode === "login" ? "Sign in" : "Create account"}
              </button>
            </form>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </AuthContext.Provider>
  );
}
