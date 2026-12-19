export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:5000";

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  gitHubHandle?: string | null;
  role: string;
  createdAtUtc: string;
}

export interface TopicSummary {
  id: string;
  title: string;
  order: number;
  pillar: "web" | "cloud" | "net";
  summary: string;
  prerequisites: string[];
  skillTags: string[];
  docsCount: number;
  docsCompleted: number;
  challengesCount: number;
  challengesSolved: number;
  independentChallengesSolved?: number;
  guidedChallengesSolved?: number;
  challengesWithWriteupCount?: number;
  activeInstancesCount?: number;
}

export interface DocModule {
  id: string;
  slug: string;
  title: string;
  order: number;
  readTimeMinutes: number;
  difficulty: string;
  authors: string[];
  markdownBody: string;
  completed: boolean;
}

export interface AuthorInfo {
  name: string;
  github?: string | null;
}

export interface HintItem {
  id: string;
  costPoints: number;
  unlocked: boolean;
  text?: string | null;
}

export interface GuidedStep {
  id: string;
  phase: string;
  title: string;
  unlocked: boolean;
  prompt?: string | null;
  searchKeywords: string[];
  checkpointQuestion?: string | null;
}

export interface ChallengeGuideState {
  mindsetModeActive: boolean;
  unlockedCount: number;
  totalCount: number;
  steps: GuidedStep[];
}

export interface LabInstance {
  id: string;
  shortId: string;
  challengeId: string;
  driver: "docker" | "k3s";
  protocol: string;
  accessUrl: string;
  hostHeader: string;
  status: string;
  errorDetail?: string | null;
  createdAtUtc: string;
  expiresAtUtc: string;
}

export interface ChallengeSummary {
  id: string;
  topicId: string;
  title: string;
  pillar: "web" | "cloud" | "net";
  difficulty: string;
  points: number;
  tags: string[];
  authors: AuthorInfo[];
  summary: string;
  driver: "docker" | "k3s";
  protocol: string;
  ttlMinutes: number;
  isSolved: boolean;
  isGuidedSolve: boolean;
  writeupRevealed: boolean;
  hasWriteup?: boolean;
  studyNotesCount?: number;
  topicTitle?: string;
  activeInstance?: LabInstance | null;
}

export interface ChallengeDetail extends ChallengeSummary {
  learningOutcomes: string[];
  hints: HintItem[];
  flagMode: string;
  activeInstance?: LabInstance | null;
  mindsetGuide?: ChallengeGuideState | null;
}

export interface UserLabInstance {
  id: string;
  shortId: string;
  challengeId: string;
  challengeTitle: string;
  topicId: string;
  pillar: "web" | "cloud" | "net" | string;
  driver: "docker" | "k3s" | string;
  protocol: string;
  accessUrl: string;
  hostHeader: string;
  status: string;
  errorDetail?: string | null;
  createdAtUtc: string;
  expiresAtUtc: string;
}

export interface UserInstancesResponse {
  activeCount: number;
  maxActiveInstancesPerUser: number;
  instances: UserLabInstance[];
}

export interface TagFacet {
  tag: string;
  topicCount: number;
  challengeCount: number;
  solvedCount: number;
}

export interface DocSearchResult {
  id: string;
  topicId: string;
  topicTitle: string;
  slug: string;
  title: string;
  pillar: "web" | "cloud" | "net" | string;
  readTimeMinutes: number;
  difficulty: string;
  completed: boolean;
}

export interface CatalogSearchResponse {
  query: string;
  topics: TopicSummary[];
  docs: DocSearchResult[];
  challenges: ChallengeSummary[];
  availableTags: TagFacet[];
}

export interface TopicDetail {
  id: string;
  title: string;
  order: number;
  pillar: "web" | "cloud" | "net";
  summary: string;
  prerequisites: string[];
  skillTags: string[];
  learningObjectives: string[];
  maintainers: string[];
  docs: DocModule[];
  challenges: ChallengeSummary[];
}

export interface WriteupData {
  challengeId: string;
  title: string;
  markdownBody: string;
  revealedBeforeSolve: boolean;
  revealedAtUtc?: string | null;
}

export interface StudyNote {
  id: string;
  authorUsername: string;
  title: string;
  markdownBody: string;
  createdAtUtc: string;
}

export interface UserProgress {
  totalPoints: number;
  independentSolves: number;
  guidedSolves: number;
  docsCompleted: number;
  totalDocs: number;
  contributedChallenges: number;
  pillars: {
    pillar: string;
    earnedPoints: number;
    totalPoints: number;
    solvedCount: number;
    totalCount: number;
  }[];
  tagMastery: { tag: string; solved: number; total: number; percent: number }[];
  recentSolves: {
    challengeId: string;
    title: string;
    pillar: string;
    pointsAwarded: number;
    isGuided: boolean;
    solvedAtUtc: string;
  }[];
}

export interface AdminHealth {
  databaseOk: boolean;
  caddyOk: boolean;
  k3sEnabled: boolean;
  exposureMode: string;
  activeInstances: number;
  maxTotalActiveLabs: number;
  tunnel: {
    key: string;
    mode: string;
    isRunning: boolean;
    publicUrl?: string | null;
    targetUrl: string;
    processId?: number | null;
  };
}

export interface AdminInstance {
  id: string;
  shortId: string;
  username: string;
  challengeId: string;
  driver: string;
  accessUrl: string;
  hostHeader: string;
  status: string;
  expiresAtUtc: string;
}

export class ApiProblemError extends Error {
  status: number;
  title: string;
  detail: string;
  constructor(status: number, title: string, detail: string) {
    super(detail || title);
    this.status = status;
    this.title = title;
    this.detail = detail;
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...(init.headers || {}),
    },
  });

  if (!res.ok) {
    let title = res.statusText;
    let detail = "";
    try {
      const err = await res.json();
      title = err.title || title;
      detail = err.detail || "";
    } catch {
      detail = await res.text();
    }
    throw new ApiProblemError(res.status, title, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}
