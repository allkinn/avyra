import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowRight, Check, FileText, LoaderCircle, Paperclip, ArrowUp, Sparkles, X } from "lucide-react";
import { request } from "../lib/api";
import { AIText } from "../components/AIText";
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
  projectId:string; interest:string;
  onLiterature:(direction?:Direction)=>void;
};

export function Discussion({projectId, interest, onLiterature}:Props) {
  const path = "/projects/" + encodeURIComponent(projectId) + "/discussion";
  const [state, setState] = useState<State>();
  const [message, setMessage] = useState("");
  const [documentText, setDocumentText] = useState("");
  const [filename, setFilename] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const [canReload, setCanReload] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState("");
  const [reload, setReload] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const busy = !!pending;

  useEffect(()=>{
    let live = true;
    request<State>(path).then(value=>{if(live){setState(value);setError("");setCanReload(false);}})
      .catch(e=>{if(live){setError(e.message);setCanReload(true);}});
    return ()=>{live=false;};
  },[path,reload]);
  useEffect(()=>{
    if(box.current) box.current.scrollTop=state?.turns.length||pending?box.current.scrollHeight:0;
  },[state,pending]);

  useLayoutEffect(()=>{
    const field=input.current;
    if(!field)return;
    field.style.height="auto";
    field.style.height=field.scrollHeight+"px";
  },[message,!!state]);

  async function upload(file: File){
    if(file.size>5242880){setError("Ukuran dokumen maksimal 5 MB.");return;}
    setPending("Membaca dokumen…");setError("");setCanReload(false);
    try {
      const result=await request<{text:string}>(path+"/document?filename="+encodeURIComponent(file.name),{
        method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}
      });
      setDocumentText(result.text);setFilename(file.name);
    } catch(e){setError((e as Error).message);}
    finally{setPending("");}
  }

  async function submit(approve=false){
    if(!state||busy||(!approve&&!hasText))return;
    if(!approve&&state.version===state.approvals[state.approvals.length-1]?.version&&!state.profile_changed&&
       !window.confirm("Buka kembali diskusi? Kesepakatan lama tetap ada di riwayat. Sepakati ulang sebelum memakai arah baru di literatur dan proposal."))return;
    setCanReload(false);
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
        if(!window.confirm("Kirim profil Discovery, konteks percakapan, pesan dan teks atau kutipan dokumen terkait ke model cloud pilihan lu?"))return;
        result=await send(true);
      }
      setState(result);setMessage("");setDocumentText("");setFilename("");
    }catch(e){
      setCanReload((e as {status?:number}).status===409);
      setError((e as Error).message);
    }
    finally{setPending("");}
  }

  const plan=state?.plan??{};
  const latest=state?.approvals[state.approvals.length-1];
  const agreed=latest&&state?.version===latest.version&&!state.profile_changed?latest:undefined;
  const hasText=filename?!!documentText.trim():!!message.trim();
  const warning=error&&<div className="discussion-alert" role="alert">{error}
    {canReload&&<button type="button" onClick={()=>setReload(x=>x+1)}>Muat ulang</button>}
  </div>;
  if(!state)return <div className="panel">{warning||"Memuat diskusi…"}</div>;
  const starter=(text:string)=>{setMessage(text);input.current?.focus();};
  return <section className="discovery-layout discussion">
    <div className="chat-panel">
      <div ref={box} className="chat-messages" role="log" aria-label="Diskusi arah TA">
        {!state.turns.length&&<div className="idea-welcome">
          <div className="idea-symbol"><Sparkles size={26} strokeWidth={1.6}/></div>
          <h2>Apa yang ingin lu teliti?</h2>
          <p>{interest?<>Di Discovery, lu tertarik sama <strong>{interest.length>110?interest.slice(0,110)+"…":interest}</strong>. </>:null}
            Ada masalah yang pengin lu pecahkan, alat yang mau dibuat, atau fenomena yang bikin penasaran?</p>
          {!hasText&&<div className="idea-prompts">
            <button disabled={busy} onClick={()=>starter("Gua belum punya ide. Bantu gua mulai dari nol.")}>Mulai dari nol</button>
            <button disabled={busy} onClick={()=>starter("Gua punya ide untuk ")}>Bahas ide gua</button>
          </div>}
        </div>}
        {state.turns.map((turn,i)=><div className="idea-turn" key={i}>
          <div className="chat-message user"><div className="message-bubble">{turn.text}
            {turn.document&&<details><summary>Lihat teks dokumen</summary><div className="idea-excerpt">{turn.document}</div></details>}
          </div></div>
          <div className="idea-reply">
            <div className="idea-author"><Sparkles size={16}/> AVYRA</div><AIText text={turn.reply}/>
          </div>
        </div>)}
        {busy&&<div role="status" className="idea-wait"><LoaderCircle size={16} className="spin"/>{pending}</div>}
      </div>
      {warning}
      {state.profile_changed&&<p className="discussion-alert">Discovery berubah. Cek lagi kelayakan ide lu dengan profil baru sebelum menyepakatinya.</p>}
      <form className="idea-composer" onSubmit={e=>{e.preventDefault();void submit();}}>
        {filename&&<div className="idea-document">
          <FileText size={17}/>
          <details><summary title={filename}>{filename}</summary>
            <textarea aria-label="Isi dokumen" rows={5} readOnly={busy} value={documentText} onChange={e=>setDocumentText(e.target.value)}/>
          </details>
          <button type="button" disabled={busy} onClick={()=>{setDocumentText("");setFilename("");}} aria-label="Lepas dokumen"><X size={16}/></button>
        </div>}
        <div className="idea-input">
          <label title="Lampirkan PDF teks, DOCX, atau TXT hingga 5 MB">
            <Paperclip size={19}/>
            <input type="file" aria-label="Lampirkan dokumen" disabled={busy||!!filename} accept=".txt,.docx,.pdf"
              onChange={e=>{const f=e.target.files?.[0];if(f)void upload(f);e.target.value="";}}/>
          </label>
          <textarea ref={input} rows={1} maxLength={4000} readOnly={busy} aria-label="Pesan diskusi"
            placeholder={filename?"Apa yang perlu dibahas dari dokumen ini?":"Ceritakan ide atau tulis pertanyaan…"}
            value={message} onChange={e=>setMessage(e.target.value)}
            onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void submit();}}}/>
          <button type="submit" disabled={busy||!hasText} aria-label="Kirim pesan diskusi"><ArrowUp size={20}/></button>
        </div>
      </form>
      {filename&&<small className="idea-foot">Buka nama file untuk mengecek teks sebelum disimpan. Untuk dokumen panjang, AI menerima kutipan relevan.</small>}
    </div>
    <aside className="panel idea-plan">
      <div className="section-kicker">{agreed?"Disepakati":plan.ready?"Siap ditinjau":"Sedang dibahas"}</div>
      <h3>Rencana penelitian</h3>
      {Object.entries(dimensions).map(([key,label])=>{
        const note=plan[key as keyof typeof dimensions];
        return <div className={"idea-item"+(note?" done":"")} key={key}>
          <span>{note&&<Check size={13}/>}</span><div><strong>{label}</strong>{note&&<p>{note}</p>}</div>
        </div>;
      })}
      {plan.ready?<div className="idea-summary"><strong>Rangkuman untuk bimbingan</strong><p>{plan.summary}</p>
        <strong>Kata kunci literatur</strong><p>{plan.keywords}</p>
        {agreed?<><button className="primary-button" disabled={busy} onClick={()=>onLiterature(agreed)}>Cari literatur <ArrowRight size={15}/></button>
          <p>Pesan baru akan membuka kembali diskusi. Sepakati ulang hasilnya untuk memperbarui pencarian.</p></>:
          <><p>Kalau ada yang kurang tepat, balas di chat. Persetujuan ini mencatat pilihan lu sendiri.</p>
          <button className="primary-button" disabled={busy||hasText||!!filename} onClick={()=>void submit(true)}>Setuju dan simpan arah TA</button></>}
      </div>:<p>Catatan di sini terisi selama diskusi. Lu bisa meninjau rangkumannya sebelum lanjut ke literatur.</p>}
      {state.approvals.length>0&&<details><summary>Riwayat kesepakatan ({state.approvals.length})</summary>
        {state.approvals.map(a=><div key={a.version}><strong>{new Date(a.at).toLocaleString("id-ID")}</strong><p>{a.summary}</p><p>{a.keywords}</p></div>)}</details>}
    </aside>
  </section>;
}
