export function formatCountdown(expiresAtUtc: string, nowMs: number): string {
  const diffSec = Math.max(0, Math.floor((new Date(expiresAtUtc).getTime() - nowMs) / 1000));
  const h = Math.floor(diffSec / 3600);
  const m = Math.floor((diffSec % 3600) / 60);
  const s = diffSec % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function difficultyBadgeClass(difficulty: string): string {
  switch (difficulty.toLowerCase()) {
    case "hard":
      return "border-rose-500/35 bg-rose-950/45 text-rose-300";
    case "medium":
      return "border-amber-500/35 bg-amber-950/40 text-amber-300";
    default:
      return "border-teal-500/30 bg-teal-950/35 text-teal-300";
  }
}

export function driverBadgeClass(driver: string): string {
  if (driver.toLowerCase() === "k3s") {
    return "border-indigo-500/35 bg-indigo-950/45 text-indigo-300";
  }
  return "border-sky-500/30 bg-sky-950/35 text-sky-300";
}

export function pillarTextClass(pillar: string): string {
  switch (pillar.toLowerCase()) {
    case "cloud":
      return "text-sky-300";
    case "net":
      return "text-amber-300";
    default:
      return "text-emerald-300";
  }
}

export function challengeSolveMeta(c: {
  isSolved: boolean;
  isGuidedSolve: boolean;
  hasWriteup?: boolean;
  writeupRevealed: boolean;
}) {
  if (c.isSolved && !c.isGuidedSolve) {
    return {
      label: "SOLVED · INDEPENDENT",
      shortLabel: "Solved",
      badgeClass: "border-emerald-500/40 bg-emerald-950/55 text-emerald-300",
      cardAccentClass: "border-l-2 border-l-emerald-500/80",
      state: "independent" as const,
    };
  }
  if (c.isSolved && c.isGuidedSolve) {
    return {
      label: "SOLVED · GUIDED",
      shortLabel: "Guided",
      badgeClass: "border-amber-500/40 bg-amber-950/50 text-amber-300",
      cardAccentClass: "border-l-2 border-l-amber-400/80",
      state: "guided" as const,
    };
  }
  return {
    label: "UNSOLVED",
    shortLabel: "Todo",
    badgeClass: "border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)]",
    cardAccentClass: "",
    state: "unsolved" as const,
  };
}

export function writeupMeta(c: {
  hasWriteup?: boolean;
  isSolved: boolean;
  writeupRevealed: boolean;
}) {
  const hasWu = c.hasWriteup ?? true;
  if (!hasWu) {
    return {
      available: false,
      label: "No Official Writeup",
      badgeClass: "border-dashed border-[var(--eh-border)] bg-[var(--eh-inset)] text-[var(--eh-text-muted)]",
      buttonClass: "border-[var(--eh-border)] bg-[var(--eh-surface-2)] text-[var(--eh-text-muted)]",
    };
  }
  if (c.writeupRevealed && !c.isSolved) {
    return {
      available: true,
      label: "Writeup Revealed",
      badgeClass: "border-amber-500/35 bg-amber-950/45 text-amber-300",
      buttonClass: "border-amber-500/40 bg-amber-950/35 text-amber-200 hover:bg-amber-950/55",
    };
  }
  if (c.isSolved) {
    return {
      available: true,
      label: "Walkthrough Unlocked",
      badgeClass: "border-violet-500/35 bg-violet-950/45 text-violet-300",
      buttonClass: "border-violet-500/40 bg-violet-950/40 text-violet-200 hover:bg-violet-950/60",
    };
  }
  return {
    available: true,
    label: "Writeup Available",
    badgeClass: "border-violet-500/35 bg-violet-950/45 text-violet-300",
    buttonClass: "border-violet-500/35 bg-violet-950/35 text-violet-200 hover:bg-violet-950/55",
  };
}
