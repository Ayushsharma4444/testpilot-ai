import { ScreenConfigurationPage } from "@/features/projects/components/screen-configuration-page";

interface PageProps {
  params: Promise<{
    projectId: string;
    screenId: string;
  }>;
}

export default async function Page({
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