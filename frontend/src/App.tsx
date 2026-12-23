import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  CircleHelp,
  FileCheck2,
  FlaskConical,
  FolderOpen,
  GraduationCap,
  Lightbulb,
  LoaderCircle,
  Plus,
  RefreshCw,
  Settings2,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";

import { api } from "./lib/api";
import type { AcademicProfileSummary, ApiHealth, ResearchProject } from "./types";

function App() {
  const [health, setHealth] = useState<ApiHealth | null>(null);
  const [profile, setProfile] = useState<AcademicProfileSummary | null>(null);
  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [projectTitle, setProjectTitle] = useState("");
  const [error, setError] = useState("");
  const [activeNav, setActiveNav] = useState("overview");

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [healthData, profiles, projectData] = await Promise.all([
        api.health(),
        api.profiles(),
        api.projects(),
      ]);
      setHealth(healthData);
      setProfile(
        profiles.find((item) => item.profile_id === "fisika-elektronika-instrumentasi") ??
          profiles[0] ??
          null,
      );
      setProjects(projectData);
    } catch (err) {
      setHealth(null);
      setError(err instanceof Error ? err.message : "Tidak dapat memuat AVYRA.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const activeProjects = useMemo(
    () => projects.filter((project) => project.status === "active").length,
    [projects],
  );

  async function handleCreateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (creating) return;
    setCreating(true);
    setError("");
    try {
      const created = await api.createProject(
        projectTitle,
        profile?.profile_id ?? "fisika-elektronika-instrumentasi",
      );
      setProjects((current) => [created, ...current]);
      setProjectTitle("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Project gagal dibuat.");
    } finally {
      setCreating(false);
    }
  }

  const navigation = [
    { id: "overview", label: "Overview", icon: Activity },
    { id: "research", label: "My Research", icon: FolderOpen },
    { id: "literature", label: "Literature", icon: BookOpen },
    { id: "proposal", label: "Proposal Studio", icon: FileCheck2 },
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="AVYRA home">
          <span className="brand-mark">
            <svg viewBox="0 0 120 120" role="img" aria-label="AVYRA">
              <path d="M22 91 55 25c2.2-4.5 6.8-4.5 9 0l34 66" />
              <path d="M39 72h42" className="brand-crossbar" />
              <circle cx="60" cy="51" r="5.5" />
            </svg>
          </span>
          <span>
            <strong>AVYRA</strong>
            <small>RESEARCH INTELLIGENCE</small>
          </span>
        </a>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map((item) => {
            const Icon = item.icon;
            return (
              <button
                type="button"
                key={item.id}
                className={"nav-item " + (activeNav === item.id ? "active" : "")}
                onClick={() => setActiveNav(item.id)}
              >
                <Icon size={17} strokeWidth={1.8} />
                <span>{item.label}</span>
                {item.id === "research" && projects.length > 0 ? (
                  <span className="nav-count">{projects.length}</span>
                ) : null}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-spacer" />
        <div className="profile-card">
          <div className="profile-avatar"><GraduationCap size={18} /></div>
          <div className="profile-copy">
            <strong>Unhas · Sarjana Fisika</strong>
            <span>Electronics & Instrumentation</span>
          </div>
          <span className="profile-dot" />
        </div>
        <button className="nav-item settings-button" type="button" onClick={() => setActiveNav("settings")}>
          <Settings2 size={17} />
          <span>Settings</span>
        </button>
        <div className="sidebar-footer">LOCAL WORKSPACE <span>·</span> PRIVATE BY DEFAULT</div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <ChevronRight size={14} />
            <strong>{navigation.find((item) => item.id === activeNav)?.label ?? "Settings"}</strong>
          </div>
          <div className="topbar-actions">
            <div className={"api-status " + (health ? "connected" : "disconnected")}>
              {health ? <Wifi size={14} /> : <WifiOff size={14} />}
              <span>{health ? "API Connected" : "API Offline"}</span>
            </div>
            <button className="icon-button" type="button" onClick={() => void loadWorkspace()} aria-label="Refresh workspace">
              <RefreshCw size={16} className={loading ? "spin" : ""} />
            </button>
            <div className="user-avatar">A</div>
          </div>
        </header>

        <div className="content-wrap">
          {error ? (
            <div className="error-banner" role="alert">
              <WifiOff size={17} />
              <span>{error}</span>
              <button type="button" onClick={() => void loadWorkspace()}>Retry</button>
            </div>
          ) : null}

          <section className="welcome-row">
            <div>
              <div className="eyebrow"><span className="eyebrow-dot" /> YOUR RESEARCH JOURNEY STARTS HERE</div>
              <h1>Think clearly.<br /><span>Research confidently.</span></h1>
              <p>From your first idea to a proposal you can explain, defend, and improve.</p>
            </div>
            <div className="welcome-orbit" aria-hidden="true">
              <div className="orbit orbit-one" />
              <div className="orbit orbit-two" />
              <div className="orbit-core"><Sparkles size={31} /></div>
              <span className="orbit-point point-one" />
              <span className="orbit-point point-two" />
              <span className="orbit-point point-three" />
            </div>
          </section>

          <section className="stats-grid" aria-label="Research overview">
            <div className="stat-card">
              <span className="stat-icon"><FolderOpen size={17} /></span>
              <span className="stat-label">Research projects</span>
              <strong>{loading ? "—" : projects.length}</strong>
              <small>Total saved in this workspace</small>
            </div>
            <div className="stat-card">
              <span className="stat-icon"><Activity size={17} /></span>
              <span className="stat-label">Active projects</span>
              <strong>{loading ? "—" : activeProjects}</strong>
              <small>Ready to continue</small>
            </div>
            <div className="stat-card">
              <span className="stat-icon"><ShieldCheck size={17} /></span>
              <span className="stat-label">Academic profile</span>
              <strong className="stat-profile">{profile ? profile.profile_version : "—"}</strong>
              <small>{profile?.formal_program_name ?? "Loading profile"}</small>
            </div>
          </section>

          <section className="workspace-grid">
            <div className="panel projects-panel">
              <div className="panel-heading">
                <div>
                  <div className="section-kicker">YOUR WORKSPACE</div>
                  <h2>{activeNav === "research" ? "My research projects" : "Continue your research"}</h2>
                  <p>Every project keeps its decisions, sources, drafts, and revisions in one place.</p>
                </div>
                <span className="panel-icon"><FolderOpen size={19} /></span>
              </div>

              <form className="create-project-form" onSubmit={handleCreateProject}>
                <label htmlFor="project-title">Start a new research project</label>
                <div className="input-row">
                  <input
                    id="project-title"
                    value={projectTitle}
                    onChange={(event) => setProjectTitle(event.target.value)}
                    placeholder="Give your project a name (optional)"
                    maxLength={160}
                  />
                  <button type="submit" className="primary-button" disabled={creating}>
                    {creating ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />}
                    <span>{creating ? "Creating" : "New project"}</span>
                  </button>
                </div>
                <div className="form-hint">No research title yet? That's completely fine. Start with “Riset Baru”.</div>
              </form>

              <div className="project-list-heading">
                <strong>Recent projects</strong>
                <span>{projects.length} saved</span>
              </div>

              {loading ? (
                <div className="empty-state"><LoaderCircle className="spin" size={22} /><span>Loading your workspace…</span></div>
              ) : projects.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon"><Lightbulb size={22} /></div>
                  <strong>Your first research project starts here</strong>
                  <span>Create a project even if you don't have a title yet.</span>
                </div>
              ) : (
                <div className="project-list">
                  {projects.map((project) => (
                    <article className="project-row" key={project.id}>
                      <div className="project-type-icon"><FlaskConical size={18} /></div>
                      <div className="project-info">
                        <strong>{project.title}</strong>
                        <span>{project.academic_profile_id} · {project.current_stage.replaceAll("_", " ")}</span>
                      </div>
                      <span className="stage-pill">{project.status}</span>
                      <ArrowUpRight size={16} className="project-arrow" />
                    </article>
                  ))}
                </div>
              )}
            </div>

            <aside className="right-column">
              <div className="panel profile-panel">
                <div className="section-kicker">ACTIVE ACADEMIC PROFILE</div>
                <div className="profile-heading">
                  <div className="faculty-icon"><GraduationCap size={20} /></div>
                  <div>
                    <h3>{profile?.display_name ?? "Loading academic profile"}</h3>
                    <span>{profile?.institution ?? "Universitas Hasanuddin"}</span>
                  </div>
                </div>
                <div className="profile-detail">
                  <span>Program</span>
                  <strong>{profile?.formal_program_name ?? "Program Studi Sarjana Fisika"}</strong>
                </div>
                <div className="profile-detail">
                  <span>Faculty</span>
                  <strong>{profile?.faculty ?? "FMIPA"}</strong>
                </div>
                <div className="profile-status-row">
                  <span className="status-indicator" />
                  <span>{profile?.profile_status ?? "draft profile"}</span>
                </div>
              </div>

              <div className="panel journey-panel">
                <div className="section-kicker">THE AVYRA METHOD</div>
                <h3>A guided research journey</h3>
                <div className="journey-step"><span>01</span><div><strong>Discover</strong><small>Find your research direction</small></div><CheckCircle2 size={16} /></div>
                <div className="journey-step"><span>02</span><div><strong>Validate</strong><small>Build a defensible topic</small></div><CircleHelp size={16} /></div>
                <div className="journey-step"><span>03</span><div><strong>Design</strong><small>Plan your methodology</small></div><CircleHelp size={16} /></div>
                <div className="journey-step"><span>04</span><div><strong>Write & review</strong><small>Draft, critique, and revise</small></div><CircleHelp size={16} /></div>
              </div>

              <div className="local-note">
                <ShieldCheck size={16} />
                <span>Your workspace runs locally. Your project data stays on this device unless you explicitly enable an external AI provider.</span>
              </div>
            </aside>
          </section>

          <footer className="page-footer">
            <span>AVYRA <b>·</b> AUTONOMOUS RESEARCH INTELLIGENCE</span>
            <span>LOCAL DEVELOPMENT BUILD <b>·</b> v0.1.0</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
