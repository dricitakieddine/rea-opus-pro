import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  FolderKanban,
  Settings,
  ChevronLeft,
  Menu,
  X,
} from "lucide-react";
import { motion } from "framer-motion";
import { Logo } from "./Logo";

type ShellProps = {
  children: React.ReactNode;
  showBack?: boolean;
  backLabel?: string;
};

export function Shell({ children, showBack = false, backLabel = "Back" }: ShellProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const isDashboard = location.pathname === "/";
  const isProjects = location.pathname === "/projects";
  const isSettings = location.pathname === "/settings";

  const handleBack = () => navigate(-1);
  const toggleMenu = () => setMenuOpen(!menuOpen);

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
              onClick={handleBack}
              className="btn btn-ghost btn-sm hidden md:flex items-center gap-1.5"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>{backLabel}</span>
            </button>
          )}
          {menuOpen && (
            <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
              <div className="bg-white p-6 w-full rounded-lg">
                <button
                  onClick={() => setMenuOpen(false)}
                  className="mt-4 bg-red-500 text-white px-4 py-2 rounded"
                >
                  Close
                </button>
                <div className="flex flex-col space-y-2 mt-6">
                  <button className="text-center py-2">Overview</button>
                  <button className="text-center py-2">Projects</button>
                  <button className="text-center py-2">Settings</button>
                </div>
              </div>
            </div>
          )}
          <button
            onClick={() => toggleMenu()}
            className="ml-2"
          >
            {menuOpen ? (
              <X className="w-4 h-4" />
            ) : (
              <Menu className="w-4 h-4" />
            )}
          </button>
        </div>

        <nav className="shell-nav flex flex-col md:flex-row items-center gap-1 md:gap-0.5">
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