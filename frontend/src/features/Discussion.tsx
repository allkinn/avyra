import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, FileUp, LoaderCircle, Send, Sparkles } from "lucide-react";
import { request } from "../lib/api";
import "./discussion.css";

const dimensions = {
  problem: "Masalah dan objek", goal: "Tujuan dan luaran", method: "Metode dan data",
  validation: "Cara menguji", feasibility: "Kelayakan"
};
type Plan = Partial<Record<keyof typeof dimensions, string>> & {
  ready?: boolean; summary?: string; keywords?: string;
};
export type Direction = { summary: string; keywords: string; version: number; at: string };
type State = {
  version: number; turns: {text:string; document:string; reply:string; at:string}[];
  plan: Plan; approvals: Direction[]; profile_changed:boolean;
};
type Props = {
  projectId:string; interest:string; onSettings:()=>void;
  onLiterature:(direction?:Direction)=>void;
};

export function Discussion({projectId, interest, onSettings, onLiterature}:Props) {
  const path = "/projects/" + encodeURIComponent(projectId) + "/discussion";
  const [state, setState] = useState<State>();
  const [message, setMessage] = useState("");
  const [documentText, setDocumentText] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState("");
  const [reload, setReload] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const busy = !!pending;

  useEffect(()=>{
    let live = true;
    request<State>(path).then(value=>{if(live){setState(value);setError("");}})
      .catch(e=>{if(live)setError(e.message);});
    return ()=>{live=false;};
  },[path,reload]);
  useEffect(()=>{
    if(box.current) box.current.scrollTop=box.current.scrollHeight;
  },[state,pending]);

  async function upload(file: File){
    if(file.size>5242880){setError("Ukuran dokumen maksimal 5 MB.");return;}
    setPending("Membaca dokumen…");setError("");
    try {
      const result=await request<{text:string}>(path+"/document?filename="+encodeURIComponent(file.name),{
        method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}
      });
      setDocumentText(result.text);
    } catch(e){setError((e as Error).message);}
    finally{setPending("");}
  }

  async function submit(approve=false){
    if(!state||busy)return;
    if(!approve&&state.version===state.approvals[state.approvals.length-1]?.version&&!state.profile_changed&&
       !window.confirm("Buka kembali diskusi? Kesepakatan lama tetap ada di riwayat. Sepakati ulang sebelum memakai arah baru di literatur dan proposal."))return;
    setPending(approve?"Menyimpan kesepakatan…":"AVYRA sedang menelaah ide dan profil lu…");setError("");
    const send=(confirmed=false)=>request<State>(path+(approve?"/approve":"/messages"),{
      method:"POST",body:JSON.stringify(approve?{version:state.version}:{
        version:state.version,text:message.trim(),document:documentText.trim(),confirm_cloud_data_transfer:confirmed
      })
    });
    try{
      let result;
      try{ result=await send(); }
      catch(e){
        if((e as {status?:number}).status!==428)throw e;
        if(!window.confirm("Kirim profil Discovery, konteks percakapan, pesan dan teks dokumen terkait ke model cloud pilihan lu?"))return;
        result=await send(true);
      }
      setState(result);setMessage("");setDocumentText("");
    }catch(e){setError((e as Error).message);}
    finally{setPending("");}
  }

  const plan=state?.plan??{};
  const latest=state?.approvals[state.approvals.length-1];
  const agreed=latest&&state?.version===latest.version&&!state.profile_changed?latest:undefined;
  const hasText=!!(message.trim()||documentText.trim());
  const warning=error&&<div className="discussion-alert" role="alert">{error}
    <button type="button" onClick={()=>setReload(x=>x+1)}>Muat ulang</button>
    <button type="button" onClick={onSettings}>AI Settings</button>
  </div>;
  if(!state)return <div className="panel">{warning||"Memuat diskusi…"}</div>;
  return <section className="discovery-layout discussion">
    <div className="chat-panel">
      <header className="chat-panel-header"><div className="chat-avatar"><Sparkles size={18}/></div>
        <div><strong>Ruang diskusi TA</strong><small>Diskusi tersimpan per riset · Menggunakan profil Discovery</small></div>
        <button className="guided-pill" onClick={onSettings}>AI Settings</button>
      </header>
      <div ref={box} className="chat-messages" role="log" aria-label="Percakapan tentang arah TA">
        <div className="chat-message"><div className="message-bubble">
          {interest&&"Dari Discovery, lu menyebut “"+interest.slice(0,130)+"”. "}
          Ada alat, sistem, atau fenomena yang pengin lu teliti? Kalau masih kosong, kita bisa mulai dari masalah kecil yang dekat dengan lu.
          <small>AVYRA</small>
        </div></div>
        {state.turns.map((turn,i)=><div className="idea-turn" key={i}>
          <div className="chat-message user"><div className="message-bubble">{turn.text}
            {turn.document&&<details><summary>Teks dokumen</summary>{turn.document}</details>}<small>Lu</small>
          </div></div>
          <div className="chat-message"><div className="message-bubble">{turn.reply}<small>AVYRA</small></div></div>
        </div>)}
        {busy&&<div role="status" className="idea-wait"><LoaderCircle size={16} className="spin"/>{pending}</div>}
      </div>
      {warning}
      {state.profile_changed&&<p className="discussion-alert">Discovery berubah. Diskusikan kembali kelayakan ide dengan profil baru sebelum menyepakatinya.</p>}
      <div className="idea-prompts">
        {(state.turns.length?["Gimana kalau kita ubah tujuan jadi ", "Apa kelemahan utama ide ini?"]:["Belum punya ide, bantu gua pilih dari nol.", "Gua ingin bikin alat untuk "]).map(t=>
          <button key={t} disabled={busy||!!message} onClick={()=>setMessage(t)}>{t}</button>)}
      </div>
      {documentText&&<label className="idea-document">Periksa teks yang akan dikirim dan disimpan
        <textarea aria-label="Isi dokumen" rows={5} maxLength={8000} readOnly={busy} value={documentText} onChange={e=>setDocumentText(e.target.value)}/>
        <button disabled={busy} onClick={()=>setDocumentText("")}>Lepas dokumen</button></label>}
      <form className="chat-composer" onSubmit={e=>{e.preventDefault();void submit();}}>
        <textarea rows={3} maxLength={4000} readOnly={busy} aria-label="Pesan diskusi" placeholder="Ceritakan ide atau tanyakan hal yang masih membingungkan…"
          value={message} onChange={e=>setMessage(e.target.value)}
          onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();if(hasText)void submit();}}}/>
        <button type="submit" disabled={busy||!hasText} aria-label="Kirim pesan diskusi"><Send size={17}/></button>
      </form>
      <div className="idea-foot">
        <label><FileUp size={15}/> Unggah ide<input type="file" disabled={busy||!!documentText} accept=".txt,.docx,.pdf"
          onChange={e=>{const f=e.target.files?.[0];if(f)void upload(f);e.target.value="";}}/></label>
        PDF teks, DOCX, TXT · 5 MB · 8.000 karakter
      </div>
    </div>
    <aside className="panel idea-plan">
      <div className="section-kicker">{agreed?"DISEPAKATI":plan.ready?"SIAP DITINJAU":"ARAH SEMENTARA"}</div>
      <h3>{agreed?"Arah TA pilihan lu":"Apa yang akan diteliti?"}</h3>
      {Object.entries(dimensions).map(([key,label])=>{
        const note=plan[key as keyof typeof dimensions];
        return <div className="idea-item" key={key}>
          <span>{note?<Check size={14}/>:"○"}</span><div><strong>{label}</strong><p>{note||"Belum dibahas"}</p></div>
        </div>;
      })}
      {plan.ready?<div className="idea-summary"><strong>Rangkuman untuk bimbingan</strong><p>{plan.summary}</p>
        <strong>Kata kunci literatur</strong><p>{plan.keywords}</p>
        {agreed?<><button className="primary-button" disabled={busy} onClick={()=>onLiterature(agreed)}>Cari literatur <ArrowRight size={15}/></button>
          <p>Pesan baru akan membuka kembali diskusi. Sepakati ulang hasilnya untuk memperbarui pencarian.</p></>:
          <><p>Kalau ada yang kurang tepat, balas di chat. Persetujuan ini mencatat pilihan lu sendiri.</p>
          <button className="primary-button" disabled={busy||hasText} onClick={()=>void submit(true)}>Setuju dan simpan arah TA</button></>}
      </div>:<p>Kita bahas sampai lu bisa menjelaskan sendiri tujuan dan cara mengujinya.</p>}
      {state.approvals.length>0&&<details><summary>Riwayat kesepakatan ({state.approvals.length})</summary>
        {state.approvals.map(a=><div key={a.version}><strong>{new Date(a.at).toLocaleString("id-ID")}</strong><p>{a.summary}</p><p>{a.keywords}</p></div>)}</details>}
      {!agreed&&<button className="secondary-button" disabled={busy} onClick={()=>onLiterature()}>Cari literatur sendiri</button>}
    </aside>
  </section>;
}
