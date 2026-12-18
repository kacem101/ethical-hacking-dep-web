"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function MarkdownView({ content }: { content: string }) {
  return (
    <div className="max-w-[68ch] space-y-4 text-sm leading-relaxed text-[var(--eh-text-secondary)] text-pretty">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h1 className="mt-2 text-xl font-bold tracking-tight text-balance text-[var(--eh-text-primary)]">
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2 className="mt-6 border-b border-[var(--eh-border)] pb-1.5 text-base font-semibold text-balance text-[var(--eh-text-primary)]">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="mt-4 text-sm font-semibold text-[var(--eh-text-primary)]">{children}</h3>
          ),
          p: ({ children }) => <p className="leading-relaxed text-[var(--eh-text-secondary)]">{children}</p>,
          ul: ({ children }) => <ul className="list-disc space-y-1.5 pl-5">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal space-y-1.5 pl-5">{children}</ol>,
          code: ({ className, children }) => {
            const isBlock = Boolean(className);
            if (isBlock) {
              return (
                <code className="block overflow-x-auto rounded-lg border border-[var(--eh-border)] bg-[var(--eh-inset)] p-3.5 font-mono-data text-xs leading-relaxed text-emerald-300">
                  {children}
                </code>
              );
            }
            return (
              <code className="rounded border border-[var(--eh-border)] bg-[var(--eh-inset)] px-1.5 py-0.5 font-mono-data text-xs text-emerald-300">
                {children}
              </code>
            );
          },
          pre: ({ children }) => <pre className="my-2">{children}</pre>,
          blockquote: ({ children }) => (
            <blockquote className="rounded-lg border border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-4 py-2.5 text-xs text-[var(--eh-text-secondary)]">
              {children}
            </blockquote>
          ),
          table: ({ children }) => (
            <div className="overflow-x-auto rounded-lg border border-[var(--eh-border)]">
              <table className="w-full text-left text-xs">{children}</table>
            </div>
          ),
          th: ({ children }) => (
            <th className="border-b border-[var(--eh-border)] bg-[var(--eh-surface-2)] px-3 py-2 font-semibold text-[var(--eh-text-primary)]">
              {children}
            </th>
          ),
          td: ({ children }) => <td className="border-b border-[var(--eh-border)] px-3 py-2">{children}</td>,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
