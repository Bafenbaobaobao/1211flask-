import Sidebar from "@/components/Sidebar";
import BusinessWorkspace from "@/components/BusinessWorkspace";

export default function ClubPage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell business-main-shell">
        <BusinessWorkspace section="club" />
      </div>
    </main>
  );
}
