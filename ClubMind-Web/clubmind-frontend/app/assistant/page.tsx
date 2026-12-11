import Sidebar from "@/components/Sidebar";
import Assistant from "@/components/Assistant";

export default function AssistantPage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell assistant-main-shell">
        <Assistant />
      </div>
    </main>
  );
}
