import { useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, LoaderCircle, Search, Sparkles, X } from "lucide-react";
import { API_BASE_URL, request } from "../../lib/api";
import type { ResearchProject } from "../../types";
import "./proposal.css";

type Source = { doi:string; number:number; title:string; authors:string; year:number|null; venue:string; abstract:string };
type Sections = {bab1:string;bab2:string;bab3:string};
type ActionKind = "search" | "sources" | "generate" | "save" | "review" | "revision" | "apply" | "decision" | "upload";
const progress:Record<ActionKind,string>={search:"Mencari literatur di Crossref...",sources:"Menyimpan pilihan sumber...",generate:"Membuat draf dengan AI. Proses ini bisa memakan waktu...",save:"Menyimpan draf...",review:"Meninjau draf dengan AI...",revision:"Menganalisis masukan dan menyusun usulan revisi...",apply:"Menyimpan revisi...",decision:"Menyimpan status proposal...",upload:"Membaca catatan dosen..."};

type Revision = {feedback:string; analysis:string; questions:string; sections:Sections};
type RevisionRound = {round:number; at:string; feedback:string; analysis:string; questions:string; chapters:(keyof Sections)[]; before:Sections; after:Sections};
type Workspace = {seeds:string[];direction?:{summary:string}|null;version:number; sources:Source[]; selected_dois:string[];sections:Sections;review:string; revision_preview:Revision|null; revision_history:RevisionRound[]; proposal_status:string};
const labels:Record<keyof Sections,string> = {bab1:"BAB I · Pendahuluan",bab2:"BAB II · Tinjauan pustaka",bab3:"BAB III · Metodologi"};
const empty:Sections={bab1:"",bab2:"",bab3:""};

export function ProposalStudio({projectId, topic, canEditTopic, onTopicSaved, onOpenSettings}:{projectId:string;topic:string|null;canEditTopic:boolean;onTopicSaved:(project:ResearchProject)=>void;onOpenSettings:()=>void}) {
  const path="/projects/"+encodeURIComponent(projectId)+"/proposal";
  const draftKey="avyra.proposal.draft."+projectId;
  const [data,setData]=useState<Workspace|null>(null);
  const [sections,setSections]=useState<Sections>(empty);
  const [query,setQuery]=useState("");
  const [topicDraft,setTopicDraft]=useState(topic??"");
  const [savingTopic,setSavingTopic]=useState(false);
  const [feedback,setFeedback]=useState("");
  const [chapters,setChapters]=useState<(keyof Sections)[]>([]);
  const [pending,setPending]=useState<ActionKind|null>(null);
  const busy= pending!==null;
  const activeRequest=useRef(false);
  const [reload,setReload]=useState(0);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [stale,setStale]=useState(false);
  const [dirty,setDirty]=useState(false);

  useEffect(()=>{
    let active=true;
    setData(null);setError("");setNotice("");setStale(false);setDirty(false);
    request<Workspace>(path).then(result=>{
      if(!active)return;
      setData(result);
      try {
        const stored=localStorage.getItem(draftKey);
        if(stored){
          const saved=JSON.parse(stored) as {version:number;sections:Sections};
          if(saved.sections&&typeof saved.sections.bab1==="string"&&typeof saved.sections.bab2==="string"&&typeof saved.sections.bab3==="string"){
            setSections(saved.sections);setDirty(true);
            if(saved.version!==result.version){setStale(true);setError("Draf di browser berbeda dengan versi tersimpan. Salin isinya sebelum memuat ulang.");}
            return;
          }
        }
      }catch{/* Browser storage is optional. */}
      setSections(result.sections);
    }).catch(e=>{if(active)setError(e instanceof Error?e.message:"Gagal membuka proposal.");});
    return ()=>{active=false;};
  },[path,draftKey,reload]);

  useEffect(()=>{
    if(!notice)return;
    const timer=window.setTimeout(()=>setNotice(""),6000);
    return ()=>window.clearTimeout(timer);
  },[notice]);

  function cache(next:Sections,version:number){
    try{localStorage.setItem(draftKey,JSON.stringify({sections:next,version}));}catch{/* Editor remains usable. */}
  }
  function apply(result:Workspace, updateSections=false){
    setData({...result,direction:data?.direction});
    if(updateSections){setSections(result.sections);setDirty(false);setStale(false);try{localStorage.removeItem(draftKey);}catch{/* optional */}}
    else if(dirty)cache(sections,result.version);
  }
  async function action(kind:ActionKind,operation:(version:number)=>Promise<Workspace>, success:string|((result:Workspace)=>string), updateSections=false){
    if(!data||activeRequest.current||stale)return;
    activeRequest.current=true;setPending(kind);setError("");setNotice("");
    try{const result=await operation(data.version);apply(result,updateSections);setNotice(typeof success==="function"?success(result):success);}
    catch(e){
      if(e instanceof Error&&e.name==="AbortError")setNotice("Permintaan AI dibatalkan. Draf tetap tersimpan.");
      else {setError(e instanceof Error?e.message:"Permintaan gagal.");if(e instanceof Error&&"status" in e&&e.status===409&&e.message.toLowerCase().includes("draf telah berubah"))setStale(true);}
    }
    finally{activeRequest.current=false;setPending(null);}
  }
  const json=(method:string,body:unknown)=>({method,body:JSON.stringify(body)});
  async function runAI(kind:"generate"|"review",version:number){
    const run=(confirmed=false)=>request<Workspace>(path+"/"+kind,json("POST",{version,confirm_cloud_data_transfer:confirmed}));
    try{return await run();}catch(e){
      if(!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
      if(!window.confirm("Kirim topik, profil, catatan pembimbing, metadata dan abstrak sumber jika tersedia, dan/atau draf ke penyedia AI cloud sesuai fitur yang dipilih?"))throw new DOMException("Dibatalkan", "AbortError");
      return await run(true);
    }
  }
  async function revise(version:number) {
    const run=(confirmed=false)=>request<Workspace>(path+"/revision",json("POST",{version,feedback,confirm_cloud_data_transfer:confirmed}));
    try{return await run();}catch(e){
      if(!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
      if(!window.confirm("Kirim topik, draf, masukan dosen, serta metadata dan abstrak sumber terpilih ke penyedia AI?"))throw new DOMException("Dibatalkan", "AbortError");
      return run(true);
    }
  }
  async function uploadFeedback(file:File) {
    if(activeRequest.current)return;
    if(feedback.trim()&&!window.confirm("Ganti teks masukan yang sedang ditulis dengan isi dokumen?"))return;
    activeRequest.current=true;setPending("upload");setError("");setNotice("");
    try {
      const response=await fetch(API_BASE_URL+path+"/revision/document?filename="+encodeURIComponent(file.name),{method:"POST",credentials:"include",headers:{"Content-Type":"application/octet-stream"},body:file});
      if(!response.ok){const result=await response.json().catch(()=>({}));throw new Error(typeof result.detail==="string"?result.detail:"Dokumen gagal dibaca.");}
      const result=await response.json() as {text:string;filename:string};setFeedback(result.text);setNotice("Dokumen dibaca. Periksa dan sunting catatan sebelum analisis.");
    }catch(e){setError(e instanceof Error?e.message:"Dokumen gagal dibaca.");}
    finally{activeRequest.current=false;setPending(null);}
  }
  function edit(key:keyof Sections,value:string){
    const next={...sections,[key]:value};setSections(next);setDirty(true);
    if(data)cache(next,data.version);
  }
  async function saveTopic(){
    if(savingTopic)return;
    setSavingTopic(true);setError("");setNotice("");
    try{
      const result=await request<ResearchProject>("/projects/"+encodeURIComponent(projectId),{method:"PATCH",body:JSON.stringify({topic_brief:topicDraft.trim()})});
      onTopicSaved(result);setNotice("Topik tersimpan. Periksa kembali kesesuaiannya dengan sumber dan draf.");
    }catch(e){setError(e instanceof Error?e.message:"Topik belum tersimpan.");}
    finally{setSavingTopic(false);}
  }
  if(!data)return <section className="panel proposal-editor"><h2>Proposal Studio</h2>{error?<div role="alert" className="proposal-load-error"><AlertCircle size={18}/><span>{error}</span><button type="button" onClick={()=>setReload(value=>value+1)}>Coba lagi</button></div>:<p className="proposal-loading" role="status"><LoaderCircle className="spin" size={17}/> Memuat proposal...</p>}</section>;
  const contentExists=Object.values(sections).some(x=>x.trim());
  const combined=Object.values(sections).join("\n");
  const cited=[...combined.matchAll(/\[S(\d+)\]/gi)].map(x=>Number(x[1]));
  const unknown=[...new Set(cited.filter(n=>!data.sources.some(s=>s.number===n)))];
  return <section className="proposal-editor panel">
    <div className="section-kicker">PROPOSAL STUDIO</div><h2>Susun proposal Bab I–III</h2>
    {data.direction&&<div className="proposal-review"><strong>Arah TA dari diskusi</strong><p>{data.direction.summary}</p></div>}
    <label>Topik atau ide penelitian<textarea value={topicDraft} maxLength={8000} rows={3} readOnly={!canEditTopic} onChange={e=>setTopicDraft(e.target.value)} placeholder="Ceritakan topik, masalah, atau ide penelitian lu..."/></label>
    {canEditTopic?<button type="button" className="secondary-button" disabled={savingTopic||busy||topicDraft.trim()===(topic??"")} onClick={()=>void saveTopic()}>{savingTopic?"Menyimpan...":"Simpan topik"}</button>:<p>Untuk mengubah topik yang sudah diajukan, buka kembali topik melalui tombol Perbaiki topik.</p>}
    <p>Topik tersimpan: <strong>{topic||"Belum ada"}</strong>{data.direction&&!topic&&" · arah dari diskusi yang disepakati akan digunakan."}</p>
    <p className="proposal-warning">Pencarian memakai metadata dan abstrak Crossref jika tersedia. Periksa relevansi dan isi artikel lengkap sebelum memakai sitasi. Struktur resmi prodi belum dikonfirmasi. Bila topik pernah diperbaiki, pastikan draf dan sumber masih sesuai persetujuan terbaru.</p>
    {(pending||error||notice)&&<div className={"proposal-toast "+(error?"is-error":notice?"is-success":"is-loading")} role={error?"alert":"status"} aria-live={error?"assertive":"polite"}>
      {error?<AlertCircle size={19}/>:notice?<CheckCircle2 size={19}/>:<LoaderCircle size={19} className="spin"/>}
      <div><strong>{error?"Belum berhasil":notice?"Selesai":"Sedang diproses"}</strong><span>{error||notice||(pending&&progress[pending])}</span>
        {error&&/Batas penggunaan ChatGPT/i.test(error)?<a className="proposal-toast-settings" href="https://chatgpt.com/settings/usage" target="_blank" rel="noopener noreferrer">Kelola penggunaan ChatGPT</a>:error&&/AI Settings|model default|koneksi AI|Ollama/i.test(error)&&<button type="button" className="proposal-toast-settings" onClick={onOpenSettings}>Buka AI Settings</button>}
      </div>
      {!pending&&<button type="button" className="proposal-toast-close" aria-label="Tutup notifikasi" onClick={()=>{setError("");setNotice("");}}><X size={16}/></button>}
    </div>}
    {stale&&<p>Salin draf yang terlihat jika diperlukan, lalu muat ulang halaman untuk mengambil versi terbaru.</p>}
    <h3>1. Cari dan pilih literatur</h3>
    {data.seeds.length===3?<p>Ruang Ide · {data.selected_dois.length} artikel terpilih. Atur pilihan di Literatur dan sepakati arah di Diskusi TA sebelum menyusun draf.</p>:<>
    <p>Kata kunci dikirim ke Crossref saat lu menekan Cari. Mulai dengan kata kunci topik, tanpa data pribadi.</p>
    <form className="proposal-search" onSubmit={e=>{e.preventDefault();void action("search",v=>request(path+"/search",json("POST",{query,version:v})),result=>result.sources.length>data.sources.length?`${result.sources.length-data.sources.length} sumber baru ditemukan.`:"Tidak ada sumber baru. Coba kata kunci lain.");}}>
      <input aria-label="Kata kunci literatur" value={query} maxLength={300} onChange={e=>setQuery(e.target.value)} placeholder="Contoh: solar microgrid fault detection"/>
      <button disabled={busy||stale||query.trim().length<3}>{pending==="search"?<LoaderCircle className="spin" size={16}/>:<Search size={16}/>} {pending==="search"?"Mencari...":"Cari"}</button>
    </form>
    </>}
    <div className="proposal-sources">{data.sources.length===0?<p>Belum ada hasil pencarian.</p>:data.sources.filter(s=>!data.seeds.length||data.selected_dois.includes(s.doi)).map(source=><label key={source.doi} className="proposal-source">
      <input type="checkbox" checked={data.selected_dois.includes(source.doi)} disabled={busy||stale||!!data.seeds.length} onChange={e=>{
        const dois=e.target.checked?[...data.selected_dois,source.doi]:data.selected_dois.filter(x=>x!==source.doi);
        void action("sources",v=>request(path+"/sources",json("PUT",{dois,version:v})),"Pilihan sumber disimpan.");
      }}/><span><strong>[S{source.number}] {source.title}</strong><small>{source.authors || "Penulis belum tersedia"} · {source.year||"Tahun belum tersedia"} · {source.venue}</small>
      {source.abstract&&<small>Abstrak tersedia untuk penyusunan AI.</small>}<a href={"https://doi.org/"+encodeURIComponent(source.doi)} target="_blank" rel="noopener noreferrer" onClick={e=>e.stopPropagation()}>DOI {source.doi}</a></span>
    </label>)}</div>
    <p className="proposal-source-count">{data.selected_dois.length} dari {data.sources.length} sumber dipilih.</p>
    <h3>2. Susun dan simpan draf</h3>
    <p>Pilih sumber, atur model di AI Settings, lalu buat draf. Penanda [S1] dan seterusnya merujuk pada daftar di atas. Periksa semua klaim dan sitasi. DOCX memakai pedoman tugas akhir sebagai acuan sementara; format khusus proposal prodi perlu dikonfirmasi.</p>
    <div className="proposal-actions">
      <button type="button" disabled={busy||stale||!data.selected_dois.length||(!!data.seeds.length&&!data.direction)} onClick={()=>{
        if(contentExists&&!window.confirm("Buat ulang ketiga bab? Draf yang terlihat akan diganti jika AI berhasil."))return;
        void action("generate",v=>runAI("generate",v),"Draf AI dibuat. Periksa dan sunting setiap bab.",true);
      }}>{pending==="generate"?<LoaderCircle className="spin" size={16}/>:<Sparkles size={16}/>} {pending==="generate"?"Membuat draf...":"Buat draf dengan AI"}</button>
      <button type="button" disabled={busy||stale||!dirty} onClick={()=>void action("save",v=>request(path,json("PUT",{sections,version:v})),"Draf tersimpan.",true)}>{pending==="save"?<><LoaderCircle className="spin" size={16}/> Menyimpan...</>:"Simpan draf"}</button>
      <a className={busy||stale||dirty||!contentExists?"proposal-download disabled":"proposal-download"} aria-disabled={busy||stale||dirty||!contentExists} href={API_BASE_URL+path+"/export.docx"} onClick={e=>{if(busy||stale||dirty||!contentExists)e.preventDefault();}}>Unduh DOCX</a>
      <button type="button" disabled={busy||stale||dirty||!contentExists} title={dirty?"Simpan draf terlebih dahulu":""} onClick={()=>void action("review",v=>runAI("review",v),"Review selesai.")}>{pending==="review"?<><LoaderCircle className="spin" size={16}/> Meninjau...</>:"Review dengan AI"}</button>
    </div>
    {!data.selected_dois.length&&<p className="proposal-source-hint">Pilih setidaknya satu sumber untuk membuat draf dengan AI.</p>}
    {dirty&&<p className="proposal-warning">Ada perubahan yang belum disimpan ke riset. Draf sementara tersimpan di browser ini jika penyimpanan browser tersedia.</p>}
    {(Object.keys(labels) as (keyof Sections)[]).map(key=><label className="proposal-section" key={key}>{labels[key]}
      <textarea value={sections[key]} onChange={e=>edit(key,e.target.value)} maxLength={30000} rows={12} readOnly={busy} placeholder="Tulis atau buat draf dengan AI..."/>
    </label>)}
    <h3>3. Revisi berdasarkan masukan dosen</h3>
    <p>Simpan draf, lalu masukkan catatan dosen. AI akan menyusun analisis dan usulan yang bisa lu periksa per bab sebelum diterapkan. Jika catatannya panjang, AI menerima kutipan terpilih.</p>
    <label className="proposal-section">Unggah catatan dosen (PDF teks, DOCX, atau TXT, maks. 5 MB)<input type="file" accept=".pdf,.docx,.txt" disabled={busy} onChange={e=>{const file=e.target.files?.[0];if(file)void uploadFeedback(file);e.target.value="";}}/></label>
    <label className="proposal-section">Masukan dosen<textarea value={feedback} onChange={e=>setFeedback(e.target.value)} rows={5} placeholder="Tuliskan catatan pembimbing..."/></label>
    <div className="proposal-actions"><button type="button" disabled={busy||stale||dirty||!contentExists||feedback.trim().length<3} onClick={()=>void action("revision",revise,()=>{setChapters([]);return "Usulan siap diperiksa.";})}>{pending==="revision"?<LoaderCircle className="spin" size={16}/>:<Sparkles size={16}/>} Analisis dan buat usulan revisi</button></div>
    {data.revision_preview&&<div className="proposal-review"><strong>Masukan dosen</strong><p className="review-feedback">{data.revision_preview.feedback}</p><strong>Analisis AI</strong><p>{data.revision_preview.analysis}</p>{data.revision_preview.questions&&<><strong>Perlu diklarifikasi</strong><p>{data.revision_preview.questions}</p></>}
      {(Object.keys(labels) as (keyof Sections)[]).map(k=><details key={k}><summary>{labels[k]} · {sections[k]===data.revision_preview!.sections[k]?"Tidak berubah":"Ada usulan perubahan"}</summary><p>Versi saat ini</p><pre className="revision-text">{sections[k]||"Kosong"}</pre><p>Usulan AI</p><pre className="revision-text">{data.revision_preview!.sections[k]||"Kosong"}</pre><label><input type="checkbox" checked={chapters.includes(k)} onChange={e=>setChapters(e.target.checked?[...chapters,k]:chapters.filter(x=>x!==k))}/> Terapkan bab ini</label></details>)}
      <button type="button" disabled={busy||dirty||stale||!chapters.length} onClick={()=>void action("apply",v=>request(path+"/revision/apply",json("POST",{version:v,chapters})),"Revisi diterapkan. Versi sebelumnya tersimpan dalam riwayat.",true)}>Terapkan bab terpilih</button>
    </div>}
    <h3>Status proposal</h3><p>Status ini dicatat berdasarkan keputusan dosen, terpisah dari status topik.</p><select aria-label="Status proposal" value={data.proposal_status||"draft"} disabled={busy||stale} onChange={e=>void action("decision",v=>request(path+"/decision",json("PUT",{version:v,status:e.target.value})),"Status proposal tersimpan.")}><option value="draft">Draf / belum disetujui</option><option value="revision">Perlu revisi</option><option value="approved">Disetujui dosen</option></select>
    <h3>Riwayat revisi proposal</h3>{!data.revision_history?.length?<p>Belum ada revisi yang diterapkan.</p>:data.revision_history.map(round=><details className="proposal-review" key={round.round}><summary>Putaran {round.round} · {new Date(round.at).toLocaleString("id-ID")} · {round.chapters.map(k=>labels[k]).join(", ")}</summary><p className="review-feedback">Masukan dosen: {round.feedback}</p><p>Analisis AI: {round.analysis}</p>{round.questions&&<p>Klarifikasi: {round.questions}</p>}{round.chapters.map(k=><details key={k}><summary>{labels[k]}</summary><p>Sebelum revisi</p><pre className="revision-text">{round.before[k]}</pre><p>Sesudah revisi</p><pre className="revision-text">{round.after[k]}</pre></details>)}</details>)}
    <h3>4. Pemeriksaan awal</h3>
    <ul className="proposal-checks">
      {(Object.keys(labels) as (keyof Sections)[]).filter(k=>!sections[k].trim()).map(k=><li key={k}>{labels[k]} masih kosong.</li>)}
      {contentExists&&!cited.length&&<li>Belum ada penanda sitasi sumber seperti [S1] di draf.</li>}
      {unknown.length>0&&<li>Penanda {unknown.map(n=>`[S${n}]`).join(", ")} tidak ada dalam daftar sumber.</li>}
      {(/\[Contoh:[^\]]*\]/i.test(combined)||/\[PERLU (?:VERIFIKASI|DATA)/i.test(combined))&&<li>Ada bagian contoh yang perlu lu lengkapi atau sesuaikan.</li>}
      <li>Periksa isi artikel, kecocokan sitasi, dan kesesuaian pedoman prodi secara manual.</li>
    </ul>
    <h3>Catatan review AI</h3><p>Review memakai draf yang sudah disimpan. Model dapat keliru dan tidak membaca teks lengkap artikel.</p>
    <div className="proposal-review">{data.review||"Belum ada review AI."}</div>
    <h3>Daftar sumber</h3><p>Daftar ini disusun dari metadata Crossref dan belum menjadi daftar pustaka final.</p>
    <ol className="proposal-bibliography">{data.sources.filter(s=>data.selected_dois.includes(s.doi)||sections.bab1.includes(`[S${s.number}]`)||sections.bab2.includes(`[S${s.number}]`)||sections.bab3.includes(`[S${s.number}]`)).map(s=><li key={s.doi}>[S{s.number}] {s.authors||"Penulis tidak tersedia"} ({s.year||"tahun tidak tersedia"}). {s.title}. {s.venue}. <a href={"https://doi.org/"+encodeURIComponent(s.doi)} target="_blank" rel="noopener noreferrer">doi:{s.doi}</a></li>)}</ol>
  </section>;
}
