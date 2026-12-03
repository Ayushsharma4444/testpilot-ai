import { Suspense } from "react";

import { ScreenConfigurationPage } from "@/features/projects/components/screen-configuration-page";

interface PageProps {
  params: Promise<{
    projectId: string;
    screenId: string;
  }>;
}

async function ScreenRoute({
  params,
}: PageProps) {
  const { projectId, screenId } = await params;

  return (
    <ScreenConfigurationPage
      projectId={projectId}
      screenId={screenId}
    />
  );
}

export default function Page(props: PageProps) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-50">
          <p className="text-sm font-medium text-slate-500">
            Loading screen configuration...
          </p>
        </div>
      }
    >
      <ScreenRoute {...props} />
    </Suspense>
  );
}