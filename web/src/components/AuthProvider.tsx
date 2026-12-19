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
          <Dialog.Overlay className="eh-overlay" />
          <Dialog.Content className="eh-dialog w-[94vw] max-w-md p-6 focus:outline-none">
            <div className="flex items-start justify-between gap-4">
              <Dialog.Title className="text-lg font-bold tracking-tight text-balance text-[var(--eh-text-primary)]">
                {mode === "login" ? "Sign in to Ethical Hacking" : "Create member account"}
              </Dialog.Title>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Close authentication dialog"
                  className="inline-flex size-10 shrink-0 items-center justify-center text-[var(--eh-text-tertiary)] transition-colors hover:bg-[var(--eh-surface-2)] hover:text-[var(--eh-text-primary)]"
                >
                  <X className="size-4" aria-hidden="true" />
                </button>
              </Dialog.Close>
            </div>

            <Dialog.Description className="mt-1.5 text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
              {mode === "login"
                ? "Sign in to launch isolated labs, submit EH{...} flags, and track your skill matrix."
                : "First registered account on a fresh node becomes Admin for range operations."}
            </Dialog.Description>

            <div className="mt-4 grid grid-cols-2 border border-[var(--eh-border)] bg-[var(--eh-inset)] p-0.5">
              <button
                type="button"
                aria-pressed={mode === "login"}
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`min-h-10 border-b-2 text-sm font-medium transition-colors ${
                  mode === "login"
                    ? "border-[var(--eh-accent)] bg-[var(--eh-surface-1)] text-[var(--eh-text-primary)]"
                    : "border-transparent text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                aria-pressed={mode === "register"}
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={`min-h-10 border-b-2 text-sm font-medium transition-colors ${
                  mode === "register"
                    ? "border-[var(--eh-accent)] bg-[var(--eh-surface-1)] text-[var(--eh-text-primary)]"
                    : "border-transparent text-[var(--eh-text-tertiary)] hover:text-[var(--eh-text-primary)]"
                }`}
              >
                Register
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-4 space-y-3">
              <div>
                <label
                  htmlFor="auth-username"
                  className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]"
                >
                  {mode === "login" ? "Username or email" : "Username"}
                </label>
                <input
                  id="auth-username"
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="handle"
                  className="eh-input"
                />
              </div>

              {mode === "register" && (
                <>
                  <div>
                    <label
                      htmlFor="auth-email"
                      className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]"
                    >
                      Email
                    </label>
                    <input
                      id="auth-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="member@club.org"
                      className="eh-input"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="auth-github"
                      className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]"
                    >
                      GitHub handle (optional, links PR contributions)
                    </label>
                    <input
                      id="auth-github"
                      type="text"
                      value={github}
                      onChange={(e) => setGithub(e.target.value)}
                      placeholder="@octocat"
                      className="eh-input"
                    />
                  </div>
                </>
              )}

              <div>
                <label
                  htmlFor="auth-password"
                  className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]"
                >
                  Password (min 8 chars)
                </label>
                <input
                  id="auth-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="eh-input"
                />
              </div>

              {error && (
                <p role="alert" className="eh-alert eh-alert-danger">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="eh-btn eh-btn-primary mt-2 h-11 w-full"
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
