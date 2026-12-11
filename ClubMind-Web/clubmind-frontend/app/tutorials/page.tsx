import Sidebar from "@/components/Sidebar";
import TutorialsPanel from "@/components/TutorialsPanel";

export default function TutorialsPage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell business-main-shell">
        <TutorialsPanel />
      </div>
    </main>
  );
}
