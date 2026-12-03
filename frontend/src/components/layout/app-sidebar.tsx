"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navigation = [
  {
    label: "Dashboard",
    href: "/",
    icon: "▦",
  },
  {
    label: "Projects",
    href: "/projects",
    icon: "◫",
  },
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
  {
    label: "Reports",
    href: "/reports",
    icon: "▤",
  },
  {
  label: "Test Cases",
  href: "/test-cases",
}
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">

      <div className="border-b border-slate-100 px-6 py-7">

        <Link href="/">
          <h1 className="text-2xl font-bold tracking-tight">
            <span className="text-indigo-600">Test</span>
            Pilot AI
          </h1>

          <p className="mt-1 text-xs text-slate-500">
            Autonomous QA Platform
          </p>
        </Link>

      </div>

      <div className="flex-1 px-4 py-7">

        <p className="mb-4 px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Workspace
        </p>

        <nav className="space-y-1">

          {navigation.map((item) => {

            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium transition-all ${
                  active
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`}
              >

                <span className="text-lg">
                  {item.icon}
                </span>

                {item.label}

              </Link>
            );
          })}

        </nav>

      </div>

      <div className="m-4 rounded-xl bg-slate-900 p-5 text-white">

        <p className="text-sm font-semibold">
          AI-powered testing
        </p>

        <p className="mt-2 text-xs leading-5 text-slate-300">
          Visual regression and functional testing in one platform.
        </p>

      </div>

    </aside>
  );
}