import { useState } from "react";
import { Monitor, Cpu, Database } from "lucide-react";
import { Shell } from "@/components/Shell";
import { motion } from "framer-motion";

export function SettingsPage() {
  const [whisperModel, setWhisperModel] = useState("small");
  const [whisperDevice, setWhisperDevice] = useState("cpu");

  return (
    <Shell>
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="max-w-2xl"
      >
        <div className="mb-8">
          <h1 className="text-display">Settings</h1>
          <p className="text-muted">Configure Reelize</p>
        </div>

        {/* Transcription Settings */}
        <div className="surface rounded-xl border border-border overflow-hidden mb-6">
          <div className="p-4 border-b border-border/50 flex items-center gap-3">
            <Cpu className="w-5 h-5 text-[#d4af37]" />
            <h2 className="text-heading">Transcription</h2>
          </div>
          <div className="p-4 space-y-4">
            <div>
              <label className="field-label">Whisper model size</label>
              <select
                value={whisperModel}
                onChange={(e) => setWhisperModel(e.target.value)}
                className="input"
              >
                <option value="tiny">tiny (fastest, least accurate)</option>
                <option value="base">base (balanced)</option>
                <option value="small">small (slower, more accurate)</option>
                <option value="medium">medium (slow, high accuracy)</option>
              </select>
              <p className="field-hint">
                Larger models are more accurate but require more memory and processing time.
              </p>
            </div>
            <div>
              <label className="field-label">Device</label>
              <select
                value={whisperDevice}
                onChange={(e) => setWhisperDevice(e.target.value)}
                className="input"
              >
                <option value="cpu">CPU</option>
                <option value="cuda">CUDA (GPU)</option>
              </select>
              <p className="field-hint">
                CUDA requires an NVIDIA GPU with proper drivers installed.
              </p>
            </div>
          </div>
        </div>

        {/* Storage */}
        <div className="surface rounded-xl border border-border overflow-hidden mb-6">
          <div className="p-4 border-b border-border/50 flex items-center gap-3">
            <Database className="w-5 h-5 text-[#d4af37]" />
            <h2 className="text-heading">Storage</h2>
          </div>
          <div className="p-4 space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm text-text">Uploads directory</span>
              <span className="text-xs text-muted">./data/uploads</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-text">Clips output</span>
              <span className="text-xs text-muted">./data/clips</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-text">Database</span>
              <span className="text-xs text-muted">./data/storage/app.db (SQLite)</span>
            </div>
          </div>
        </div>

        {/* About */}
        <div className="surface rounded-xl border border-border overflow-hidden">
          <div className="p-4 border-b border-border/50 flex items-center gap-3">
            <Monitor className="w-5 h-5 text-[#d4af37]" />
            <h2 className="text-heading">About</h2>
          </div>
          <div className="p-4 space-y-3">
            <div className="flex justify-between">
              <span className="text-sm text-text">Application</span>
              <span className="text-sm text-muted">Reelize</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Version</span>
              <span className="text-sm text-muted">1.1.0</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Backend</span>
              <span className="text-sm text-muted">FastAPI (Python)</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Frontend</span>
              <span className="text-sm text-muted">React + TypeScript</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Transcription</span>
              <span className="text-sm text-muted">faster-whisper (local)</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Video processing</span>
              <span className="text-sm text-muted">FFmpeg + OpenCV</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Scene detection</span>
              <span className="text-sm text-muted">PySceneDetect</span>
            </div>
            <div className="flex justify-between">
              <span className="text-sm text-text">Face tracking</span>
              <span className="text-sm text-muted">MediaPipe</span>
            </div>
          </div>
        </div>
      </motion.div>
    </Shell>
  );
}
