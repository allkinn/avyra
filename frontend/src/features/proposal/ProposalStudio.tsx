import { useEffect, useState } from "react";
import { API_BASE_URL, request } from "../../lib/api";
import "./proposal.css";

type Source = { doi:string; number:number; title:string; authors:string; year:number|null; venue:string; abstract:string };
type Sections = {bab1:string;bab2:string;bab3:string};
type Workspace = {version:number; sources:Source[]; selected_dois:string[];sections:Sections;review:string};
const labels:Record<keyof Sections,string> = {bab1:"BAB I · Pendahuluan",bab2:"BAB II · Tinjauan pustaka",bab3:"BAB III · Metodologi"};
const empty:Sections={bab1:"",bab2:"",bab3:""};

export function ProposalStudio({projectId, topic}:{projectId:string;topic:string|null}) {
  const path="/projects/"+encodeURIComponent(projectId)+"/proposal";
  const draftKey="avyra.proposal.draft."+projectId;
  const [data,setData]=useState<Workspace|null>(null);
  const [sections,setSections]=useState<Sections>(empty);
  const [query,setQuery]=useState("");
  const [busy,setBusy]=useState(false);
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
  },[path,draftKey]);

  function cache(next:Sections,version:number){
    try{localStorage.setItem(draftKey,JSON.stringify({sections:next,version}));}catch{/* Editor remains usable. */}
  }
  function apply(result:Workspace, updateSections=false){
    setData(result);
    if(updateSections){setSections(result.sections);setDirty(false);setStale(false);try{localStorage.removeItem(draftKey);}catch{/* optional */}}
    else if(dirty)cache(sections,result.version);
  }
  async function action(operation:(version:number)=>Promise<Workspace>, success:string, updateSections=false){
    if(!data||busy||stale)return;
    setBusy(true);setError("");setNotice("");
    try{const result=await operation(data.version);apply(result,updateSections);setNotice(success);}
    catch(e){setError(e instanceof Error?e.message:"Permintaan gagal.");if(e instanceof Error&&"status" in e&&e.status===409&&e.message.toLowerCase().includes("draf telah berubah"))setStale(true);}
    finally{setBusy(false);}
  }
  const json=(method:string,body:unknown)=>({method,body:JSON.stringify(body)});
  async function runAI(kind:"generate"|"review",version:number){
    const run=(confirmed=false)=>request<Workspace>(path+"/"+kind,json("POST",{version,confirm_cloud_data_transfer:confirmed}));
    try{return await run();}catch(e){
      if(!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
      if(!window.confirm("Kirim topik, profil, catatan pembimbing, metadata dan abstrak sumber jika tersedia, dan/atau draf ke penyedia AI cloud sesuai fitur yang dipilih?"))throw new Error("Permintaan AI dibatalkan. Draf tetap tersimpan.");
      return await run(true);
    }
  }
  function edit(key:keyof Sections,value:string){
    const next={...sections,[key]:value};setSections(next);setDirty(true);
    if(data)cache(next,data.version);
  }
  if(!data)return <section className="panel proposal-editor"><h2>Proposal Studio</h2>{error?<p role="alert">{error}</p>:<p>Memuat proposal...</p>}</section>;
  const contentExists=Object.values(sections).some(x=>x.trim());
  const combined=Object.values(sections).join("\n");
  const cited=[...combined.matchAll(/\[S(\d+)\]/gi)].map(x=>Number(x[1]));
  const unknown=[...new Set(cited.filter(n=>!data.sources.some(s=>s.number===n)))];
  return <section className="proposal-editor panel">
    <div className="section-kicker">PROPOSAL STUDIO</div><h2>Susun proposal Bab I–III</h2>
    <p>Topik yang dicatat untuk pembimbing: <strong>{topic||"Belum ada ringkasan topik"}</strong></p>
    <p className="proposal-warning">Pencarian memakai metadata dan abstrak Crossref jika tersedia. Periksa relevansi dan isi artikel lengkap sebelum memakai sitasi. Struktur resmi prodi belum dikonfirmasi. Bila topik pernah diperbaiki, pastikan draf dan sumber masih sesuai persetujuan terbaru.</p>
    {error&&<p role="alert" className="proposal-error">{error}</p>}{notice&&<p role="status" className="proposal-notice-text">{notice}</p>}
    {stale&&<p>Salin draf yang terlihat jika diperlukan, lalu muat ulang halaman untuk mengambil versi terbaru.</p>}
    <h3>1. Cari dan pilih literatur</h3>
    <p>Kata kunci dikirim ke Crossref saat lu menekan Cari. Mulai dengan kata kunci topik, tanpa data pribadi.</p>
    <form className="proposal-search" onSubmit={e=>{e.preventDefault();void action(v=>request(path+"/search",json("POST",{query,version:v})),"Hasil pencarian diperbarui.");}}>
      <input aria-label="Kata kunci literatur" value={query} maxLength={300} onChange={e=>setQuery(e.target.value)} placeholder="Contoh: solar microgrid fault detection"/>
      <button disabled={busy||stale||query.trim().length<3}>Cari</button>
    </form>
    <div className="proposal-sources">{data.sources.length===0?<p>Belum ada hasil pencarian.</p>:data.sources.map(source=><label key={source.doi} className="proposal-source">
      <input type="checkbox" checked={data.selected_dois.includes(source.doi)} disabled={busy||stale} onChange={e=>{
        const dois=e.target.checked?[...data.selected_dois,source.doi]:data.selected_dois.filter(x=>x!==source.doi);
        void action(v=>request(path+"/sources",json("PUT",{dois,version:v})),"Pilihan sumber disimpan.");
      }}/><span><strong>[S{source.number}] {source.title}</strong><small>{source.authors || "Penulis belum tersedia"} · {source.year||"Tahun belum tersedia"} · {source.venue}</small>
      {source.abstract&&<small>Abstrak tersedia untuk penyusunan AI.</small>}<a href={"https://doi.org/"+encodeURIComponent(source.doi)} target="_blank" rel="noopener noreferrer" onClick={e=>e.stopPropagation()}>DOI {source.doi}</a></span>
    </label>)}</div>
    <h3>2. Susun dan simpan draf</h3>
    <p>Pilih sumber, atur model di AI Settings, lalu buat draf. Penanda [S1] dan seterusnya merujuk pada daftar di atas. Periksa semua klaim dan sitasi.</p>
    <div className="proposal-actions">
      <button type="button" disabled={busy||stale||!data.selected_dois.length} onClick={()=>{
        if(contentExists&&!window.confirm("Buat ulang ketiga bab? Draf yang terlihat akan diganti jika AI berhasil."))return;
        void action(v=>runAI("generate",v),"Draf AI dibuat. Periksa dan sunting setiap bab.",true);
      }}>Buat draf dengan AI</button>
      <button type="button" disabled={busy||stale||!dirty} onClick={()=>void action(v=>request(path,json("PUT",{sections,version:v})),"Draf tersimpan.",true)}>Simpan draf</button>
      <a className={busy||stale||dirty||!contentExists?"proposal-download disabled":"proposal-download"} aria-disabled={busy||stale||dirty||!contentExists} href={API_BASE_URL+path+"/export.docx"} onClick={e=>{if(busy||stale||dirty||!contentExists)e.preventDefault();}}>Unduh DOCX</a>
      <button type="button" disabled={busy||stale||dirty||!contentExists} title={dirty?"Simpan draf terlebih dahulu":""} onClick={()=>void action(v=>runAI("review",v),"Review selesai.")}>Review dengan AI</button>
    </div>
    {dirty&&<p className="proposal-warning">Ada perubahan yang belum disimpan ke riset. Draf sementara tersimpan di browser ini jika penyimpanan browser tersedia.</p>}
    {(Object.keys(labels) as (keyof Sections)[]).map(key=><label className="proposal-section" key={key}>{labels[key]}
      <textarea value={sections[key]} onChange={e=>edit(key,e.target.value)} maxLength={30000} rows={12} readOnly={busy} placeholder="Tulis atau buat draf dengan AI..."/>
    </label>)}
    <h3>3. Pemeriksaan awal</h3>
    <ul className="proposal-checks">
      {(Object.keys(labels) as (keyof Sections)[]).filter(k=>!sections[k].trim()).map(k=><li key={k}>{labels[k]} masih kosong.</li>)}
      {contentExists&&!cited.length&&<li>Belum ada penanda sitasi sumber seperti [S1] di draf.</li>}
      {unknown.length>0&&<li>Penanda {unknown.map(n=>`[S${n}]`).join(", ")} tidak ada dalam daftar sumber.</li>}
      {/\[PERLU (?:VERIFIKASI|DATA)\]/i.test(combined)&&<li>Ada bagian yang ditandai perlu data atau verifikasi.</li>}
      <li>Periksa isi artikel, kecocokan sitasi, dan kesesuaian pedoman prodi secara manual.</li>
    </ul>
    <h3>Catatan review AI</h3><p>Review memakai draf yang sudah disimpan. Model dapat keliru dan tidak membaca teks lengkap artikel.</p>
    <div className="proposal-review">{data.review||"Belum ada review AI."}</div>
    <h3>Daftar sumber</h3><p>Daftar ini disusun dari metadata Crossref dan belum menjadi daftar pustaka final.</p>
    <ol className="proposal-bibliography">{data.sources.filter(s=>data.selected_dois.includes(s.doi)||sections.bab1.includes(`[S${s.number}]`)||sections.bab2.includes(`[S${s.number}]`)||sections.bab3.includes(`[S${s.number}]`)).map(s=><li key={s.doi}>[S{s.number}] {s.authors||"Penulis tidak tersedia"} ({s.year||"tahun tidak tersedia"}). {s.title}. {s.venue}. <a href={"https://doi.org/"+encodeURIComponent(s.doi)} target="_blank" rel="noopener noreferrer">doi:{s.doi}</a></li>)}</ol>
  </section>;
}
