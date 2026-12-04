import React from "react";
import { motion } from "framer-motion";

type EmptyStateProps = {
  icon: React.ReactNode;
  title: string;
  subtitle: string;
  actionLabel?: string;
  onAction?: () => void;
  showAction?: boolean;
};

export function EmptyState({
  icon,
  title,
  subtitle,
  actionLabel,
  onAction,
  showAction = true,
}: EmptyStateProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="empty-state"
    >
      <motion.div
        initial={{ scale: 0.8 }}
        animate={{ scale: 1 }}
        transition={{ type: "spring", damping: 15, stiffness: 200 }}
        className="empty-icon"
      >
        {icon}
      </motion.div>
      <h2 className="empty-title">{title}</h2>
      <p className="empty-subtitle">{subtitle}</p>
      {showAction && actionLabel && onAction && (
        <button
          onClick={onAction}
          className="btn-primary"
        >
          {actionLabel}
        </button>
      )}
    </motion.div>
  );
}
