import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Upload,
  Link as LinkIcon,
  FolderKanban,
  ArrowRight,
  Clock,
  Sparkles,
  Layers,
} from "lucide-react";
import { projectApi, uploadApi, analyzeApi } from "@/services/api";
import type { Project } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Shell } from "@/components/Shell";
import { motion } from "framer-motion";

export function Dashboard() {
  const navigate = useNavigate();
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
      const project = await projectApi.create({
        title: `Imported from ${new URL(url).hostname}`,
        description: `Source URL: ${url}`,
      });

      await uploadApi.downloadUrl(project.id, url);
      await analyzeApi.start(project.id);

      navigate(`/projects/${project.id}`);
    } catch (err) {
      setUrlError((err as Error).message || "Failed to download video");
      setDownloading(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      setLoading(true);
      const project = await projectApi.create({
        title: file.name.replace(/\.[^/.]+$/, ""),
        description: `Uploaded local file: ${file.name}`,
      });

      const formData = new FormData();
      formData.append("file", file);
      await uploadApi.uploadVideo(project.id, file);
      await analyzeApi.start(project.id);

      navigate(`/projects/${project.id}`);
    } catch (err) {
      alert((err as Error).message || "Upload failed");
      setLoading(false);
    }
  };

  return (
    <Shell>
      {/* Editorial Hero Banner */}
      <div className="relative mb-12 overflow-hidden rounded-2xl border border-border bg-gradient-to-b from-white to-[#f7f5f2] p-8 md:p-12 shadow-sm">
        <div className="absolute right-0 top-0 -mr-16 -mt-16 h-96 w-96 rounded-full bg-[#d4af37]/5 blur-3xl pointer-events-none" />

        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#d4af37]/10 border border-[#d4af37]/20 text-[#b8860b] text-xs font-semibold tracking-wide uppercase mb-6">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Creative Video Intelligence</span>
          </div>

          <h1 className="text-3xl md:text-5xl font-bold tracking-tight text-[#1a1a1a] mb-4 leading-tight">
            Long videos. <span className="text-[#b8860b]">Short stories.</span>
          </h1>

          <p className="text-base md:text-lg text-[#5a5a5a] mb-8 leading-relaxed max-w-2xl">
            Reelize transforms your raw footage, podcasts, and recordings into engaging, platform-ready clips with automatic scene detection, active speaker tracking, and local AI.
          </p>

          {/* Symmetrical Dual Import Actions */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Action 1: Upload Local File */}
            <label className="flex flex-col items-center justify-center p-6 border-2 border-dashed border-border hover:border-[#d4af37] bg-white/70 hover:bg-white rounded-xl cursor-pointer transition-all duration-200 group text-center shadow-sm">
              <input
                type="file"
                accept="video/*"
                onChange={handleFileUpload}
                className="hidden"
                disabled={loading}
              />
              <div className="w-10 h-10 rounded-full bg-surface-elev flex items-center justify-center mb-3 group-hover:scale-110 group-hover:bg-[#d4af37]/10 transition-all text-[#1a1a1a]">
                <Upload className="w-5 h-5 text-[#1a1a1a] group-hover:text-[#b8860b]" />
              </div>
              <span className="text-sm font-semibold text-[#1a1a1a] mb-1">
                Upload raw video file
              </span>
              <span className="text-xs text-[#888888]">
                MP4, MOV, MKV up to 4K resolution
              </span>
            </label>

            {/* Action 2: URL Import */}
            <div className="flex flex-col justify-between p-6 border border-border bg-white rounded-xl shadow-sm">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <LinkIcon className="w-4 h-4 text-[#b8860b]" />
                  <span className="text-sm font-semibold text-[#1a1a1a]">
                    Import from Web or YouTube
                  </span>
                </div>
                <p className="text-xs text-[#888888] mb-4">
                  Paste any public video link to download and transcribe automatically.
                </p>
              </div>

              <form onSubmit={handleUrlSubmit} className="space-y-3">
                <input
                  type="text"
                  placeholder="https://youtube.com/watch?v=..."
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  className="input text-xs"
                  disabled={downloading}
                />
                {urlError && (
                  <p className="text-xs text-red-500 font-medium">{urlError}</p>
                )}
                <button
                  type="submit"
                  disabled={!urlInput.trim() || downloading}
                  className="btn btn-primary w-full text-xs"
                >
                  {downloading ? (
                    <>
                      <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      <span>Downloading media...</span>
                    </>
                  ) : (
                    <>
                      <span>Process Web Video</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Projects Section */}
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-border pb-4">
          <div>
            <h2 className="text-lg font-bold text-[#1a1a1a] flex items-center gap-2">
              <FolderKanban className="w-5 h-5 text-[#b8860b]" />
              <span>Recent Workspaces</span>
            </h2>
            <p className="text-xs text-[#888888] mt-0.5">
              Select an active project or review generated short-form clips.
            </p>
          </div>
          <button
            onClick={() => navigate("/projects")}
            className="btn btn-outline btn-sm"
          >
            <span>View All ({projects.length})</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-44 rounded-xl border border-border bg-white animate-pulse p-4" />
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="text-center py-16 border border-dashed border-border rounded-xl bg-white/50">
            <Layers className="w-8 h-8 text-[#888888] mx-auto mb-2 opacity-50" />
            <h3 className="text-sm font-semibold text-[#1a1a1a]">No projects created yet</h3>
            <p className="text-xs text-[#888888] mt-1 max-w-sm mx-auto">
              Drop a video above or paste a URL to generate your first set of social-ready clips.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {projects.slice(0, 6).map((project) => (
              <motion.div
                key={project.id}
                whileHover={{ y: -2 }}
                onClick={() => navigate(`/projects/${project.id}`)}
                className="group flex flex-col justify-between border border-border hover:border-[#d4af37]/60 bg-white rounded-xl p-5 cursor-pointer shadow-sm hover:shadow-md transition-all duration-200"
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <h3 className="text-sm font-bold text-[#1a1a1a] line-clamp-1 group-hover:text-[#b8860b] transition-colors">
                      {project.title}
                    </h3>
                    <StatusBadge status={project.status} size="sm" />
                  </div>
                  <p className="text-xs text-[#888888] line-clamp-2 mb-4 leading-relaxed">
                    {project.description || project.source_filename || "Video workspace"}
                  </p>
                </div>

                <div className="pt-3 border-t border-border/60 flex items-center justify-between text-[11px] text-[#888888]">
                  <div className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5" />
                    <span>
                      {project.source_duration
                        ? `${project.source_duration.toFixed(0)}s`
                        : "Processing"}
                    </span>
                  </div>
                  <div className="flex items-center gap-1 font-semibold text-[#1a1a1a]">
                    <span>{project.clip_count} clips</span>
                    <ArrowRight className="w-3 h-3 text-[#b8860b] group-hover:translate-x-0.5 transition-transform" />
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </div>
    </Shell>
  );
}
