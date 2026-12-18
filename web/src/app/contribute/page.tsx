"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

export default function ContributePage() {
  const [topicSlug, setTopicSlug] = useState("04-cloud-web-iam-imds-storage");
  const [chalSlug, setChalSlug] = useState("presigned-url-abuse");
  const [driver, setDriver] = useState<"docker" | "k3s">("docker");
  const [pillar, setPillar] = useState<"web" | "cloud" | "net">("cloud");
  const [copied, setCopied] = useState(false);

  const scaffoldCmd = `ehctl new challenge ${topicSlug} ${chalSlug} --driver ${driver} --pillar ${pillar}`;

  const copy = () => {
    void navigator.clipboard.writeText(scaffoldCmd);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-balance">Contribute Topics &amp; Challenges</h1>
        <p className="mt-1 text-sm text-[var(--eh-text-tertiary)] text-pretty">
          Club members collaborate via Git PRs under <code className="font-mono-data">content/topics/</code>. Every PR
          is validated automatically for allowlist container/K3s security and working verification tests.
        </p>
      </div>

      <section className="space-y-4 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-6">
        <h2 className="text-base font-semibold">Challenge Scaffold Generator</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs text-[var(--eh-text-secondary)]">Topic Folder Slug</label>
            <input
              type="text"
              value={topicSlug}
              onChange={(e) => setTopicSlug(e.target.value)}
              className="h-10 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 font-mono-data text-xs text-[var(--eh-text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-[var(--eh-text-secondary)]">Challenge Slug</label>
            <input
              type="text"
              value={chalSlug}
              onChange={(e) => setChalSlug(e.target.value)}
              className="h-10 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 font-mono-data text-xs text-[var(--eh-text-primary)]"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-[var(--eh-text-secondary)]">Runtime Driver</label>
            <select
              value={driver}
              onChange={(e) => setDriver(e.target.value as "docker" | "k3s")}
              className="h-10 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-xs text-[var(--eh-text-primary)]"
            >
              <option value="docker">Docker (Isolated edge + internal nets)</option>
              <option value="k3s">K3s (Ephemeral Namespace + NetworkPolicy)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-[var(--eh-text-secondary)]">Pillar</label>
            <select
              value={pillar}
              onChange={(e) => setPillar(e.target.value as "web" | "cloud" | "net")}
              className="h-10 w-full rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 text-xs text-[var(--eh-text-primary)]"
            >
              <option value="web">Web</option>
              <option value="cloud">Cloud</option>
              <option value="net">Network</option>
            </select>
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] px-3 py-2.5">
          <code className="overflow-x-auto font-mono-data text-xs text-emerald-300">{scaffoldCmd}</code>
          <button
            type="button"
            onClick={copy}
            aria-label="Copy scaffold command"
            className="inline-flex min-h-9 shrink-0 items-center gap-1 rounded px-2.5 text-xs text-[var(--eh-text-secondary)] hover:bg-[var(--eh-surface-2)]"
          >
            {copied ? <Check className="size-3.5 text-[var(--eh-accent)]" /> : <Copy className="size-3.5" />}
            <span>{copied ? "Copied" : "Copy"}</span>
          </button>
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-[var(--eh-border)] bg-[var(--eh-surface-1)] p-6 text-xs leading-relaxed text-[var(--eh-text-secondary)]">
        <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">PR Security &amp; Quality Checklist</h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            Use non-root <code className="font-mono-data">user: &quot;1000:1000&quot;</code> and{" "}
            <code className="font-mono-data">read_only_rootfs: true</code> (put writable paths in{" "}
            <code className="font-mono-data">writable_tmpfs</code>).
          </li>
          <li>
            Deliver dynamic flags via <code className="font-mono-data">dynamic_file</code> (
            <code className="font-mono-data">/run/secrets/eh_flag</code>) or{" "}
            <code className="font-mono-data">datastore_init</code> — never put{" "}
            <code className="font-mono-data">EH_FLAG</code> in container environment variables.
          </li>
          <li>
            Target <code className="font-mono-data">http://imds.internal</code> for mock cloud metadata labs.
          </li>
          <li>
            Include <code className="font-mono-data">solution/WRITEUP.md</code> and{" "}
            <code className="font-mono-data">solution/verify.py</code> (using{" "}
            <code className="font-mono-data">http://127.0.0.1:8080</code> +{" "}
            <code className="font-mono-data">Host</code> header), then run{" "}
            <code className="font-mono-data">python scripts/validate_repo.py --strict</code>.
          </li>
        </ul>
      </section>
    </div>
  );
}
