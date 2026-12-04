import { useEffect, useState } from "react";
import { LayoutList, Search, Plus } from "lucide-react";
import { projectApi } from "@/services/api";
import type { Project } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Shell } from "@/components/Shell";
import { motion } from "framer-motion";

export function Projects() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");

  const loadProjects = async () => {
    try {
      const data = await projectApi.list();
      setProjects(data);
    } catch (err) {
      console.error("Failed to load projects:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const filtered = projects.filter(
    (p) =>
      p.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (p.source_filename &&
        p.source_filename.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this project and all its clips?")) return;
    try {
      await projectApi.remove(id);
      setProjects(projects.filter((p) => p.id !== id));
    } catch (err) {
      alert((err as Error).message || "Delete failed");
    }
  };

  return (
    <Shell>
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <div className="flex justify-between items-start sm:items-center sm:flex-row gap-3 mb-4">
          <div>
            <h1 className="text-display">Projects</h1>
            <p className="text-muted">
              Manage your video clipping projects
            </p>
          </div>
          <button
            onClick={() => {
              window.location.href = "/";
            }}
            className="btn-primary"
          >
            <Plus className="w-4 h-4 mr-2" /> New project
          </button>
        </div>
        <div className="relative w-full max-w-md">
          <Search
            className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            type="text"
            placeholder="Search projects…"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="input pl-10 w-full"
          />
        </div>
      </motion.div>

      {loading ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex items-center justify-center min-h-[400px]"
        >
          <div className="text-center">
            <div className="w-10 h-10 border-4 border-[#d4af37] border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-muted">Loading projects</p>
          </div>
        </motion.div>
      ) : filtered.length === 0 ? (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="empty-state"
        >
          <div className="empty-icon">
            <LayoutList className="w-8 h-8" />
          </div>
          <h2 className="empty-title">
            {searchTerm ? "No projects found" : "No projects yet"}
          </h2>
          <p className="empty-subtitle">
            {searchTerm
              ? "Try adjusting your search."
              : "Import your first long-form video to start creating shorts."}
          </p>
          <button
            onClick={() => {
              window.location.href = "/";
            }}
            className="btn-primary"
          >
            Import video
          </button>
        </motion.div>
      ) : (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="space-y-3"
        >
          {filtered.map((project, index) => (
            <motion.div
              key={project.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
              className="surface rounded-xl border border-border overflow-hidden hover:border-border-hover transition-colors group"
            >
              <div className="p-4">
                <div className="flex justify-between items-start">
                  <div>
                    <h3 className="text-heading">{project.title}</h3>
                    <p className="text-caption text-muted">
                      {project.source_filename ||
                        project.description ||
                        "No description or video yet"}
                    </p>
                  </div>
                  <StatusBadge status={project.status} />
                </div>
              </div>
              <div className="p-4 border-t border-border/50">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div>
                    <p className="text-caption text-muted">Clips</p>
                    <p className="text-text font-medium">{project.clip_count}</p>
                  </div>
                  <div>
                    <p className="text-caption text-muted">Duration</p>
                    <p className="text-text font-medium">
                      {project.source_duration
                        ? project.source_duration.toFixed(1) + "s"
                        : "—"}
                    </p>
                  </div>
                  <div>
                    <p className="text-caption text-muted">Updated</p>
                    <p className="text-text font-medium">
                      {new Date(project.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
              </div>
              <div className="p-4 border-t border-border/50 flex gap-2">
                <button
                  onClick={() => {
                    window.location.href = `/projects/${project.id}`;
                  }}
                  className="btn-secondary flex-1"
                >
                  Open project
                </button>
                <button
                  onClick={() => handleDelete(project.id)}
                  className="btn-danger btn-sm"
                >
                  Delete
                </button>
              </div>
            </motion.div>
          ))}
        </motion.div>
      )}
    </Shell>
  );
}
