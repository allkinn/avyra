import { useEffect, useRef, useState } from "react";
import { ArrowRight, ArrowUp, Lightbulb, LoaderCircle } from "lucide-react";
import { AIText } from "../components/AIText";
import { request } from "../lib/api";
import "./ideas.css";

type Evidence = {
  role: string;
  paper: { doi: string; title: string; venue: string; year?: number; abstract: string; open_access_pdf: string };
};
type Turn = {
  text: string; reply: string; query: string; searches?: string[]; sources: Evidence[];
  title?: string; problem?: string; alternatives?: string; novelty?: string; test?: string;
};
type Room = {
  version: number; turns: Turn[]; accepted: number | null;
  discussion_version: number; literature_version: number; has_selection: boolean;
};
const fields = [
  ["problem", "Masalah"], ["alternatives", "Solusi yang sudah ada"],
  ["novelty", "Dugaan kebaruan"], ["test", "Kelayakan dan cara menguji"]
] as const;

export function IdeaRoom({projectId, interest, onDiscuss}:{
  projectId: string; interest: string; onDiscuss: ()=>void;
}) {
  const path = "/projects/" + encodeURIComponent(projectId) + "/ideas";
  const [room, setRoom] = useState<Room>();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [retryText, setRetryText] = useState("");
  const [pending, setPending] = useState("");
  const [reload, setReload] = useState(0);
  const input = useRef<HTMLTextAreaElement>(null);
  const last = useRef<HTMLElement>(null);
  const live = useRef(false);

  useEffect(()=>{
    let active = true;
    live.current = true;
    request<Room>(path).then(data=>{if(active){setRoom(data);setError("");}})
      .catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;live.current=false;};
  },[path,reload]);
  useEffect(()=>{last.current?.scrollIntoView({block:"start"});},[room]);

  async function send(text:string) {
    if(!room || pending || !text.trim())return;
    setRetryText("");
    setPending("Menelaah profil dan menelusuri artikel terbuka…");setError("");
    const submit=(confirmed=false)=>request<Room>(path+"/messages",{
      method:"POST",body:JSON.stringify({version:room.version,text:text.trim(),confirm_cloud_data_transfer:confirmed})
    });
    try {
      let next;
      try { next=await submit(); }
      catch(e) {
        if((e as {status?:number}).status!==428)throw e;
        if(!live.current||!window.confirm("Kirim profil Discovery, percakapan ide dan cuplikan abstrak ke model cloud untuk menyusun pencarian dan menelaah hasilnya?"))return;
        next=await submit(true);
      }
      setRoom(next);setMessage("");
    } catch(e){
      if((e as {status?:number}).status!==409)setRetryText(text);
      setError((e as Error).message);
    }
    finally{setPending("");}
  }

  async function accept(index:number){
    if(!room||pending)return;
    if(room.accepted===index){onDiscuss();return;}
    if((room.has_selection||room.discussion_version)&&!window.confirm(
      "Mulai arah diskusi baru dan ganti centang literatur dengan tiga artikel ide ini? Riwayat, sumber lama dan draf tetap tersimpan. Tinjau ulang sitasi draf lama."
    ))return;
    setRetryText("");
    setPending("Membawa ide dan tiga artikel ke Diskusi TA…");setError("");
    try{
      await request(path+"/accept",{method:"POST",body:JSON.stringify({
        index,version:room.version,discussion_version:room.discussion_version,literature_version:room.literature_version
      })});
      if(live.current)onDiscuss();
    }catch(e){setError((e as Error).message);}
    finally{setPending("");}
  }

  return <section className="idea-room panel">
    <div className="idea-stream" role="log" aria-label="Riwayat Ruang Ide">
      {!room&&!error&&<p>Memuat ide…</p>}
      {room&&!room.turns.length&&<div className="idea-welcome">
        <div className="idea-symbol"><Lightbulb size={26}/></div>
        <h2>Masalah apa yang bisa lu pecahkan?</h2>
        {interest.trim()&&<p>Di Discovery, lu bilang “<strong>{interest.trim().slice(0,140)}{interest.trim().length>140?"…":""}</strong>”</p>}
        <p>Yuk, cari masalah yang cocok sama minat lu atau ceritakan ide sendiri. Avyra akan membandingkan solusi yang ada lewat tiga artikel jurnal terbuka.</p>
        <div className="idea-prompts">
          <button disabled={!!pending} onClick={()=>void send("Cari masalah nyata yang bisa gua teliti berdasarkan minat, bekal dan keterbatasan di Discovery.")}>Cari dari Discovery</button>
          <button disabled={!!pending} onClick={()=>input.current?.focus()}>Gua sudah punya ide</button>
        </div>
      </div>}
      {room?.turns.map((t,i)=><article key={i} ref={i===room.turns.length-1?last:null}>
        <div className="idea-user">{t.text}</div>
        {t.query&&<small>Kata kunci pencarian · {t.searches?.join(" → ") || t.query}</small>}
        {t.title&&<h2>{t.title}</h2>}
        {fields.map(([key,label])=>t[key]&&<div key={key}><h3>{label}</h3><AIText text={t[key]}/></div>)}
        {t.sources.length===3&&<>
          <h3>Dasar ide · 3 artikel open access</h3>
          {t.sources.map(({paper:p,role},j)=><div key={p.doi} className="idea-evidence">
            <a href={p.open_access_pdf} target="_blank" rel="noopener noreferrer">{j+1}. {p.title} ↗</a>
            <small>{p.venue} · {p.year} · <a href={"https://doi.org/"+p.doi} target="_blank" rel="noopener noreferrer">{p.doi}</a></small>
            <AIText text={role}/><details><summary>Cuplikan abstrak</summary>{p.abstract}</details>
          </div>)}
          <small>Analisis memakai cuplikan abstrak. Periksa teks lengkap sebelum menyimpulkan kebaruan.</small>
        </>}
        <AIText text={t.reply}/>
        {t.sources.length===3&&<div className="idea-actions"><button className="primary-button" disabled={!!pending} onClick={()=>void accept(i)}>
          {room.accepted===i?"Lanjutkan Diskusi TA":"Pilih ide dan diskusikan"} <ArrowRight size={16}/>
        </button></div>}
      </article>)}
    </div>
    {pending&&<div role="status" className="idea-wait"><LoaderCircle size={16} className="spin"/>{pending}</div>}
    {error&&<div role="alert" className="discussion-alert">{error} {retryText
      ? <button disabled={!!pending} onClick={()=>void send(retryText)}>Coba lagi</button>
      : <button disabled={!!pending} onClick={()=>setReload(x=>x+1)}>Muat ulang</button>}</div>}
    <form onSubmit={e=>{e.preventDefault();void send(message);}}>
      <textarea ref={input} aria-label="Ide atau tanggapan" rows={2} maxLength={2000} disabled={!room||!!pending}
        value={message} onChange={e=>{setMessage(e.target.value);if(retryText){setRetryText("");setError("");}}}
        placeholder={room?.turns.length?"Belum cocok? Ceritakan apa yang ingin diubah…":"Ceritakan ide lu atau masalah yang sering lu temui…"}
        onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void send(message);}}}/>
      <button className="primary-button" aria-label="Kirim" disabled={!room||!!pending||!message.trim()}><ArrowUp size={18}/></button>
    </form>
    <small>Memakai model AI aktif. Kata kunci hasil AI dikirim ke OpenAlex, Semantic Scholar, dan Europe PMC. Hindari data pribadi.</small>
  </section>;
}
