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
    case "insane":
      return "eh-badge eh-badge-fuchsia";
    case "hard":
      return "eh-badge eh-badge-danger";
    case "medium":
      return "eh-badge eh-badge-warn";
    default:
      return "eh-badge eh-badge-success";
  }
}

export function driverBadgeClass(driver: string): string {
  if (driver.toLowerCase() === "k3s") {
    return "eh-badge eh-badge-indigo";
  }
  return "eh-badge eh-badge-info";
}

export function pillarTextClass(pillar: string): string {
  switch (pillar.toLowerCase()) {
    case "cloud":
      return "eh-text-cloud";
    case "net":
      return "eh-text-net";
    default:
      return "eh-text-web";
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
      badgeClass: "eh-badge eh-badge-success",
      cardAccentClass: "eh-edge-left-success",
      state: "independent" as const,
    };
  }
  if (c.isSolved && c.isGuidedSolve) {
    return {
      label: "SOLVED · GUIDED",
      shortLabel: "Guided",
      badgeClass: "eh-badge eh-badge-warn",
      cardAccentClass: "eh-edge-left-warn",
      state: "guided" as const,
    };
  }
  return {
    label: "UNSOLVED",
    shortLabel: "Todo",
    badgeClass: "eh-badge eh-badge-neutral",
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
      badgeClass: "eh-badge eh-badge-dashed",
      buttonClass: "eh-btn eh-btn-sm eh-btn-ghost",
    };
  }
  if (c.writeupRevealed && !c.isSolved) {
    return {
      available: true,
      label: "Writeup Revealed",
      badgeClass: "eh-badge eh-badge-warn",
      buttonClass: "eh-btn eh-btn-sm eh-btn-warn",
    };
  }
  if (c.isSolved) {
    return {
      available: true,
      label: "Walkthrough Unlocked",
      badgeClass: "eh-badge eh-badge-violet",
      buttonClass: "eh-btn eh-btn-sm eh-btn-violet",
    };
  }
  return {
    available: true,
    label: "Writeup Available",
    badgeClass: "eh-badge eh-badge-violet",
    buttonClass: "eh-btn eh-btn-sm eh-btn-violet",
  };
}
