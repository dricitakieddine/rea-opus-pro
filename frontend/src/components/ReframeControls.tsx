import { type Clip } from "@/types";
import { clipApi } from "@/services/api";
import { motion } from "framer-motion";

type ReframeControlsProps = {
  clip: Clip;
  onUpdate: () => void;
};

export function ReframeControls({ clip, onUpdate }: ReframeControlsProps) {
  const handleAspectRatio = async (ratio: string) => {
    if (!clip) return;
    try {
      await clipApi.update(clip.id, { aspect_ratio: ratio as "9:16" | "1:1" | "16:9" });
      onUpdate();
    } catch (err) {
      alert((err as Error).message || "Failed to update aspect ratio");
    }
  };

  const handleReframeToggle = async () => {
    if (!clip) return;
    try {
      await clipApi.update(clip.id, { reframe_enabled: !clip.reframe_enabled });
      onUpdate();
    } catch (err) {
      alert((err as Error).message || "Failed to update reframe setting");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="surface rounded-xl border border-border overflow-hidden"
    >
      <div className="p-4 border-b border-border/50">
        <h3 className="text-heading mb-3">Reframe</h3>
      </div>
      <div className="p-4 space-y-4">
        {/* Aspect ratio */}
        <div>
          <label className="field-label">Aspect ratio</label>
          <div className="ratio-toggle">
            {["9:16", "1:1", "16:9"].map((ratio) => (
              <motion.button
                key={ratio}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => handleAspectRatio(ratio)}
                className={`ratio-btn ${
                  clip.aspect_ratio === ratio ? "active" : ""
                }`}
              >
                {ratio}
              </motion.button>
            ))}
          </div>
        </div>

        {/* Reframe mode */}
        <div>
          <label className="field-label">Reframe mode</label>
          <div className="space-y-2">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={handleReframeToggle}
              className={`reframe-option ${
                clip.reframe_enabled ? "active" : ""
              }`}
            >
              <input
                type="radio"
                checked={clip.reframe_enabled}
                onChange={handleReframeToggle}
                className="accent-[#d4af37]"
                readOnly
              />
              <span className="text-sm text-text">
                {clip.reframe_enabled ? "Auto (face-aware)" : "Center crop"}
              </span>
              {clip.reframe_enabled ? (
                <span className="text-xs text-success">Active</span>
              ) : (
                <span className="text-xs text-muted">Inactive</span>
              )}
            </motion.button>
          </div>
        </div>
      </div>
    </motion.div>
  );
}
