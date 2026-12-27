import { useEffect, useRef, useState } from "react";
import { FolderOpen, Ellipsis, Pencil, Plus, Trash2, X } from "lucide-react";
import type { ResearchProject } from "./types";

export type ProjectAction =
  { kind: "create"; entry?: "discovery" | "literature" | "discussion" | "proposal" } | { kind: "rename" | "delete" | "manage"; row: ResearchProject };

export function ProjectList({
  projects,
  active,
  disabled,
  select,
  edit,
}: {
  projects: ResearchProject[];
  active?: string;
  disabled: boolean;
  select: (row: ResearchProject) => void;
  edit: (action: ProjectAction) => void;
}) {
  return (
    <div className="sidebar-projects">
      {projects.map((row) => (
        <div key={row.id} className={"project-row " + (row.id === active ? "current" : "")}>
          <button
            type="button"
            title={row.title}
            disabled={disabled}
            aria-current={row.id === active}
            className="project-switcher"
            onClick={() => select(row)}
          >
            <FolderOpen size={15} />
            <span>{row.title}</span>
          </button>
          <button
            className="more-project"
            type="button"
            disabled={disabled}
            aria-label={"Kelola " + row.title}
            onClick={() => edit({ kind: "manage", row })}
          >
            <Ellipsis size={17} />
          </button>
        </div>
      ))}
      <button
        type="button"
        className="new-project-button"
        onClick={() => edit({ kind: "create" })}
        disabled={disabled}
      >
        <Plus size={15} /> Riset baru
      </button>
    </div>
  );
}

export function ProjectDialog({
  action,
  projects,
  busy,
  close,
  save,
}: {
  action: ProjectAction;
  projects: ResearchProject[];
  busy: boolean;
  close: () => void;
  save: (action: ProjectAction, title: string) => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState(action);
  const [error, setError] = useState("");
  const [title, setTitle] = useState(() => {
    if (action.kind !== "create") return action.row.title;
    let name = "Riset Baru";
    for (let i = 2; projects.some((p) => p.title === name); i++) name = "Riset Baru " + i;
    return name;
  });
  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);
  useEffect(() => dialog.current?.querySelector("input")?.select(), [mode.kind]);
  const removing = mode.kind === "delete";
  return (
    <dialog
      ref={dialog}
      className="research-dialog"
      aria-labelledby="research-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <button type="button" className="dialog-close" aria-label="Tutup" disabled={busy} onClick={close}><X size={18}/></button>
      <h2 id="research-title">
        {
          { create: "Buat riset", manage: "Kelola riset", rename: "Ubah nama riset", delete: "Hapus riset?" }[
            mode.kind
          ]
        }
      </h2>
      {mode.kind !== "create" && (
        <p>
          <strong>{mode.row.title}</strong>
          <br />
          Dibuat {new Date(mode.row.created_at).toLocaleString("id-ID")} · {mode.row.id.slice(0, 6)}
        </p>
      )}
      {mode.kind === "manage" ? (
        <>
          <button onClick={() => setMode({ ...mode, kind: "rename" })}>
            <Pencil size={16} /> Ubah nama
          </button>
          <button className="remove" onClick={() => setMode({ ...mode, kind: "delete" })}>
            <Trash2 size={16} /> Hapus riset
          </button>
          <button onClick={close}>Tutup</button>
        </>
      ) : (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (busy || (!removing && !title.trim())) return;
            try {
              await save(mode, title.trim());
              close();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Perubahan gagal disimpan.");
            }
          }}
        >
          {removing ? (
            <p>
              Seluruh percakapan, profil, usulan topik, dan catatan pembimbing riset ini akan dihapus
              permanen. Tindakan ini tidak bisa dibatalkan.
            </p>
          ) : (
            <><label>
              Nama riset
              <input
                required
                maxLength={160}
                value={title}
                disabled={busy}
                onChange={(e) => setTitle(e.target.value)}
              />
            </label>{mode.kind === "create" && <label>Mulai dari
              <select value={mode.entry ?? "discovery"} onChange={e => setMode({kind:"create", entry:e.target.value as "discovery" | "literature" | "discussion" | "proposal"})}>
                <option value="discovery">Belum punya topik · Discovery</option>
                <option value="literature">Cari literatur</option>
                <option value="discussion">Diskusi ide TA</option>
                <option value="proposal">Susun proposal</option>
              </select>
            </label>}</>
          )}
          {error && <p role="alert">{error}</p>}
          <div className="dialog-controls">
            <button type="button" disabled={busy} onClick={close}>
              Batal
            </button>
            <button
              className={removing ? "remove" : "confirm"}
              disabled={busy || (!removing && !title.trim())}
            >
              {busy
                ? "Memproses…"
                : removing
                  ? "Hapus permanen"
                  : mode.kind === "create"
                    ? "Mulai riset"
                    : "Simpan"}
            </button>
          </div>
        </form>
      )}
    </dialog>
  );
}
