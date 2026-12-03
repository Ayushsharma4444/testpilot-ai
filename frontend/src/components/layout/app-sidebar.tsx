"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

interface AppSidebarProps {
  mobileOpen?: boolean;
  onClose?: () => void;
}

const navigationGroups = [
  {
    title: "Overview",
    items: [
      {
        label: "Dashboard",
        href: "/",
        icon: "▦",
      },
    ],
  },
  {
    title: "Workspace",
    items: [
      {
        label: "Projects",
        href: "/projects",
        icon: "◫",
      },
      {
        label: "Test Cases",
        href: "/test-cases",
        icon: "☷",
      },
    ],
  },
  {
    title: "Quality Assurance",
    items: [
      {
        label: "Test Executions",
        href: "/executions",
        icon: "◷",
      },
      {
        label: "AI Findings",
        href: "/findings",
        icon: "⚑",
      },
    ],
  },
  {
    title: "Reports",
    items: [
      {
        label: "Reports",
        href: "/reports",
        icon: "▤",
      },
    ],
  },
];

function SidebarContent({
  onNavigate,
}: {
  onNavigate?: () => void;
}) {
  const pathname = usePathname();

  return (
    <>
      <div className="border-b border-slate-100 px-6 py-7">
        <Link
          href="/"
          onClick={onNavigate}
          className="inline-block"
        >
          <h1 className="text-2xl font-bold tracking-tight">
            <span className="text-indigo-600">Test</span>
            <span className="text-slate-900">Pilot AI</span>
          </h1>

          <p className="mt-1 text-xs text-slate-500">
            Autonomous QA Platform
          </p>
        </Link>
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-6">
        {navigationGroups.map((group) => (
          <div key={group.title} className="mb-7">

            <p className="mb-3 px-3 text-[11px] font-bold uppercase tracking-[0.12em] text-slate-400">
              {group.title}
            </p>

            <nav className="space-y-1">
              {group.items.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname === item.href ||
                      pathname.startsWith(`${item.href}/`);

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={`group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      active
                        ? "bg-indigo-50 text-indigo-700"
                        : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"
                    }`}
                  >
                    <span
                      className={`flex h-6 w-6 items-center justify-center rounded-md text-lg ${
                        active
                          ? "text-indigo-600"
                          : "text-slate-400 group-hover:text-slate-700"
                      }`}
                      aria-hidden="true"
                    >
                      {item.icon}
                    </span>

                    {item.label}

                    {active && (
                      <span className="ml-auto h-1.5 w-1.5 rounded-full bg-indigo-600" />
                    )}
                  </Link>
                );
              })}
            </nav>

          </div>
        ))}
      </div>

      <div className="m-4 rounded-xl border border-slate-700 bg-slate-900 p-5 text-white">
        <div className="mb-3 flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500 text-xs font-bold">
            AI
          </span>

          <p className="text-sm font-semibold">
            Intelligent QA
          </p>
        </div>

        <p className="text-xs leading-5 text-slate-300">
          Visual regression and functional testing in one platform.
        </p>
      </div>
    </>
  );
}

export function AppSidebar({
  mobileOpen = false,
  onClose,
}: AppSidebarProps) {
  return (
    <>
      {/* Desktop Sidebar */}

      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <Suspense fallback={<div className="flex-1" />}>
          <SidebarContent />
        </Suspense>
      </aside>

      {/* Mobile Sidebar */}

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">

          <button
            type="button"
            aria-label="Close navigation"
            onClick={onClose}
            className="absolute inset-0 bg-slate-950/40"
          />

          <aside className="relative flex h-full w-72 max-w-[85vw] flex-col bg-white shadow-xl">
            <div className="absolute right-3 top-5 z-10">
              <button
                type="button"
                onClick={onClose}
                aria-label="Close sidebar"
                className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
              >
                ✕
              </button>
            </div>

            <Suspense fallback={<div className="flex-1" />}>
              <SidebarContent onNavigate={onClose} />
            </Suspense>
          </aside>

        </div>
      )}
    </>
  );
}