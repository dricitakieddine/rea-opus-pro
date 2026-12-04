import { type ProjectStatus } from "@/types";
import { motion } from "framer-motion";

type ProcessingStagesProps = {
  status: ProjectStatus;
  errorMessage: string | null;
};

const STAGE_ORDER: ProjectStatus[] = [
  "QUEUED",
  "DOWNLOADING",
  "EXTRACTING",
  "TRANSCRIBING",
  "ANALYZING",
  "DETECTING_CLIPS",
  "RANKING",
  "GENERATING",
  "READY",
  "COMPLETE",
];

const STAGE_LABELS: Record<ProjectStatus, string> = {
  QUEUED: "Queued",
  DOWNLOADING: "Downloading",
  EXTRACTING: "Extracting metadata",
  TRANSCRIBING: "Transcribing audio",
  ANALYZING: "Analyzing scenes",
  DETECTING_CLIPS: "Detecting highlights",
  RANKING: "Ranking clips",
  GENERATING: "Preparing results",
  READY: "Ready",
  COMPLETE: "Complete",
  CANCELLED: "Cancelled",
  ERROR: "Error",
};

const STAGE_DESCRIPTIONS: Record<ProjectStatus, string> = {
  QUEUED: "Your project is waiting to be processed.",
  DOWNLOADING: "Downloading video from URL.",
  EXTRACTING: "Reading video duration, resolution, and codec information.",
  TRANSCRIBING: "Converting speech to text with local Whisper model.",
  ANALYZING: "Detecting scene changes and segment boundaries.",
  DETECTING_CLIPS: "Identifying high-engagement candidate clips.",
  RANKING: "Scoring and ranking clips by quality signals.",
  GENERATING: "Preparing clip results for review.",
  READY: "Your project is ready to review.",
  COMPLETE: "Your project is complete.",
  CANCELLED: "Processing was cancelled.",
  ERROR: "Processing failed.",
};

export function ProcessingStages({ status, errorMessage }: ProcessingStagesProps) {
  const currentIndex = STAGE_ORDER.indexOf(status);
  const hasError = status === "ERROR";
  const isCancelled = status === "CANCELLED";
  const isComplete = status === "COMPLETE";

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="surface rounded-xl border border-border overflow-hidden"
    >
      <div className="p-4 border-b border-border/50">
        <h3 className="text-heading mb-2">Processing</h3>
        <p className="text-caption">
          {errorMessage ? `Error: ${errorMessage}` : STAGE_DESCRIPTIONS[status] || "Processing your video"}
        </p>
      </div>
      <div className="stage-list p-4">
        {STAGE_ORDER.map((stage) => {
          const isDone = currentIndex > STAGE_ORDER.indexOf(stage);
          const isActive = STAGE_ORDER.indexOf(stage) === currentIndex;

          return (
            <motion.div
              key={stage}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: STAGE_ORDER.indexOf(stage) * 0.05 }}
              className="stage-item"
            >
              <div className={`stage-dot ${isDone ? "done" : isActive ? "active" : "pending"}`}>
                {isDone ? "✓" : isActive ? "●" : "○"}
              </div>
              <span className={`stage-label ${isDone ? "done" : isActive ? "active" : "pending"}`}>
                {STAGE_LABELS[stage]}
              </span>
            </motion.div>
          );
        })}
      </div>
      {hasError && errorMessage && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-4 bg-error/10 border border-error/20 rounded-lg"
        >
          <div className="flex items-start gap-2">
            <span className="text-error">⚠</span>
            <div>
              <p className="text-sm text-error font-medium mb-1">Processing failed</p>
              <p className="text-xs text-muted">{errorMessage}</p>
            </div>
          </div>
        </motion.div>
      )}
      {isCancelled && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-4 bg-warning/10 border border-warning/20 rounded-lg"
        >
          <div className="flex items-start gap-2">
            <span className="text-warning">⚠</span>
            <div>
              <p className="text-sm text-warning font-medium mb-1">Processing cancelled</p>
              <p className="text-xs text-muted">You can restart analysis at any time.</p>
            </div>
          </div>
        </motion.div>
      )}
      {isComplete && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-4 bg-success/10 border border-success/20 rounded-lg"
        >
          <div className="flex items-start gap-2">
            <span className="text-success">✓</span>
            <div>
              <p className="text-sm text-success font-medium mb-1">Processing complete</p>
              <p className="text-xs text-muted">Your clips are ready to review.</p>
            </div>
          </div>
        </motion.div>
      )}
    </motion.div>
  );
}
