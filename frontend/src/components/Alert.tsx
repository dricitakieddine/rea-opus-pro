import { motion } from "framer-motion";

type AlertProps = {
  type?: "error" | "info";
  title: string;
  message?: string;
  onClose?: () => void;
};

export function Alert({ type = "error", title, message, onClose }: AlertProps) {
  const variants = {
    error: { bg: "bg-error/10", border: "border-error/20", text: "text-error", icon: "⚠" },
    info: { bg: "bg-info/10", border: "border-info/20", text: "text-info", icon: "ℹ" },
  };
  const v = variants[type];

  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className={`alert alert-${type} ${v.bg} ${v.border}`}
    >
      <span className="alert-icon">{v.icon}</span>
      <div className="flex-1">
        <p className="text-sm font-medium {v.text}">{title}</p>
        {message && <p className="text-xs text-muted mt-0.5">{message}</p>}
      </div>
      {onClose && (
        <button
          onClick={onClose}
          className="text-xs opacity-50 hover:opacity-100 transition-opacity"
        >
          ✕
        </button>
      )}
    </motion.div>
  );
}
