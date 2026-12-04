import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Play, Download, RefreshCw, Copy } from "lucide-react";
import { clipApi, renderApi, seoApi } from "@/services/api";
import type { Clip, ClipStatus, ProjectStatus } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { VideoPlayer } from "@/components/VideoPlayer";
import { Timeline } from "@/components/Timeline";
import { ReframeControls } from "@/components/ReframeControls";
import { Shell } from "@/components/Shell";
import { motion } from "framer-motion";

export function ClipEditor() {
  const { id } = useParams();
  const clipId = id ? parseInt(id, 10) : NaN;

  const [clip, setClip] = useState<Clip | null>(null);
  const [loading, setLoading] = useState(true);
  const [trimStart, setTrimStart] = useState(0);
  const [trimEnd, setTrimEnd] = useState(0);
  const [isRendering, setIsRendering] = useState(false);
  const [rendered, setRendered] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadClip = async () => {
    try {
      const data = await clipApi.get(clipId);
      setClip(data);
      setTrimStart(data.start_time);
      setTrimEnd(data.end_time);
      setRendered(!!data.rendered_path);
    } catch (err) {
      setError(`Failed to load clip: ${(err as Error).message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClip();
  }, [clipId]);

  const handleTrimUpdate = async () => {
    if (!clip || trimStart >= trimEnd) return;
    try {
      await clipApi.update(clip.id, {
        start_time: trimStart,
        end_time: trimEnd,
      });
      setClip((prev) =>
        prev ? { ...prev, start_time: trimStart, end_time: trimEnd } : prev
      );
      setRendered(false);
    } catch (err) {
      setError(`Failed to update trim: ${(err as Error).message}`);
    }
  };

  const handleRender = async () => {
    if (!clip) return;
    setIsRendering(true);
    setError(null);
    try {
      await renderApi.render(clip.id, {
        aspect_ratio: clip.aspect_ratio,
        reframe_enabled: clip.reframe_enabled,
        burn_captions: true,
      });
      setRendered(true);
      setIsRendering(false);
      loadClip();
    } catch (err) {
      setError(`Render failed: ${(err as Error).message}`);
      setIsRendering(false);
    }
  };

  const handleDownload = async () => {
    if (!clip?.rendered_path) return;
    try {
      const info = await fetch(`/api/clips/${clipId}/download/`);
      const data = await info.json();
      window.location.href = `http://127.0.0.1:8000/clips/${data.filename}`;
    } catch (err) {
      setError(`Download failed: ${(err as Error).message}`);
    }
  };

  const handleGenerateSEO = async () => {
    if (!clip) return;
    setError(null);
    try {
      await seoApi.generate(clip.id);
      loadClip();
    } catch (err) {
      setError(`SEO generation failed: ${(err as Error).message}`);
    }
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
  };

  if (loading || !clip) {
    return (
      <Shell>
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex items-center justify-center min-h-[400px]"
        >
          <div className="text-center">
            <div className="w-10 h-10 border-4 border-[#d4af37] border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-muted">Loading clip</p>
          </div>
        </motion.div>
      </Shell>
    );
  }

  return (
    <Shell showBack backLabel="Project">
      {error && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="alert alert-error"
        >
          <span className="alert-icon">⚠</span>
          <div className="flex-1">
            <p className="text-sm font-medium text-error">{error}</p>
          </div>
        </motion.div>
      )}

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col lg:flex-row gap-6"
      >
        {/* Left: Video preview + timeline */}
        <div className="lg:w-2/3 flex flex-col gap-4">
          <div className="surface rounded-xl border border-border overflow-hidden flex flex-col">
            <div className="p-4 border-b border-border/50 flex justify-between items-center">
              <div>
                <h2 className="text-heading">Clip #{clip.id}</h2>
                <p className="text-caption text-muted">
                  {clip.start_time.toFixed(1)}s &rarr; {clip.end_time.toFixed(1)}s ({clip.duration.toFixed(1)}s)
                </p>
              </div>
              <StatusBadge status={clip.status as ProjectStatus | ClipStatus} />
            </div>
            <div className="p-0">
              <div className="video-preview ratio-9-16">
                <VideoPlayer clip={clip} aspectRatio={clip.aspect_ratio} />
              </div>
            </div>
          </div>

          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50">
              <h3 className="text-heading">Trim</h3>
              <p className="text-caption text-muted">Adjust the start and end of your clip</p>
            </div>
            <div className="p-4 space-y-4">
              <Timeline
                startTime={trimStart}
                endTime={trimEnd}
                duration={clip.duration}
                currentTime={0}
                onStartChange={(t) => setTrimStart(t)}
                onEndChange={(t) => setTrimEnd(t)}
                onSeek={() => {}}
              />
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="field-label">Start (s)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={trimStart}
                    onChange={(e) => setTrimStart(parseFloat(e.target.value) || 0)}
                    className="input"
                  />
                </div>
                <div>
                  <label className="field-label">End (s)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={trimEnd}
                    onChange={(e) => setTrimEnd(parseFloat(e.target.value) || 0)}
                    className="input"
                  />
                </div>
              </div>
              <button
                onClick={handleTrimUpdate}
                disabled={trimStart >= trimEnd || isRendering}
                className="btn-primary w-full"
              >
                Update trim
              </button>
              <p className="text-caption text-muted">
                Duration: {(trimEnd - trimStart).toFixed(1)}s
              </p>
            </div>
          </div>
        </div>

        {/* Right: Controls */}
        <div className="lg:w-1/3 flex flex-col gap-4">
          {/* Reframe */}
          <ReframeControls clip={clip} onUpdate={() => {}} />

          {/* Captions */}
          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50">
              <h3 className="text-heading">Captions</h3>
            </div>
            <div className="p-4 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm text-text">Burn captions into video</span>
                <button
                  className="relative w-14 h-7 bg-[#d4af37] rounded-full p-0.5 transition-colors"
                  disabled
                >
                  <span className="block w-5 h-5 rounded-full bg-[#0a0a0b] shadow transition-transform translate-x-7" />
                </button>
              </div>
              <div>
                <label className="field-label">Caption style</label>
                <div className="segmented-control">
                  <button className="segment-btn active">Clean</button>
                  <button className="segment-btn">Bold</button>
                  <button className="segment-btn">Highlight</button>
                </div>
              </div>
              <div>
                <label className="field-label">Position</label>
                <div className="segmented-control">
                  <button className="segment-btn active">Bottom</button>
                  <button className="segment-btn">Center</button>
                </div>
              </div>
              <div>
                <label className="field-label">Size</label>
                <div className="segmented-control">
                  <button className="segment-btn">Small</button>
                  <button className="segment-btn active">Medium</button>
                  <button className="segment-btn">Large</button>
                </div>
              </div>
            </div>
          </div>

          {/* Export */}
          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50">
              <h3 className="text-heading">Export</h3>
            </div>
            <div className="p-4 space-y-4">
              <button
                onClick={handleRender}
                disabled={isRendering || clip.status === "READY"}
                className="btn-primary btn-lg w-full"
              >
                {isRendering ? (
                  <div className="flex items-center gap-2">
                    <div className="w-4 h-4 border-2 border-t-transparent rounded-full animate-spin" />
                    <span>Rendering MP4...</span>
                  </div>
                ) : rendered ? (
                  "Re-render MP4"
                ) : (
                  <>
                    <Play className="w-4 h-4 mr-2" /> Export MP4
                  </>
                )}
              </button>
              {clip.rendered_path && (
                <button
                  onClick={handleDownload}
                  className="btn-secondary btn-lg w-full"
                >
                  <Download className="w-4 h-4 mr-2" /> Download MP4
                </button>
              )}
            </div>
          </div>

          {/* SEO Panel */}
          <div className="surface rounded-xl border border-border overflow-hidden">
            <div className="p-4 border-b border-border/50 flex justify-between items-center">
              <h3 className="text-heading">SEO & social</h3>
              <button
                onClick={handleGenerateSEO}
                disabled={!clip.transcript_text}
                className="btn-secondary btn-sm"
              >
                <RefreshCw className="w-4 h-4 mr-2" /> Generate
              </button>
            </div>
            <div className="p-4 space-y-3">
              {!clip.transcript_text && (
                <div className="text-center py-4 text-muted">
                  <p className="text-sm">No transcript available</p>
                  <p className="text-xs mt-1">SEO will be generated after analysis</p>
                </div>
              )}
              {clip.transcript_text && (
                <>
                  <div className="seo-field">
                    <label className="field-label">Title</label>
                    <div className="seo-field-row">
                      <input
                        type="text"
                        value={clip.seo_title || ""}
                        readOnly
                        className="input"
                        placeholder="Auto-generated title"
                      />
                      {clip.seo_title && (
                        <button
                          onClick={() => handleCopy(clip.seo_title ?? "")}
                          className="copy-btn"
                        >
                          <Copy className="w-3 h-3" /> Copy
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="seo-field">
                    <label className="field-label">Description</label>
                    <div className="seo-field-row">
                      <textarea
                        value={clip.seo_description ?? ""}
                        readOnly
                        rows={2}
                        className="input resize-none"
                        placeholder="Auto-generated description"
                      />
                      {clip.seo_description && (
                        <button
                          onClick={() => handleCopy(clip.seo_description ?? "")}
                          className="copy-btn"
                        >
                          <Copy className="w-3 h-3" /> Copy
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="seo-field">
                    <label className="field-label">Hashtags</label>
                    <div className="seo-field-row">
                      <input
                        type="text"
                        value={clip.seo_hashtags ?? ""}
                        readOnly
                        className="input"
                        placeholder="#shorts #video"
                      />
                      {clip.seo_hashtags && (
                        <button
                          onClick={() => handleCopy(clip.seo_hashtags ?? "")}
                          className="copy-btn"
                        >
                          <Copy className="w-3 h-3" /> Copy
                        </button>
                      )}
                    </div>
                  </div>
                  {clip.seo_keywords && (
                    <div className="seo-field">
                      <label className="field-label">Keywords</label>
                      <p className="text-sm text-muted break-all">{clip.seo_keywords}</p>
                    </div>
                  )}
                  {clip.seo_hook && (
                    <div className="seo-field">
                      <label className="field-label">Hook (first 3s)</label>
                      <p className="text-sm text-muted italic break-all">
                        "{clip.seo_hook}"
                      </p>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      </motion.div>
    </Shell>
  );
}
