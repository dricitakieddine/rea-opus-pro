import { useState } from "react";
import { type Clip } from "@/types";
import { Play, Trash2 } from "lucide-react";
import { StatusBadge } from "./StatusBadge";
import { clipApi, renderApi } from "@/services/api";
import { motion } from "framer-motion";

type ClipCardProps = {
  clip: Clip;
  onUpdate: () => void;
  onDelete: () => void;
};

export function ClipCard({ clip, onUpdate, onDelete }: ClipCardProps) {
  const [isRendering, setIsRendering] = useState(false);
  const [showSEO, setShowSEO] = useState(false);

  const handleRender = async () => {
    setIsRendering(true);
    try {
      await renderApi.render(clip.id, {
        aspect_ratio: clip.aspect_ratio,
        reframe_enabled: clip.reframe_enabled,
        burn_captions: true,
      });
      onUpdate();
    } catch (err) {
      const msg = (err as Error).message || "Render failed";
      alert(msg);
    } finally {
      setIsRendering(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm("Delete this clip?")) return;
    try {
      await clipApi.remove(clip.id);
      onDelete();
    } catch (err) {
      alert((err as Error).message || "Delete failed");
    }
  };

  const scoreColor =
    clip.score >= 70 ? "text-success" : clip.score >= 40 ? "text-warning" : "text-error";
  const scoreLabel =
    clip.score >= 70
      ? "Strong"
      : clip.score >= 40
        ? "Moderate"
        : "Weak";

  return (
    <motion.div
      whileHover={{ y: -2 }}
      className="clip-card"
    >
      <div className="clip-thumbnail">
        <div className="clip-thumbnail-overlay">
          <button className="w-10 h-10 bg-[#d4af37] text-[#0a0a0b] rounded-full flex items-center justify-center">
            <Play className="w-5 h-5" />
          </button>
        </div>
        <div className="absolute top-2 right-2 bg-black/60 text-white text-[10px] px-2 py-1 rounded">
          {clip.start_time.toFixed(1)}s
        </div>
        <div className="absolute bottom-2 right-2 bg-black/60 text-white text-[10px] px-2 py-1 rounded">
          {clip.end_time.toFixed(1)}s
        </div>
      </div>
      <div className="clip-body">
        <div className="flex justify-between items-start mb-1">
          <h3 className="clip-title">
            {clip.transcript_text ? clip.transcript_text.slice(0, 60) : `Clip #${clip.id}`}
          </h3>
          <StatusBadge status={clip.status} size="sm" />
        </div>

        {/* Score */}
        {clip.score_reasons && (
          <div className="mb-3">
            <div className="score-chip mb-2">
              <span className={`score-value ${scoreColor}`}>
                {clip.score}
              </span>
              <span className="score-label">{scoreLabel}</span>
            </div>
            <div className="score-reasons">
              {clip.score_reasons.split(";").map((r, i) => (
                <div key={i} className="score-reason">
                  {r.trim()}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Transcript preview */}
        {clip.transcript_text && (
          <div className="mb-3">
            <p className="text-caption text-muted mb-1">Transcript</p>
            <p className="text-sm text-text line-clamp-2 leading-tight">
              {clip.transcript_text}
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="clip-actions">
          <button
            onClick={handleRender}
            disabled={isRendering || clip.status === "READY"}
            className="btn-primary flex-1"
          >
            {isRendering ? (
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 border-2 border-current border-t-transparent rounded-full animate-spin" />
                <span>Rendering</span>
              </div>
            ) : clip.status === "READY" ? (
              "Rendered"
            ) : (
              <>
                <Play className="w-4 h-4 mr-2" /> Render
              </>
            )}
          </button>
          <button
            onClick={() => setShowSEO(!showSEO)}
            disabled={!clip.transcript_text}
            className="btn-secondary flex-1"
          >
            {showSEO ? "Hide SEO" : "SEO"}
          </button>
          <button
            onClick={handleDelete}
            className="btn-danger btn-sm"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>

        {/* SEO Panel */}
        {showSEO && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-3 pt-3 border-t border-border/50 bg-surface/50 rounded-lg p-3"
          >
            <h4 className="text-caption font-medium text-text mb-2">SEO</h4>
            {clip.seo_title && (
              <div className="mb-2">
                <label className="text-caption text-muted block mb-1">Title</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={clip.seo_title}
                    readOnly
                    className="input text-sm bg-surface"
                  />
                  <button
                    onClick={() => navigator.clipboard.writeText(clip.seo_title || "")}
                    className="copy-btn text-xs px-2"
                  >
                    Copy
                  </button>
                </div>
              </div>
            )}
            {clip.seo_hashtags && (
              <div className="mb-2">
                <label className="text-caption text-muted block mb-1">Hashtags</label>
                <p className="text-sm text-[#d4af37] break-all">{clip.seo_hashtags}</p>
                <button
                  onClick={() => navigator.clipboard.writeText(clip.seo_hashtags || "")}
                  className="copy-btn text-xs mt-1"
                >
                  Copy
                </button>
              </div>
            )}
            {clip.seo_description && (
              <div>
                <label className="text-caption text-muted block mb-1">Description</label>
                <p className="text-sm text-text line-clamp-2">{clip.seo_description}</p>
              </div>
            )}
          </motion.div>
        )}
      </div>
    </motion.div>
  );
}
