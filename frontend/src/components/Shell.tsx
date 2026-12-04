import { useLocation, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  FolderKanban,
  Settings,
  ChevronLeft,
} from "lucide-react";
import { motion } from "framer-motion";
import { Logo } from "./Logo";

type ShellProps = {
  children: React.ReactNode;
  showBack?: boolean;
  backLabel?: string;
};

export function Shell({ children, showBack = false, backLabel = "Back" }: ShellProps) {
  const location = useLocation();
  const navigate = useNavigate();

  const isDashboard = location.pathname === "/";
  const isProjects = location.pathname === "/projects";
  const isSettings = location.pathname === "/settings";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
      className="shell"
    >
      <header className="shell-header">
        <div className="flex items-center gap-4">
          <div onClick={() => navigate("/")}>
            <Logo size={32} />
          </div>
          {showBack && (
            <button
              onClick={() => navigate(-1)}
              className="btn btn-ghost btn-sm hidden md:flex items-center gap-1.5"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>{backLabel}</span>
            </button>
          )}
        </div>
        <nav className="shell-nav flex items-center gap-1">
          <button
            onClick={() => navigate("/")}
            className={`nav-item ${isDashboard ? "active" : ""}`}
          >
            <LayoutDashboard className="w-4 h-4" />
            <span>Overview</span>
          </button>
          <button
            onClick={() => navigate("/projects")}
            className={`nav-item ${isProjects ? "active" : ""}`}
          >
            <FolderKanban className="w-4 h-4" />
            <span>Projects</span>
          </button>
          <button
            onClick={() => navigate("/settings")}
            className={`nav-item ${isSettings ? "active" : ""}`}
          >
            <Settings className="w-4 h-4" />
            <span>Settings</span>
          </button>
        </nav>
      </header>

      <motion.main
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="shell-main"
      >
        {children}
      </motion.main>
    </motion.div>
  );
}
