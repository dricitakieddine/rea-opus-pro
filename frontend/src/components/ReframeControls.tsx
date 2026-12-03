import { type Clip } from "@/types";
import { clipApi } from "@/services/api";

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
    <div className="surface rounded-xl border border-border overflow-hidden">
      <div className="p-4 border-b border-border/50">
        <h3 className="text-heading mb-3">Reframe</h3>
      </div>
      <div className="p-4 space-y-4">
        {/* Aspect ratio */}
        <div>
          <label className="field-label">Aspect ratio</label>
          <div className="ratio-toggle">
            {["9:16", "1:1", "16:9"].map((ratio) => (
              <button
                key={ratio}
                onClick={() => handleAspectRatio(ratio)}
                className={`ratio-btn ${
                  clip.aspect_ratio === ratio ? "active" : ""
                }`}
              >
                {ratio}
              </button>
            ))}
          </div>
        </div>

        {/* Reframe mode */}
        <div>
          <label className="field-label">Reframe mode</label>
          <div className="space-y-2">
            <button
              onClick={handleReframeToggle}
              className={`reframe-option ${
                clip.reframe_enabled ? "active" : ""
              }`}
            >
              <input
                type="radio"
                checked={clip.reframe_enabled}
                onChange={handleReframeToggle}
                className="accent-accent"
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
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}