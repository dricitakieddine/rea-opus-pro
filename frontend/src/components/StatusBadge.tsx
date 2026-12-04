import { type ProjectStatus, type ClipStatus } from "@/types";

type StatusBadgeProps = {
  status: ProjectStatus | ClipStatus;
  size?: "sm" | "md";
};

export function StatusBadge({ status, size = "md" }: StatusBadgeProps) {
  const variants: Record<string, string> = {
    QUEUED: "badge-queued",
    DOWNLOADING: "badge-processing",
    EXTRACTING: "badge-processing",
    TRANSCRIBING: "badge-processing",
    ANALYZING: "badge-processing",
    DETECTING_CLIPS: "badge-processing",
    RANKING: "badge-processing",
    GENERATING: "badge-processing",
    READY: "badge-ready",
    COMPLETE: "badge-ready",
    CANCELLED: "badge-cancelled",
    ERROR: "badge-error",
    PENDING: "badge-queued",
  };

  const labelMap: Record<string, string> = {
    QUEUED: "Queued",
    DOWNLOADING: "Downloading",
    EXTRACTING: "Extracting",
    TRANSCRIBING: "Transcribing",
    ANALYZING: "Analyzing",
    DETECTING_CLIPS: "Detecting clips",
    RANKING: "Ranking",
    GENERATING: "Generating",
    READY: "Ready",
    COMPLETE: "Complete",
    CANCELLED: "Cancelled",
    ERROR: "Error",
    PENDING: "Pending",
  };

  return (
    <span className={`badge ${variants[status] || "badge-queued"} ${size === "sm" ? "text-xs px-2 py-1" : "text-sm px-3 py-1.5"}`}>
      {labelMap[status] || status}
    </span>
  );
}
