import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";

type Entry = {title:string; at:string; projectId:string};
const key = () => "avyra.citation.history." + (sessionStorage.getItem("avyra.account.id") || "local");
function read():Entry[] { try { const value=JSON.parse(localStorage.getItem(key())||"[]"); return Array.isArray(value)?value:[]; } catch { return []; } }
export function recordCitation(projectId:string, title:string) {
  try { localStorage.setItem(key(),JSON.stringify([{projectId,title,at:new Date().toISOString()},...read()].slice(0,100))); } catch { /* Browser storage may be unavailable. */ }
}
export function CitationHistory({onClose}:{onClose:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null);
  const [entries]=useState(read);
  useEffect(()=>{const node=dialog.current;node?.showModal();return ()=>{if(node?.open)node.close();};},[]);
  return <dialog ref={dialog} className="research-dialog" aria-labelledby="citation-history-title" onCancel={e=>{e.preventDefault();onClose();}}>
    <button type="button" className="dialog-close" aria-label="Tutup" onClick={onClose}><X size={18}/></button>
    <h2 id="citation-history-title">Riwayat sitasi</h2>
    <p>Riwayat percobaan unduhan di browser ini. File tersimpan di folder unduhan perangkat lu.</p>
    {entries.length?<ul className="citation-history">{entries.map((entry,i)=><li key={i}><strong>{entry.title}</strong><small>{new Date(entry.at).toLocaleString("id-ID")}</small></li>)}</ul>:<p>Belum ada unduhan sitasi yang tercatat.</p>}
  </dialog>;
}
