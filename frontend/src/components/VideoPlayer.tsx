import React from "react";
import { type Clip } from "@/types";
import { Play, Pause, Volume2, VolumeX, Maximize, Minimize } from "lucide-react";
import { motion } from "framer-motion";

type VideoPlayerProps = {
  clip?: Clip;
  sourcePath?: string;
  aspectRatio?: "9:16" | "1:1" | "16:9";
  onTimeUpdate?: (time: number) => void;
};

export function VideoPlayer({ clip, sourcePath, aspectRatio = "16:9", onTimeUpdate }: VideoPlayerProps) {
  const videoRef = React.useRef<HTMLVideoElement>(null);
  const [isPlaying, setIsPlaying] = React.useState(false);
  const [currentTime, setCurrentTime] = React.useState(0);
  const [duration, setDuration] = React.useState(0);
  const [isMuted, setIsMuted] = React.useState(false);
  const [isFullscreen, setIsFullscreen] = React.useState(false);
  const [showControls, setShowControls] = React.useState(true);

  const src =
    sourcePath ||
    (clip?.rendered_path ? `http://127.0.0.1:8000/clips/${clip.rendered_path.split("/").pop()}` : "");

  React.useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const handleTimeUpdate = () => {
      setCurrentTime(video.currentTime);
      onTimeUpdate?.(video.currentTime);
    };

    const handleDurationChange = () => {
      setDuration(video.duration);
    };

    const handleEnded = () => {
      setIsPlaying(false);
    };

    const handleMouseMove = () => {
      setShowControls(true);
    };

    video.addEventListener("timeupdate", handleTimeUpdate);
    video.addEventListener("loadedmetadata", handleDurationChange);
    video.addEventListener("ended", handleEnded);
    video.addEventListener("mousemove", handleMouseMove);

    return () => {
      video.removeEventListener("timeupdate", handleTimeUpdate);
      video.removeEventListener("loadedmetadata", handleDurationChange);
      video.removeEventListener("ended", handleEnded);
      video.removeEventListener("mousemove", handleMouseMove);
    };
  }, [onTimeUpdate]);

  const togglePlay = () => {
    const video = videoRef.current;
    if (video) {
      if (video.paused) video.play();
      else video.pause();
      setIsPlaying(!video.paused);
    }
  };

  const toggleMute = () => {
    const video = videoRef.current;
    if (video) {
      video.muted = !video.muted;
      setIsMuted(video.muted);
    }
  };

  const seekTo = (time: number) => {
    const video = videoRef.current;
    if (video) {
      video.currentTime = time;
      setCurrentTime(time);
    }
  };

  const toggleFullscreen = () => {
    const video = videoRef.current;
    if (!video) return;
    if (!isFullscreen) {
      video.requestFullscreen?.();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen?.();
      setIsFullscreen(false);
    }
  };

  if (!src) {
    return (
      <div className="video-preview">
        <div className="flex flex-col items-center justify-center h-full text-muted">
          <motion.div
            animate={{ scale: [1, 1.05, 1] }}
            transition={{ repeat: Infinity, duration: 2 }}
            className="w-12 h-12 text-border mb-3"
          />
          <p>No video available</p>
        </div>
      </div>
    );
  }

  const ratioClass =
    aspectRatio === "9:16" ? "ratio-9-16" : aspectRatio === "1:1" ? "ratio-1-1" : "ratio-16-9";

  return (
    <motion.div
      whileHover={{}}
      className={`video-preview ${ratioClass}`}
      onMouseEnter={() => setShowControls(true)}
    >
      <div className="relative w-full h-full bg-black">
        <video
          ref={videoRef}
          src={src}
          className="w-full h-full object-contain"
          muted={isMuted}
        />
        {!isPlaying && (
          <button
            onClick={togglePlay}
            className="absolute inset-0 flex items-center justify-center bg-black/50 hover:bg-black/60 transition-colors"
          >
            <Play className="w-12 h-12 text-white" />
          </button>
        )}
        {showControls && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="video-controls"
          >
            <button onClick={togglePlay} className="video-control-btn">
              {isPlaying ? (
                <Pause className="w-5 h-5" />
              ) : (
                <Play className="w-5 h-5" />
              )}
            </button>
            <button onClick={toggleMute} className="video-control-btn">
              {isMuted ? <VolumeX className="w-5 h-5" /> : <Volume2 className="w-5 h-5" />}
            </button>
            <div className="flex-1">
              <input
                type="range"
                min="0"
                max={duration}
                step={0.1}
                value={currentTime}
                onChange={(e) => seekTo(parseFloat(e.target.value))}
                className="w-full accent-[#d4af37] cursor-pointer"
              />
            </div>
            <div className="text-xs text-gray-300 font-variant-numeric">
              {Math.floor(currentTime / 60)}:{String(Math.floor(currentTime % 60)).padStart(2, "0")} /
              {Math.floor(duration / 60)}:{String(Math.floor(duration % 60)).padStart(2, "0")}
            </div>
            <button onClick={toggleFullscreen} className="video-control-btn">
              {isFullscreen ? <Minimize className="w-5 h-5" /> : <Maximize className="w-5 h-5" />}
            </button>
          </motion.div>
        )}
        {clip && (
          <div className="absolute bottom-2 left-2 bg-black/60 text-white text-[10px] px-2 py-1 rounded">
            {clip.start_time.toFixed(1)}s → {clip.end_time.toFixed(1)}s
          </div>
        )}
      </div>
    </motion.div>
  );
}
