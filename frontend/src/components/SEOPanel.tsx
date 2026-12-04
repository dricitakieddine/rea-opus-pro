import React from "react";
import { type Clip } from "@/types";
import { Copy, RefreshCw } from "lucide-react";
import { seoApi } from "@/services/api";
import { motion } from "framer-motion";

type SEOPanelProps = {
  clip: Clip;
  onUpdate: () => void;
};

export function SEOPanel({ clip, onUpdate }: SEOPanelProps) {
  const [isGenerating, setIsGenerating] = React.useState(false);
  const [editing, setEditing] = React.useState(false);
  const [title, setTitle] = React.useState(clip.seo_title || "");
  const [description, setDescription] = React.useState(clip.seo_description || "");
  const [hashtags, setHashtags] = React.useState(clip.seo_hashtags || "");

  const handleGenerate = async () => {
    setIsGenerating(true);
    try {
      await seoApi.generate(clip.id);
      onUpdate();
    } catch (err) {
      alert(`SEO generation failed: ${(err as Error).message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSave = async () => {
    try {
      await fetch(`/api/clips/${clip.id}/`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seo_title: title,
          seo_description: description,
          seo_hashtags: hashtags,
        }),
      });
      onUpdate();
      setEditing(false);
    } catch (err) {
      alert(`Save failed: ${(err as Error).message}`);
    }
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="surface p-6 rounded-xl border border-border"
    >
      <div className="flex justify-between items-start mb-4">
        <div>
          <h3 className="font-semibold text-text">SEO & Social Metadata</h3>
          <p className="text-sm text-muted">
            Generated from clip transcript. Edit as needed.
          </p>
        </div>
        <button
          onClick={handleGenerate}
          disabled={isGenerating || !clip.transcript_text}
          className="btn-secondary"
        >
          {isGenerating ? (
            <div className="flex items-center gap-2">
              <RefreshCw className="w-4 h-4 animate-spin" />
              <span>Generating...</span>
            </div>
          ) : (
            <>
              <RefreshCw className="w-4 h-4 mr-2" /> Regenerate
            </>
          )}
        </button>
      </div>

      {!clip.transcript_text && (
        <div className="text-center py-8 text-muted">
          <p>No transcript available for this clip.</p>
        </div>
      )}

      {clip.transcript_text && (
        <div className="space-y-4">
          {/* Title */}
          <div>
            <label className="block text-xs font-medium text-muted mb-1">YouTube Shorts Title</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={editing ? title : clip.seo_title || ""}
                onChange={(e) => setTitle(e.target.value)}
                disabled={!editing}
                className="input flex-1"
              />
              {editing && (
                <button
                  onClick={handleSave}
                  className="px-4 py-2 bg-[#d4af37] text-[#0a0a0b] rounded text-sm font-medium hover:bg-[#b8860b]"
                >
                  Save
                </button>
              )}
              {!editing && clip.seo_title && (
                <button
                  onClick={() => handleCopy(clip.seo_title!)}
                  className="px-3 py-2 text-[#d4af37] hover:underline text-sm"
                >
                  <Copy className="w-4 h-4 mr-1" /> Copy
                </button>
              )}
            </div>
          </div>

          {/* Description */}
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Description</label>
            <div className="flex gap-2">
              <textarea
                value={editing ? description : clip.seo_description || ""}
                onChange={(e) => setDescription(e.target.value)}
                disabled={!editing}
                rows={3}
                className="input flex-1 resize-none"
              />
              {editing && (
                <button
                  onClick={handleSave}
                  className="px-4 py-2 bg-[#d4af37] text-[#0a0a0b] rounded text-sm font-medium hover:bg-[#b8860b]"
                >
                  Save
                </button>
              )}
              {!editing && clip.seo_description && (
                <button
                  onClick={() => handleCopy(clip.seo_description!)}
                  className="px-3 py-2 text-[#d4af37] hover:underline text-sm"
                >
                  <Copy className="w-4 h-4 mr-1" /> Copy
                </button>
              )}
            </div>
          </div>

          {/* Hashtags */}
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Hashtags</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={editing ? hashtags : clip.seo_hashtags || ""}
                onChange={(e) => setHashtags(e.target.value)}
                disabled={!editing}
                className="input flex-1"
                placeholder="#shorts #video #content"
              />
              {editing && (
                <button
                  onClick={handleSave}
                  className="px-4 py-2 bg-[#d4af37] text-[#0a0a0b] rounded text-sm font-medium hover:bg-[#b8860b]"
                >
                  Save
                </button>
              )}
              {!editing && clip.seo_hashtags && (
                <button
                  onClick={() => handleCopy(clip.seo_hashtags!)}
                  className="px-3 py-2 text-[#d4af37] hover:underline text-sm"
                >
                  <Copy className="w-4 h-4 mr-1" /> Copy
                </button>
              )}
            </div>
          </div>

          {/* Keywords */}
          {clip.seo_keywords && (
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Keywords</label>
              <p className="text-sm text-text break-all">{clip.seo_keywords}</p>
            </div>
          )}

          {/* Hook */}
          {clip.seo_hook && (
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Hook (First 3 Seconds)</label>
              <p className="text-sm text-muted italic">"{clip.seo_hook}"</p>
            </div>
          )}

          {!editing && !clip.seo_title && !clip.seo_description && (
            <p className="text-xs text-muted">
              Click "Generate SEO" to create title, description, and hashtags from the clip transcript.
            </p>
          )}
        </div>
      )}
    </motion.div>
  );
}
