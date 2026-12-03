import { useEffect, useState } from "react";
import { LayoutDashboard, Play, PlayCircle, Link } from "lucide-react";
import { projectApi, uploadApi, analyzeApi } from "@/services/api";
import type { Project } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Shell } from "@/components/Shell";
import { EmptyState } from "@/components/EmptyState";

export function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [urlInput, setUrlInput] = useState("");
  const [urlError, setUrlError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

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

  const handleUrlSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const url = urlInput.trim();
    if (!url) return;

    const urlPattern = /^(https?:\/\/)/i;
    if (!urlPattern.test(url)) {
      setUrlError("Please enter a valid URL starting with http:// or https://");
      setTimeout(() => setUrlError(null), 4000);
      return;
    }

    setUrlError(null);
    setDownloading(true);

    try {
      // Create a new project
      const project = await projectApi.create({
        title: `Video from ${new URL(url).hostname}`,
        description: `Imported from URL: ${url}`,
      });

      // Download the video from the URL
      await uploadApi.downloadUrl(project.id, url);

      // Start analysis
      await analyzeApi.start(project.id);

      // Redirect to project detail
      window.location.href = `/projects/${project.id}`;
    } catch (err) {
      setUrlError((err as Error).message || "Failed to download video");
      setDownloading(false);
    }
  };

  if (loading) {
    return (
      <Shell>
        <div className="flex items-center justify-center min-h-[400px]">
          <div className="text-center">
            <div className="w-10 h-10 border-4 border-accent border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-muted">Loading projects</p>
          </div>
        </div>
      </Shell>
    );
  }

  return (
    <Shell>
      {/* Hero */}
      <div className="mb-8 surface-elev rounded-[20px] border border-border p-8 md:p-12">
        <div className="max-w-2xl">
          <h1 className="text-display mb-3">Turn long videos into short-form content.</h1>
          <p className="text-muted mb-6 text-lg max-w-lg">
            Upload a video or paste a URL to let REA find, reframe and caption the strongest moments.
          </p>
          <div className="flex flex-col sm:flex-row gap-3">
            <form onSubmit={handleUrlSubmit} className="flex-1 min-w-[280px]">
              <div className="relative">
                <input
                  type="text"
                  placeholder="Paste video URL…"
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  className="input pl-10 pr-10 w-full"
                  disabled={downloading}
                />
                <Link className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                {downloading && (
                  <button
                    type="button"
                    disabled
                    className="absolute right-3 top-1/2 -translate-y-1/2 btn-ghost btn-sm"
                  >
                    <div className="w-4 h-4 border-2 border-t-transparent rounded-full animate-spin text-accent" />
                  </button>
                )}
              </div>
              {urlError && (
                <div className="alert alert-error mt-3">
                  <span className="alert-icon">⚠</span>
                  <span className="text-sm">{urlError}</span>
                </div>
              )}
              <button
                type="submit"
                disabled={!urlInput.trim() || downloading}
                className="btn-primary w-full mt-4 flex items-center justify-center gap-2"
              >
                {downloading ? (
                  <>
                    Downloading…
                    <div className="w-4 h-4 border-2 border-t-transparent rounded-full animate-spin text-white" />
                  </>
                ) : (
                  <>
                    <PlayCircle className="w-4 h-4" /> Analyze Video
                  </>
                )}
              </button>
            </form>
            <button
              onClick={() => window.location.href = "/projects"}
              className="btn-secondary btn-lg"
            >
              <LayoutDashboard className="w-4 h-4 mr-2" /> View projects
            </button>
          </div>
        </div>
      </div>

      {/* Recent projects */}
      <div className="section mb-4">
        <h2 className="section-title">Recent projects</h2>
      </div>

      {projects.length === 0 ? (
        <EmptyState
          icon={<LayoutDashboard className="w-8 h-8" />}
          title="No projects yet"
          subtitle="Upload your first long-form video or paste a URL to start creating shorts."
          actionLabel="Upload video"
          onAction={() => {
            window.location.href = "/projects";
          }}
        />
      ) : (
        <div className="space-y-3">
          {projects.map((project) => (
            <div
              key={project.id}
              className="clip-card cursor-pointer group"
              onClick={() => {
                window.location.href = `/projects/${project.id}`;
              }}
            >
              <div className="clip-thumbnail">
                <div className="absolute inset-0 flex items-center justify-center">
                  <button className="w-10 h-10 bg-accent text-white rounded-full flex items-center justify-center">
                    <Play className="w-5 h-5" />
                  </button>
                </div>
                <div className="absolute bottom-2 left-2 bg-black/60 text-white text-[10px] px-2 py-1 rounded">
                  {project.source_duration ? project.source_duration.toFixed(0) + "s" : "—"}
                </div>
              </div>
              <div className="clip-body">
                <div className="flex justify-between items-start mb-1">
                  <h3 className="clip-title">{project.title}</h3>
                  <StatusBadge status={project.status} size="sm" />
                </div>
                <div className="clip-meta">
                  <span>{project.clip_count} clip{project.clip_count !== 1 ? "s" : ""}</span>
                  <span>{new Date(project.created_at).toLocaleDateString()}</span>
                </div>
                <div className="flex items-center gap-2 mt-3 pt-3 border-t border-border/50">
                  <span className="text-caption font-medium">Open project</span>
                  <span className="text-accent text-xs">→</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Shell>
  );
}