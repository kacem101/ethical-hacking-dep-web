import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { ActiveInstancesProvider } from "@/components/ActiveInstancesProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { Navbar } from "@/components/Navbar";

const sans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Ethical Hacking — Web, Cloud & Network Range",
  description:
    "Shared learning manual, container/K3s lab launcher, and skill tracker for Ethical Hacking across Web, Cloud, and Network security.",
};

const themeInitScript = `(function(){try{var s=localStorage.getItem("eh-theme");var t=(s==="light"||s==="dark")?s:(window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");document.documentElement.setAttribute("data-theme",t);}catch(e){document.documentElement.setAttribute("data-theme","light");}})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${sans.variable} ${mono.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="min-h-dvh bg-[var(--eh-canvas)] font-sans text-[var(--eh-text-primary)] antialiased">
        <AuthProvider>
          <ActiveInstancesProvider>
            <div className="flex min-h-dvh flex-col">
              <a
                href="#main-content"
                className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:border focus:border-[var(--eh-border-strong)] focus:bg-[var(--eh-surface-1)] focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-[var(--eh-text-primary)]"
              >
                Skip to main content
              </a>
              <Navbar />
              <main
                id="main-content"
                className="mx-auto w-full max-w-[1380px] flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8"
              >
                {children}
              </main>
            </div>
          </ActiveInstancesProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
