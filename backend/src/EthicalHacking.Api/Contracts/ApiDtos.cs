using EthicalHacking.Core.Entities;

namespace EthicalHacking.Api.Contracts;

public sealed record RegisterRequest(string Username, string Email, string Password, string? GitHubHandle);
public sealed record LoginRequest(string UsernameOrEmail, string Password);

public sealed record UserResponse(
    Guid Id,
    string Username,
    string Email,
    string? GitHubHandle,
    string Role,
    DateTimeOffset CreatedAtUtc);

public sealed record AuthResponse(UserResponse User, string Token);

public sealed record TopicSummaryDto(
    string Id,
    string Title,
    int Order,
    string Pillar,
    string Summary,
    IReadOnlyList<string> Prerequisites,
    IReadOnlyList<string> SkillTags,
    int DocsCount,
    int DocsCompleted,
    int ChallengesCount,
    int ChallengesSolved,
    int IndependentChallengesSolved = 0,
    int GuidedChallengesSolved = 0,
    int ChallengesWithWriteupCount = 0,
    int ActiveInstancesCount = 0);

public sealed record DocModuleDto(
    string Id,
    string Slug,
    string Title,
    int Order,
    int ReadTimeMinutes,
    string Difficulty,
    IReadOnlyList<string> Authors,
    string MarkdownBody,
    bool Completed);

public sealed record TopicDetailDto(
    string Id,
    string Title,
    int Order,
    string Pillar,
    string Summary,
    IReadOnlyList<string> Prerequisites,
    IReadOnlyList<string> SkillTags,
    IReadOnlyList<string> LearningObjectives,
    IReadOnlyList<string> Maintainers,
    IReadOnlyList<DocModuleDto> Docs,
    IReadOnlyList<ChallengeSummaryDto> Challenges);

public sealed record AuthorDto(string Name, string? Github);
public sealed record HintDto(string Id, int CostPoints, bool Unlocked, string? Text);
public sealed record GuidedStepDto(
    string Id,
    string Phase,
    string Title,
    bool Unlocked,
    string? Prompt,
    IReadOnlyList<string> SearchKeywords,
    string? CheckpointQuestion);
public sealed record ChallengeGuideStateDto(
    bool MindsetModeActive,
    int UnlockedCount,
    int TotalCount,
    IReadOnlyList<GuidedStepDto> Steps);

public sealed record ChallengeSummaryDto(
    string Id,
    string TopicId,
    string Title,
    string Pillar,
    string Difficulty,
    int Points,
    IReadOnlyList<string> Tags,
    IReadOnlyList<AuthorDto> Authors,
    string Summary,
    string Driver,
    string Protocol,
    int TtlMinutes,
    bool IsSolved,
    bool IsGuidedSolve,
    bool WriteupRevealed,
    bool HasWriteup = true,
    int StudyNotesCount = 0,
    string TopicTitle = "",
    LabInstanceDto? ActiveInstance = null);

public sealed record ChallengeDetailDto(
    string Id,
    string TopicId,
    string Title,
    string Pillar,
    string Difficulty,
    int Points,
    IReadOnlyList<string> Tags,
    IReadOnlyList<AuthorDto> Authors,
    string Summary,
    IReadOnlyList<string> LearningOutcomes,
    IReadOnlyList<HintDto> Hints,
    string Driver,
    string Protocol,
    int TtlMinutes,
    string FlagMode,
    bool IsSolved,
    bool IsGuidedSolve,
    bool WriteupRevealed,
    LabInstanceDto? ActiveInstance,
    bool HasWriteup = true,
    int StudyNotesCount = 0,
    ChallengeGuideStateDto? MindsetGuide = null);

public sealed record LabInstanceDto(
    Guid Id,
    string ShortId,
    string ChallengeId,
    string Driver,
    string Protocol,
    string AccessUrl,
    string HostHeader,
    string Status,
    string? ErrorDetail,
    DateTimeOffset CreatedAtUtc,
    DateTimeOffset ExpiresAtUtc);

public sealed record SubmitFlagRequest(string Flag);
public sealed record SubmitFlagResponse(bool Correct, bool AlreadySolved, bool IsGuided, int PointsAwarded, string Message, string SolveMode = "independent");

public sealed record WriteupResponse(
    string ChallengeId,
    string Title,
    string MarkdownBody,
    bool RevealedBeforeSolve,
    DateTimeOffset? RevealedAtUtc);

public sealed record CreateStudyNoteRequest(string Title, string MarkdownBody);
public sealed record StudyNoteDto(Guid Id, string AuthorUsername, string Title, string MarkdownBody, DateTimeOffset CreatedAtUtc);

public sealed record PillarScoreDto(string Pillar, int EarnedPoints, int TotalPoints, int SolvedCount, int TotalCount);
public sealed record TagMasteryDto(string Tag, int Solved, int Total, int Percent);
public sealed record RecentSolveDto(string ChallengeId, string Title, string Pillar, int PointsAwarded, bool IsGuided, DateTimeOffset SolvedAtUtc);

public sealed record UserProgressDto(
    int TotalPoints,
    int IndependentSolves,
    int GuidedSolves,
    int DocsCompleted,
    int TotalDocs,
    int ContributedChallenges,
    IReadOnlyList<PillarScoreDto> Pillars,
    IReadOnlyList<TagMasteryDto> TagMastery,
    IReadOnlyList<RecentSolveDto> RecentSolves);

public sealed record LeaderboardEntryDto(int Rank, string Username, int TotalPoints, int IndependentSolves, int GuidedSolves);

public sealed record AdminHealthDto(
    bool DatabaseOk,
    bool CaddyOk,
    bool K3sEnabled,
    string ExposureMode,
    int ActiveInstances,
    int MaxTotalActiveLabs,
    TunnelDto Tunnel);

public sealed record TunnelDto(string Key, string Mode, bool IsRunning, string? PublicUrl, string TargetUrl, int? ProcessId);
public sealed record StartQuickTunnelRequest(string? TargetUrl);
public sealed record AdminInstanceDto(
    Guid Id,
    string ShortId,
    string Username,
    string ChallengeId,
    string Driver,
    string AccessUrl,
    string HostHeader,
    string Status,
    DateTimeOffset ExpiresAtUtc);

public sealed record UserLabInstanceDto(
    Guid Id,
    string ShortId,
    string ChallengeId,
    string ChallengeTitle,
    string TopicId,
    string Pillar,
    string Driver,
    string Protocol,
    string AccessUrl,
    string HostHeader,
    string Status,
    string? ErrorDetail,
    DateTimeOffset CreatedAtUtc,
    DateTimeOffset ExpiresAtUtc);

public sealed record UserInstancesResponse(
    int ActiveCount,
    int MaxActiveInstancesPerUser,
    IReadOnlyList<UserLabInstanceDto> Instances);

public sealed record TagFacetDto(
    string Tag,
    int TopicCount,
    int ChallengeCount,
    int SolvedCount);

public sealed record DocSearchResultDto(
    string Id,
    string TopicId,
    string TopicTitle,
    string Slug,
    string Title,
    string Pillar,
    int ReadTimeMinutes,
    string Difficulty,
    bool Completed);

public sealed record CatalogSearchResponse(
    string Query,
    IReadOnlyList<TopicSummaryDto> Topics,
    IReadOnlyList<DocSearchResultDto> Docs,
    IReadOnlyList<ChallengeSummaryDto> Challenges,
    IReadOnlyList<TagFacetDto> AvailableTags);
