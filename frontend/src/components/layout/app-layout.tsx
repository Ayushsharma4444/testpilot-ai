import type { ReactNode } from "react";

import { AppSidebar } from "./app-sidebar";
import { AppHeader } from "./app-header";

interface AppLayoutProps {
  children: ReactNode;
  title: string;
  description: string;
}

export function AppLayout({
  children,
  title,
  description,
}: AppLayoutProps) {

  return (
    <div className="flex min-h-screen bg-slate-50">

      <AppSidebar />

      <div className="flex min-w-0 flex-1 flex-col">

        <AppHeader
          title={title}
          description={description}
        />

        <main className="flex-1 p-6 lg:p-10">
          {children}
        </main>

      </div>

    </div>
  );
}