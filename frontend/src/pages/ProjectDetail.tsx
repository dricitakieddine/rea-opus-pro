import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Play, RefreshCw } from "lucide-react";
import { projectApi, analyzeApi, statusApi } from "@/services/api";
import type { Project, ProjectStatus } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { ProcessingStages } from "@/components/ProcessingStages";
import { UploadZone } from "@/components/UploadZone";
import { Shell } from "@/components/Shell";
import { ClipCard } from "@/components/ClipCard";
import { EmptyState } from "@/components/EmptyState";
import { motion } from "framer-motion";

export function ProjectDetail() {
  const { id } = useParams();
  const projectId = id ? parseInt(id, 10) : NaN;
  const navigate = useNavigate();

  const [project, setProject] = useState<Project | null>(null);
  const [status, setStatus] = useState<{
    project_id: number;
    status: string;
    progress: number;
    current_step: string | null;
    error_message: string | null;
    clip_count: number;
  } | null>(null);
  const [pollInterval, setPollInterval] = useState<ReturnType<typeof setInterval> | null>(null);

  const loadProject = async () => {
    try {
      const data = await projectApi.get(projectId);
      setProject(data);
    } catch (err) {
      navigate("/");
    }
  };

  const loadStatus = async () => {
    try {
      const data = await statusApi.get(projectId);
      setStatus(data);
    } catch (err) {
      console.error("Failed to load status:", err);
    }
  };

  const startPolling = () => {
    if (pollInterval) clearInterval(pollInterval);
    const interval = setInterval(() => {
      loadStatus();
      if (
        status?.status === "READY" ||
        status?.status === "COMPLETE" ||
        status?.status === "ERROR" ||
        status?.status === "CANCELLED"
      ) {
        clearInterval(interval);
        loadProject();
      }
    }, 2000);
    setPollInterval(interval);
  };

  const handleAnalyze = async () => {
    try {
      await analyzeApi.start(projectId);
      setStatus((prev) =>
        prev
          ? { ...prev, status: "QUEUED", progress: 5, project_id: prev.project_id }
          : null
      );
      startPolling();
    } catch (err) {
      setStatus((prev) =>
        prev ? { ...prev, error_message: (err as Error).message } : null
      );
    }
  };

  const handleCancel = async () => {
    try {
      await projectApi.cancel(projectId);
      setStatus((prev) =>
        prev
          ? { ...prev, status: "CANCELLED", error_message: "Cancelled by user" }
          : null
      );
      loadProject();
    } catch (err) {
      console.error("Cancel failed:", err);
    }
  };

  const handleUploadComplete = () => {
    loadProject();
    loadStatus();
  };

  useEffect(() => {
    loadProject();
    loadStatus();
    if (
      project?.status !== "READY" &&
      project?.status !== "COMPLETE" &&
      project?.status !== "ERROR" &&
      project?.status !== "CANCELLED"
    ) {
      startPolling();
    }
    return () => {
      if (pollInterval) clearInterval(pollInterval);
    };
  }, [projectId, status?.status]);

  if (!project) {
    return (
      <Shell>
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex items-center justify-center min-h-[400px]"
        >
          <div className="text-center">
            <div className="w-10 h-10 border-4 border-[#d4af37] border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-muted">Loading project</p>
          </div>
        </motion.div>
      </Shell>
    );
  }

  const canAnalyze =
    project.status === "QUEUED" ||
    project.status === "ERROR" ||
    project.status === "READY" ||
    project.status === "COMPLETE" ||
    project.status === "CANCELLED";

  const canCancel =
    project.status === "QUEUED" ||
    project.status === "DOWNLOADING" ||
    project.status === "EXTRACTING" ||
    project.status === "TRANSCRIBING" ||
    project.status === "ANALYZING" ||
    project.status === "DETECTING_CLIPS" ||
    project.status === "RANKING" ||
    project.status === "GENERATING";

  return (
    <Shell showBack backLabel="Projects">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col lg:flex-row gap-6"
      >
        {/* Left column: Upload + Processing */}
        <div className="lg:w-1/4 flex flex-col gap-6">
          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50">
              <h3 className="text-heading mb-2">Source video</h3>
              <p className="text-caption">Import your long-form video</p>
            </div>
            <div className="p-4">
              {!project.source_filename ? (
                <div className="space-y-4">
                  <p className="text-caption text-muted">No video imported yet.</p>
                  <UploadZone
                    projectId={projectId}
                    onUploadComplete={handleUploadComplete}
                  />
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-text">{project.source_filename}</span>
                    <span className="text-xs text-muted">
                      {(project.source_size_bytes || 0) / 1024 / 1024} MB
                    </span>
                  </div>
                  {project.source_duration && (
                    <div className="flex items-center justify-between text-xs text-muted">
                      <span>Duration</span>
                      <span>{project.source_duration.toFixed(1)}s</span>
                    </div>
                  )}
                  {project.source_width && project.source_height && (
                    <div className="flex items-center justify-between text-xs text-muted">
                      <span>Resolution</span>
                      <span>{project.source_width} × {project.source_height}</span>
                    </div>
                  )}
                  <div className="flex gap-2">
                    <button
                      onClick={handleAnalyze}
                      disabled={!canAnalyze}
                      className="btn-primary w-full"
                    >
                      {canCancel ? "Analysis running..." : "Analyze video"}
                    </button>
                    {canCancel && (
                      <button
                        onClick={handleCancel}
                        className="btn-danger w-full btn-sm"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>

          {project.source_filename && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="ProcessingStages-wrapper"
            >
              <ProcessingStages
                status={project.status as ProjectStatus}
                errorMessage={project.error_message || status?.error_message || null}
              />
            </motion.div>
          )}
        </div>

        {/* Right column: Main workspace */}
        <div className="lg:w-3/4 flex flex-col gap-6">
          <div className="surface rounded-xl border border-border overflow-hidden flex flex-col">
            <div className="p-4 border-b border-border/50 flex justify-between items-start sm:items-center sm:flex-row gap-3">
              <div>
                <h1 className="text-heading">{project.title}</h1>
                <p className="text-caption text-muted">
                  {project.description || "No description"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={project.status as ProjectStatus} />
                {project.clip_count > 0 && (
                  <button
                    onClick={() => {
                      const firstClip = project.clips?.[0];
                      if (firstClip) navigate(`/clips/${firstClip.id}`);
                    }}
                    className="btn-secondary btn-sm"
                  >
                    <Play className="w-4 h-4 mr-2" /> Open first clip
                  </button>
                )}
              </div>
            </div>

            {project.source_filename ? (
              <div className="p-6">
                <div className="video-preview ratio-16-9">
                  <video
                    src={`http://127.0.0.1:8000/uploads/${project.source_path?.split("/").pop() ?? ""}`}
                    preload="metadata"
                    className="w-full h-full"
                  />
                  <div className="video-overlay">
                    <button className="video-control-btn">
                      <Play className="w-8 h-8 text-white" />
                    </button>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-muted">
                  <span>{project.source_filename}</span>
                  <span>{(project.source_size_bytes || 0) / 1024 / 1024} MB</span>
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-12 border-2 border-border dashed rounded-xl bg-surface/50">
                <Play className="w-12 h-12 text-border mb-3" />
                <p className="text-muted">Import a video to preview</p>
              </div>
            )}
          </div>

          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50 flex justify-between items-center">
              <div>
                <h3 className="text-heading">Detected clips ({project.clip_count})</h3>
                <p className="text-caption text-muted">
                  AI-selected highlight candidates from your video
                </p>
              </div>
              {project.clips && project.clips.length > 0 && (
                <button
                  onClick={() => {
                    const firstClip = project.clips?.[0];
                    if (firstClip) navigate(`/clips/${firstClip.id}`);
                  }}
                  className="btn-secondary btn-sm"
                >
                  <RefreshCw className="w-4 h-4 mr-2" /> Re-analyze
                </button>
              )}
            </div>

            {project.clips && project.clips.length > 0 ? (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="p-4"
              >
                <div className="space-y-3">
                  {project.clips.map((clip, index) => (
                    <motion.div
                      key={clip.id}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: index * 0.05 }}
                    >
                      <ClipCard
                        clip={clip}
                        onUpdate={loadProject}
                        onDelete={() => loadProject()}
                      />
                    </motion.div>
                  ))}
                </div>
              </motion.div>
            ) : (
              <div className="p-8 text-center">
                <EmptyState
                  icon={<Play className="w-8 h-8" />}
                  title="No clips yet"
                  subtitle={
                    project.status === "READY" || project.status === "COMPLETE"
                      ? "No clips were detected. Try analyzing again."
                      : "Start analysis to detect highlight clips."
                  }
                  actionLabel={
                    project.status === "QUEUED" ||
                    project.status === "ERROR" ||
                    project.status === "CANCELLED" ||
                    project.status === "COMPLETE"
                      ? "Analyze video"
                      : "Start analysis"
                  }
                  onAction={handleAnalyze}
                />
              </div>
            )}
          </div>
        </div>
      </motion.div>
    </Shell>
  );
}
