import Sidebar from "@/components/Sidebar";
import KnowledgePanel from "@/components/KnowledgePanel";

export default function KnowledgePage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell business-main-shell">
        <KnowledgePanel />
      </div>
    </main>
  );
}
