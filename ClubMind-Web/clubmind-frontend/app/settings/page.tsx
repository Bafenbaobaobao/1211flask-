import Sidebar from "@/components/Sidebar";
import SettingsPanel from "@/components/SettingsPanel";

export default function SettingsPage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell business-main-shell">
        <SettingsPanel />
      </div>
    </main>
  );
}
