import { useRef, useState } from "react";
import { Upload, FileText, X, ChevronRight } from "lucide-react";
import { motion } from "framer-motion";

type UploadZoneProps = {
  projectId: number;
  onUploadComplete: () => void;
  onCancel?: () => void;
};

export function UploadZone({ projectId, onUploadComplete }: UploadZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const handleFile = async (file: File) => {
    const allowed = [".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"];
    const ext = file.name.toLowerCase().substring(file.name.lastIndexOf("."));
    if (!allowed.includes(ext)) {
      setUploadError(`Unsupported file type: ${ext}`);
      setTimeout(() => setUploadError(null), 4000);
      return;
    }

    setSelectedFile(file);
    setUploadError(null);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const xhr = new XMLHttpRequest();
      xhr.upload.addEventListener("progress", (e) => {
        if (e.lengthComputable) {
          // progress tracked but not displayed in this minimal UI
        }
      });

      xhr.addEventListener("load", () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          onUploadComplete();
        } else {
          setUploadError(`Upload failed: ${xhr.statusText}`);
        }
      });

      xhr.addEventListener("error", () => {
        setUploadError("Network error during upload");
      });

      xhr.open("POST", `/api/projects/${projectId}/upload/`);
      xhr.send(formData);
    } catch (err) {
      setUploadError(`Upload failed: ${(err as Error).message}`);
    }
  };

  const handleSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) await handleFile(file);
  };

  const handleRemoveFile = () => {
    setSelectedFile(null);
    setUploadError(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="upload-zone"
      onDragEnter={(e) => { e.preventDefault(); }}
      onDragOver={(e) => e.preventDefault()}
      onDragLeave={(e) => { e.preventDefault(); }}
      onDrop={(e) => {
        e.preventDefault();
        const files = e.dataTransfer.files;
        if (files.length > 0) {
          handleFile(files[0]);
        }
      }}
    >
      <input ref={inputRef} type="file" accept="video/*" onChange={handleSelect} className="hidden" />

      {selectedFile ? (
        <>
          <div className="upload-file">
            <div className="upload-file-info">
              <FileText className="w-5 h-5 text-[#d4af37]" />
              <div>
                <div className="upload-file-name">{selectedFile.name}</div>
                <div className="upload-file-size">
                  {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                </div>
              </div>
            </div>
            <button
              onClick={handleRemoveFile}
              className="btn-ghost btn-sm text-error"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="mt-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <button
              onClick={() => {
                inputRef.current?.click();
              }}
              className="btn-secondary btn-sm"
            >
              <FileText className="w-4 h-4 mr-2" /> Change file
            </button>
            <button
              onClick={() => onUploadComplete()}
              className="btn-primary btn-sm flex items-center gap-2"
            >
              Ready to analyze <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="upload-icon">
            <Upload className="w-full h-full" />
          </div>
          <div className="upload-title">Import your video</div>
          <div className="upload-subtitle">
            or <span className="text-[#d4af37] font-medium cursor-pointer" onClick={() => inputRef.current?.click()}>choose a file</span>
          </div>
          <div className="text-caption mt-2">MP4 · MOV · MKV · WebM</div>
          <button
            onClick={() => inputRef.current?.click()}
            className="btn-primary mt-6"
          >
            <FileText className="w-4 h-4 mr-2" /> Select file
          </button>
          {uploadError && (
            <div className="alert alert-error mt-4">
              <span className="alert-icon">⚠</span>
              <span className="text-sm">{uploadError}</span>
            </div>
          )}
        </>
      )}
    </motion.div>
  );
}
