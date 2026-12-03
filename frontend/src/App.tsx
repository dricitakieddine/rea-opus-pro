import { Routes, Route } from "react-router-dom";
import { Dashboard } from "@/pages/Dashboard";
import { Projects } from "@/pages/Projects";
import { ProjectDetail } from "@/pages/ProjectDetail";
import { ClipEditor } from "@/pages/ClipEditor";
import { SettingsPage } from "@/pages/Settings";
import { Shell } from "@/components/Shell";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Shell><Dashboard /></Shell>} />
      <Route path="/projects" element={<Shell><Projects /></Shell>} />
      <Route path="/projects/:id" element={<ProjectDetail />} />
      <Route path="/clips/:id" element={<ClipEditor />} />
      <Route path="/settings" element={<Shell><SettingsPage /></Shell>} />
    </Routes>
  );
}