import { useEffect, useRef, useState } from "react";
import { Check, UserRound, X } from "lucide-react";

const STORAGE_KEY = "avyra.local.profile.name";

export function readProfileName(): string {
  try { return localStorage.getItem(STORAGE_KEY)?.trim().slice(0, 80) || ""; }
  catch { return ""; }
}

export function ProfileDialog({ name, onClose, onSave }: { name: string; onClose: () => void; onSave: (name: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(name);
  const [error, setError] = useState("");
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => { if (element?.open) element.close(); };
  }, []);

  function save(event: React.FormEvent) {
    event.preventDefault();
    const value = draft.trim();
    if (!value) { setError("Isi nama yang mau ditampilkan."); return; }
    try {
      localStorage.setItem(STORAGE_KEY, value);
      onSave(value);
      onClose();
    } catch {
      setError("Nama belum bisa disimpan di browser ini. Periksa pengaturan penyimpanan browser.");
    }
  }

  return <dialog ref={dialog} className="research-dialog local-profile-dialog" aria-labelledby="profile-title" onCancel={event => { event.preventDefault(); onClose(); }}>
    <button type="button" className="dialog-close" aria-label="Tutup" onClick={onClose}><X size={18}/></button>
    <div className="local-profile-heading"><span className="profile-avatar"><UserRound size={19}/></span><div><span>WORKSPACE LOKAL</span><h2 id="profile-title">Profil lu</h2></div></div>
    <p>Atur nama yang tampil di sidebar. Profil ini tersimpan di browser ini dan belum terhubung ke akun online.</p>
    <form onSubmit={save}>
      <label htmlFor="profile-name">Nama tampilan</label>
      <input id="profile-name" autoFocus value={draft} onChange={event => { setDraft(event.target.value); setError(""); }} placeholder="Masukkan nama lu" maxLength={80} required />
      {error && <p role="alert">{error}</p>}
      <div className="dialog-controls"><button type="button" onClick={onClose}>Batal</button><button className="confirm" type="submit" disabled={!draft.trim()}><Check size={16}/> Simpan</button></div>
    </form>
  </dialog>;
}
