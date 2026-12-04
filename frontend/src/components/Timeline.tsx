import React from "react";
import { motion } from "framer-motion";

type TimelineProps = {
  startTime: number;
  endTime: number;
  duration: number;
  currentTime: number;
  onStartChange: (time: number) => void;
  onEndChange: (time: number) => void;
  onSeek: (time: number) => void;
};

export function Timeline({
  startTime,
  endTime,
  duration,
  currentTime,
  onStartChange,
  onEndChange,
  onSeek,
}: TimelineProps) {
  const trackRef = React.useRef<HTMLDivElement>(null);
  const [dragging, setDragging] = React.useState<"start" | "end" | "seek" | null>(null);

  const getPositionX = (e: MouseEvent | TouchEvent) => {
    const track = trackRef.current;
    if (!track) return 0;
    const rect = track.getBoundingClientRect();
    const clientX = "touches" in e ? e.touches[0].clientX : e.clientX;
    let x = (clientX - rect.left) / rect.width;
    x = Math.max(0, Math.min(1, x));
    return x;
  };

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${String(s).padStart(2, "0")}`;
  };

  const handleMouseDown = (e: React.MouseEvent, type: "start" | "end" | "seek") => {
    e.preventDefault();
    setDragging(type);
  };

  const handleMouseMove = (e: MouseEvent | TouchEvent) => {
    if (!dragging) return;
    const x = getPositionX(e);
    const time = x * duration;
    if (dragging === "start") {
      onStartChange(Math.min(time, endTime - 1));
    } else if (dragging === "end") {
      onEndChange(Math.max(time, startTime + 1));
    } else if (dragging === "seek") {
      onSeek(time);
    }
  };

  const handleTouchMove = (e: TouchEvent) => {
    handleMouseMove(e);
  };

  const handleMouseUp = () => {
    setDragging(null);
  };

  const handleTouchEnd = () => {
    setDragging(null);
  };

  React.useEffect(() => {
    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseup", handleMouseUp);
    window.addEventListener("touchmove", handleTouchMove, { passive: false });
    window.addEventListener("touchend", handleTouchEnd);
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
      window.removeEventListener("touchmove", handleTouchMove);
      window.removeEventListener("touchend", handleTouchEnd);
    };
  }, [dragging, duration, onStartChange, onEndChange, onSeek]);

  const startPos = (startTime / duration) * 100;
  const endPos = (endTime / duration) * 100;
  const playheadPos = (currentTime / duration) * 100;
  const rangeWidth = endPos - startPos;

  return (
    <motion.div
      whileHover={{ borderColor: "var(--border-hover)" }}
      className="timeline"
    >
      <span className="timeline-time">{formatTime(startTime)}</span>
      <div
        ref={trackRef}
        className="timeline-track"
        onMouseDown={(e) => handleMouseDown(e, "seek")}
      >
        <div
          className="timeline-range"
          style={{ left: `${startPos}%`, width: `${rangeWidth}%` }}
        />
        <motion.div
          className="timeline-handle"
          style={{ left: `${startPos}%` }}
          onMouseDown={(e) => handleMouseDown(e, "start")}
          whileHover={{ scale: 1.2 }}
        />
        <motion.div
          className="timeline-handle"
          style={{ left: `${endPos}%` }}
          onMouseDown={(e) => handleMouseDown(e, "end")}
          whileHover={{ scale: 1.2 }}
        />
        <motion.div
          className="timeline-handle"
          style={{
            left: `${playheadPos}%`,
            width: 8,
            height: 8,
            background: "var(--text)",
            border: "none",
          }}
        />
      </div>
      <span className="timeline-time">{formatTime(endTime)}</span>
    </motion.div>
  );
}
