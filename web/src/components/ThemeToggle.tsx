"use client";

import { Moon, Sun } from "lucide-react";

const STORAGE_KEY = "eh-theme";

export function ThemeToggle() {
  const toggle = () => {
    const root = document.documentElement;
    const current = root.dataset.theme === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode or blocked storage: theme still applies for this page view.
    }
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label="Toggle light and dark theme"
      title="Toggle light and dark theme"
      className="eh-btn eh-btn-ghost eh-btn-sm"
    >
      <Moon className="theme-icon-moon size-4" aria-hidden="true" />
      <Sun className="theme-icon-sun size-4" aria-hidden="true" />
      <span className="hidden sm:inline">Theme</span>
    </button>
  );
}
