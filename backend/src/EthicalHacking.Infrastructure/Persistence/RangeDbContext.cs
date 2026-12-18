using EthicalHacking.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Infrastructure.Persistence;

public sealed class RangeDbContext(DbContextOptions<RangeDbContext> options) : DbContext(options)
{
    public DbSet<User> Users => Set<User>();
    public DbSet<Topic> Topics => Set<Topic>();
    public DbSet<DocModule> DocModules => Set<DocModule>();
    public DbSet<Challenge> Challenges => Set<Challenge>();
    public DbSet<LabInstance> LabInstances => Set<LabInstance>();
    public DbSet<PortLease> PortLeases => Set<PortLease>();
    public DbSet<RouteRecord> RouteRecords => Set<RouteRecord>();
    public DbSet<Submission> Submissions => Set<Submission>();
    public DbSet<WriteupReveal> WriteupReveals => Set<WriteupReveal>();
    public DbSet<DocProgress> DocProgress => Set<DocProgress>();
    public DbSet<HintUnlock> HintUnlocks => Set<HintUnlock>();
    public DbSet<ChallengeGuideActivation> ChallengeGuideActivations => Set<ChallengeGuideActivation>();
    public DbSet<StudyNote> StudyNotes => Set<StudyNote>();
    public DbSet<AuditEvent> AuditEvents => Set<AuditEvent>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<User>(e =>
        {
            e.HasKey(u => u.Id);
            e.HasIndex(u => u.Username).IsUnique();
            e.HasIndex(u => u.Email).IsUnique();
        });

        modelBuilder.Entity<Topic>(e =>
        {
            e.HasKey(t => t.Id);
            e.HasMany(t => t.Docs).WithOne().HasForeignKey(d => d.TopicId).OnDelete(DeleteBehavior.Cascade);
            e.HasMany(t => t.Challenges).WithOne().HasForeignKey(c => c.TopicId).OnDelete(DeleteBehavior.Cascade);
        });

        modelBuilder.Entity<DocModule>(e =>
        {
            e.HasKey(d => d.Id);
            e.HasIndex(d => new { d.TopicId, d.Slug }).IsUnique();
        });

        modelBuilder.Entity<Challenge>(e =>
        {
            e.HasKey(c => c.Id);
            e.HasIndex(c => c.TopicId);
        });

        modelBuilder.Entity<LabInstance>(e =>
        {
            e.HasKey(i => i.Id);
            e.HasIndex(i => i.ShortId).IsUnique();
            e.HasIndex(i => new { i.UserId, i.Status });
        });

        modelBuilder.Entity<PortLease>(e =>
        {
            e.HasKey(p => p.Id);
            e.HasIndex(p => p.SubnetSlot).IsUnique();
            e.HasIndex(p => p.HostPort).IsUnique();
            e.HasIndex(p => p.InstanceId).IsUnique();
        });

        modelBuilder.Entity<RouteRecord>(e =>
        {
            e.HasKey(r => r.Id);
            e.HasIndex(r => r.RouteId).IsUnique();
            e.HasIndex(r => r.InstanceId);
        });

        modelBuilder.Entity<Submission>(e =>
        {
            e.HasKey(s => s.Id);
            e.HasIndex(s => new { s.UserId, s.ChallengeId, s.IsCorrect });
        });

        modelBuilder.Entity<WriteupReveal>(e =>
        {
            e.HasKey(w => w.Id);
            e.HasIndex(w => new { w.UserId, w.ChallengeId }).IsUnique();
        });

        modelBuilder.Entity<DocProgress>(e =>
        {
            e.HasKey(d => d.Id);
            e.HasIndex(d => new { d.UserId, d.DocModuleId }).IsUnique();
        });

        modelBuilder.Entity<HintUnlock>(e =>
        {
            e.HasKey(h => h.Id);
            e.HasIndex(h => new { h.UserId, h.ChallengeId, h.HintId }).IsUnique();
        });

        modelBuilder.Entity<ChallengeGuideActivation>(e =>
        {
            e.HasKey(g => g.Id);
            e.HasIndex(g => new { g.UserId, g.ChallengeId }).IsUnique();
        });

        modelBuilder.Entity<StudyNote>(e =>
        {
            e.HasKey(n => n.Id);
            e.HasIndex(n => new { n.ChallengeId, n.CreatedAtUtc });
        });

        modelBuilder.Entity<AuditEvent>(e =>
        {
            e.HasKey(a => a.Id);
            e.HasIndex(a => a.TimestampUtc);
        });
    }
}
