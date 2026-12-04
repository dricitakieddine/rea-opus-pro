import { useLocation, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  LayoutList,
  Settings,
  ChevronLeft,
} from "lucide-react";
import { motion } from "framer-motion";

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

  const handleBack = () => {
    navigate(-1);
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.3 }}
      className="shell"
    >
      <header className="shell-header">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate("/")}
            className="flex items-center gap-2 p-2 rounded-md hover:bg-surface-elev transition-colors"
          >
            <div className="w-5 h-5">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 32 32"
                fill="none"
              >
                <rect
                  x="6"
                  y="6"
                  width="20"
                  height="20"
                  rx="4"
                  stroke="#d4af37"
                  strokeWidth="2"
                  fill="none"
                />
                <path
                  d="M10 10 L22 22"
                  stroke="#d4af37"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
                <path
                  d="M14 14 L20 16 L14 18 Z"
                  fill="#d4af37"
                />
              </svg>
            </div>
            <span className="font-bold text-text text-sm tracking-tight">
              Reelize
            </span>
          </button>
          {showBack && (
            <button
              onClick={handleBack}
              className="btn-ghost btn-sm hidden md:flex items-center gap-2 px-3 py-2"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>{backLabel}</span>
            </button>
          )}
        </div>
        <nav className="shell-nav hidden md:flex items-center gap-0.5">
          <button
            onClick={() => navigate("/")}
            className={`nav-item ${isDashboard ? "active" : ""}`}
          >
            <LayoutDashboard className="w-4 h-4" />
            <span>Home</span>
          </button>
          <button
            onClick={() => navigate("/projects")}
            className={`nav-item ${isProjects ? "active" : ""}`}
          >
            <LayoutList className="w-4 h-4" />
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

      <main className="shell-main">{children}</main>
    </motion.div>
  );
}
