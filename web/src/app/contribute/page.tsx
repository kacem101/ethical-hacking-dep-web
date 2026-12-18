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
        <h1 className="text-2xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)] sm:text-3xl">
          Contribute Topics &amp; Challenges
        </h1>
        <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-[var(--eh-text-tertiary)] text-pretty">
          Club members collaborate via Git PRs under <code className="eh-code-inline">content/topics/</code>. Every PR
          is validated automatically for allowlist container/K3s security and working verification tests.
        </p>
      </div>

      <section className="eh-panel space-y-4 p-6">
        <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">Challenge Scaffold Generator</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="scaffold-topic" className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]">
              Topic Folder Slug
            </label>
            <input
              id="scaffold-topic"
              type="text"
              value={topicSlug}
              onChange={(e) => setTopicSlug(e.target.value)}
              className="eh-input font-mono-data text-xs"
            />
          </div>
          <div>
            <label htmlFor="scaffold-challenge" className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]">
              Challenge Slug
            </label>
            <input
              id="scaffold-challenge"
              type="text"
              value={chalSlug}
              onChange={(e) => setChalSlug(e.target.value)}
              className="eh-input font-mono-data text-xs"
            />
          </div>
          <div>
            <label htmlFor="scaffold-driver" className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]">
              Runtime Driver
            </label>
            <select
              id="scaffold-driver"
              value={driver}
              onChange={(e) => setDriver(e.target.value as "docker" | "k3s")}
              className="eh-select text-xs"
            >
              <option value="docker">Docker (Isolated edge + internal nets)</option>
              <option value="k3s">K3s (Ephemeral Namespace + NetworkPolicy)</option>
            </select>
          </div>
          <div>
            <label htmlFor="scaffold-pillar" className="mb-1.5 block text-xs font-medium text-[var(--eh-text-secondary)]">
              Pillar
            </label>
            <select
              id="scaffold-pillar"
              value={pillar}
              onChange={(e) => setPillar(e.target.value as "web" | "cloud" | "net")}
              className="eh-select text-xs"
            >
              <option value="web">Web</option>
              <option value="cloud">Cloud</option>
              <option value="net">Network</option>
            </select>
          </div>
        </div>

        <div className="eh-panel-inset flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 sm:flex-nowrap">
          <code className="min-w-0 overflow-x-auto whitespace-nowrap font-mono-data text-xs eh-text-accent">
            {scaffoldCmd}
          </code>
          <button
            type="button"
            onClick={copy}
            aria-label="Copy scaffold command"
            className="eh-btn eh-btn-ghost eh-btn-sm shrink-0"
          >
            {copied ? (
              <Check className="size-3.5 text-[var(--eh-accent)]" aria-hidden="true" />
            ) : (
              <Copy className="size-3.5" aria-hidden="true" />
            )}
            <span>{copied ? "Copied" : "Copy"}</span>
          </button>
        </div>
      </section>

      <section className="eh-panel space-y-3 p-6 text-xs leading-relaxed text-[var(--eh-text-secondary)]">
        <h2 className="text-base font-semibold text-[var(--eh-text-primary)]">PR Security &amp; Quality Checklist</h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            Use non-root <code className="eh-code-inline">user: &quot;1000:1000&quot;</code> and{" "}
            <code className="eh-code-inline">read_only_rootfs: true</code> (put writable paths in{" "}
            <code className="eh-code-inline">writable_tmpfs</code>).
          </li>
          <li>
            Deliver dynamic flags via <code className="eh-code-inline">dynamic_file</code> (
            <code className="eh-code-inline">/run/secrets/eh_flag</code>) or{" "}
            <code className="eh-code-inline">datastore_init</code> — never put{" "}
            <code className="eh-code-inline">EH_FLAG</code> in container environment variables.
          </li>
          <li>
            Target <code className="eh-code-inline">http://imds.internal</code> for mock cloud metadata labs.
          </li>
          <li>
            Include <code className="eh-code-inline">solution/WRITEUP.md</code> and{" "}
            <code className="eh-code-inline">solution/verify.py</code> (using{" "}
            <code className="eh-code-inline">http://127.0.0.1:8080</code> +{" "}
            <code className="eh-code-inline">Host</code> header), then run{" "}
            <code className="eh-code-inline">python scripts/validate_repo.py --strict</code>.
          </li>
        </ul>
      </section>
    </div>
  );
}
