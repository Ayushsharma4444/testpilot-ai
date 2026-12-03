import { Suspense } from "react";

import { ProjectDetailPage } from "@/features/projects/components/project-detail-page";

interface PageProps {
  params: Promise<{
    projectId: string;
  }>;
}

async function ProjectRoute({ params }: PageProps) {
  const { projectId } = await params;

  return <ProjectDetailPage projectId={projectId} />;
}

export default function Page(props: PageProps) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-50">
          <p className="text-sm font-medium text-slate-500">Loading project...</p>
        </div>
      }
    >
      <ProjectRoute {...props} />
    </Suspense>
  );
}