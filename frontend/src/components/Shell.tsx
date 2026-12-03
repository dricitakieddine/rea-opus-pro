import { useLocation, useNavigate } from "react-router-dom";
import { Scissors, LayoutDashboard, LayoutList, Settings, ChevronLeft } from "lucide-react";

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
    <div className="shell">
      <header className="shell-header">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate("/")}
            className="flex items-center gap-2 p-2 rounded-md hover:bg-surface-elev transition-colors"
          >
            <Scissors className="w-5 h-5 text-accent" />
            <span className="font-bold text-text text-sm tracking-tight">REA-OPUS PRO</span>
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
    </div>
  );
}