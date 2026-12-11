import Sidebar from "@/components/Sidebar";
import Timeline from "@/components/Timeline";

export default function TimelinePage() {
  return (
    <main className="app-shell">
      <Sidebar />
      <div className="main-shell timeline-main-shell">
        <Timeline />
      </div>
    </main>
  );
}
