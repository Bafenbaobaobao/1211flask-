import Sidebar from "@/components/Sidebar";
import Dashboard from "@/components/Dashboard";

export default function Home() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell">
        <Dashboard />
      </div>
    </main>
  );
}
