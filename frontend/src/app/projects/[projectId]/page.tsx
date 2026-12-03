import { ProjectDetailPage } from "@/features/projects/components/project-detail-page";

interface PageProps {
  params: Promise<{
    projectId: string;
  }>;
}

export default async function Page({
  params,
}: PageProps) {
  const { projectId } = await params;

  return (
    <ProjectDetailPage projectId={projectId} />
  );
}