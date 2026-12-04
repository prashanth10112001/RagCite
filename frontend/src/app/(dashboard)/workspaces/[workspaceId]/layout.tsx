import WorkspaceNav from "@/components/workspace-nav";

export default async function WorkspaceLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ workspaceId: string }>;
}) {
  const { workspaceId } = await params;

  return (
    <>
      <WorkspaceNav workspaceId={workspaceId} />

      {children}
    </>
  );
}