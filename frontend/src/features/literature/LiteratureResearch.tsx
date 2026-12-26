import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, Download, FileUp, LoaderCircle, Search } from "lucide-react";
import { API_BASE_URL, request } from "../../lib/api";
import type { Direction } from "../Discussion";
import "./literature.css";
import { recordCitation } from "../profile/CitationHistory";

type Matrix = {problem:string; method:string; data:string; findings:string; limitations:string; gap:string; evidence:string};
const matrixFields: [keyof Matrix, string][] = [["problem", "Masalah / tujuan"], ["method", "Metode"], ["data", "Objek / data"], ["findings", "Hasil"], ["limitations", "Keterbatasan"], ["gap", "Dugaan celah penelitian"], ["evidence", "Bukti: halaman atau bagian artikel"]];

type Source = { user_provided?:boolean; journal_eligible:boolean; doi: string; number: number; title: string; authors: string; year: number | null; venue: string; publisher?: string; matrix?: Matrix; abstract: string; source?: string; sources?: string[]; is_open_access?: boolean | null; oa_status?: string; open_access_pdf?: string; relevance_score?: number; matched_terms?: string[] };
type Readiness = {question:string;comparison:string;supporting:string;opposing:string;feasibility:string;searches:string;next_step:string;status:string};
type Workspace = {readiness?:Partial<Readiness>;seeds:string[];idea_query:string;direction?:Direction|null;priority:string[];has_draft:boolean;version: number; sources: Source[]; selected_dois: string[]; warnings: string[]; sciencedirect_configured: boolean};
type DocumentResult = {filename:string; suggested_terms:string[]; message:string};

export function LiteratureResearch({projectId, onContinue, revising, onProposal, onSettings}:{onProposal:()=>void;onSettings:()=>void;projectId:string;onContinue:()=>void;revising:boolean}) {
  const path = "/projects/" + encodeURIComponent(projectId) + "/literature";
  const queryKey = "avyra.literature.query." + projectId;
  const [query, setQuery] = useState(() => { try { return localStorage.getItem(queryKey) || ""; } catch { return ""; } });
  const [data, setData] = useState<Workspace|null>(null);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [fileInfo, setFileInfo] = useState("");
  const directionKey="avyra.literature.direction."+projectId;
  const [direction,setDirection]=useState<Direction|null>(null);
  const [autoSelect,setAutoSelect]=useState(true);
  const [openOnly,setOpenOnly]=useState(false);
  const [elsevierOnly,setElsevierOnly]=useState(false);
  const [yearFrom, setYearFrom] = useState("");
  const [yearTo, setYearTo] = useState("");
  const [reload, setReload] = useState(0);
  const active = useRef(false);
  const mounted = useRef(false);
  useEffect(()=>{mounted.current=true;return ()=>{mounted.current=false;};},[]);

  useEffect(() => {
    let live = true;
    setData(null); setError("");
    request<Workspace>(path + "?query=" + encodeURIComponent(query)).then(async value => {
      if(!live)return;
      const plan=value.direction??null;
      setDirection(plan);
      if(value.seeds.length)setOpenOnly(true);
      let previous=null;
      try{previous=localStorage.getItem(directionKey);}catch{/* optional */}
      if(plan&&(!query||previous!==String(plan.version))){
        editQuery(plan.keywords);
        try{localStorage.setItem(directionKey,String(plan.version));}catch{/* optional */}
        if(query&&query!==plan.keywords)value=await request<Workspace>(path+"?query="+encodeURIComponent(plan.keywords));
      }else if(!plan&&(previous||value.idea_query)){
        editQuery(value.idea_query);
        try{localStorage.removeItem(directionKey);}catch{/* optional */}
      }
      if(live)setData(value);
    })
      .catch(e => { if(live) setError(e instanceof Error ? e.message : "Gagal memuat literatur."); });
    return () => { live = false; };
    // The query is loaded with the workspace and explicitly reranked on search.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, reload]);

  function editQuery(value:string) {
    setQuery(value);
    try { localStorage.setItem(queryKey, value); } catch { /* Browser storage is optional. */ }
  }
  function removeSource(source:Source) {
    try {
      const cached = localStorage.getItem("avyra.proposal.draft." + projectId);
      if(cached) {
        const draft = JSON.parse(cached) as {sections?:Record<string,string>};
        const marker = new RegExp("\\[S" + source.number + "\\]", "i");
        if(Object.values(draft.sections || {}).some(value => typeof value === "string" && marker.test(value))) {
          setError("Sumber masih dikutip dalam draf proposal yang belum disimpan di browser ini. Periksa draf tersebut dahulu.");
          return;
        }
      }
    } catch { setError("Draf proposal di browser tidak dapat diperiksa. Buka dan simpan proposal sebelum menghapus sumber."); return; }
    if(window.confirm("Hapus sumber ini dari riset? Sumber yang masih dikutip di proposal harus dilepas dari draf terlebih dahulu.")) {
      void run("remove",()=>request<Workspace>(path+"/remove?query="+encodeURIComponent(query),{method:"POST",body:JSON.stringify({doi:source.doi,version:data!.version})}));
    }
  }
  async function run(kind:string, operation:()=>Promise<Workspace>) {
    if(active.current) return;
    active.current = true; setPending(kind); setError(""); setNotice("");
    try {
      const result = await operation();
      setData(result);
      setNotice(kind === "search" ? "Pencarian selesai. Periksa kecocokan dan isi sumber sebelum memilih." : kind === "remove" ? "Sumber dihapus dari riset ini." : kind === "matrix" ? "Matriks tersimpan." : "Pilihan literatur tersimpan.");
    } catch(e) { setError(e instanceof Error ? e.message : "Permintaan gagal."); }
    finally { active.current = false; setPending(""); }
  }
  async function upload(file:File) {
    if(active.current) return;
    if(file.size > 5 * 1024 * 1024) { setError("Dokumen maksimal 5 MB."); return; }
    active.current = true; setPending("document"); setError(""); setNotice("");
    try {
      const response = await fetch(API_BASE_URL + path + "/document?filename=" + encodeURIComponent(file.name), {method:"POST", credentials:"include", headers:{"Content-Type":"application/octet-stream"}, body:file});
      if(!response.ok) { const payload = await response.json().catch(()=>({})); throw new Error(typeof payload.detail === "string" ? payload.detail : "Dokumen gagal dibaca."); }
      const result = await response.json() as DocumentResult;
      editQuery(result.suggested_terms.join(" ").slice(0, 300));
      setFileInfo(result.filename + " · " + result.message);
      setNotice("Kata kunci dari dokumen siap diperiksa dan disunting.");
    } catch(e) { setError(e instanceof Error ? e.message : "Dokumen gagal dibaca."); }
    finally { active.current = false; setPending(""); }
  }
  async function firstDraft(version:number){
    if(active.current)return;
    try{
      if(localStorage.getItem("avyra.proposal.draft."+projectId)){onProposal();return;}
    }catch{onProposal();return;}
    active.current=true;setPending("draft");setError("");setNotice("");
    const generate=(confirm_cloud_data_transfer=false)=>request(path.replace(/literature$/, "proposal/generate"),{
      method:"POST",body:JSON.stringify({version,first_only:true,direction_version:direction?.version??0,confirm_cloud_data_transfer})
    });
    try{
      try{await generate();}
      catch(e){
        if((e as {status?:number}).status!==428)throw e;
        if(!window.confirm("Kirim arah TA, profil Discovery, topik, masukan dosen, dan metadata serta abstrak terpilih ke penyedia AI cloud?"))return;
        await generate(true);
      }
      if(mounted.current)onProposal();
    }catch(e){setError((e as Error).message);}
    finally{active.current=false;setPending("");}
  }
  if(!data) return <section className="panel literature-panel"><h2>Riset literatur</h2>{error ? <p role="alert">{error} <button type="button" onClick={()=>setReload(x=>x+1)}>Coba lagi</button></p> : <p>Memuat literatur...</p>}</section>;
  const guided = data.seeds.length===3;
  const selected = data.selected_dois.length;
  const invalidYears = (!!yearFrom && (Number(yearFrom)<1900 || Number(yearFrom)>2100)) || (!!yearTo && (Number(yearTo)<1900 || Number(yearTo)>2100)) || (!!yearFrom && !!yearTo && Number(yearFrom)>Number(yearTo));
  const visibleSources = data.sources.filter(s => {
    if(data.seeds.includes(s.doi))return true;
    if(guided&&!s.journal_eligible&&!s.user_provided)return false;
    if(openOnly&&s.is_open_access!==true)return false;
    if(elsevierOnly&&!s.publisher?.toLowerCase().includes("elsevier"))return false;
    if (!yearFrom && !yearTo) return true;
    if (!s.year) return false;
    return (!yearFrom || s.year >= Number(yearFrom)) && (!yearTo || s.year <= Number(yearTo));
  }).sort((a,b)=>Number(data.seeds.includes(b.doi))-Number(data.seeds.includes(a.doi))
    ||Number(data.selected_dois.includes(b.doi))-Number(data.selected_dois.includes(a.doi)));
  const open = visibleSources.filter(s=>s.is_open_access===true).length;
  const unknown = visibleSources.filter(s=>s.is_open_access==null).length;
  return <section className="panel literature-panel">
    <div className="section-kicker">LITERATURE RESEARCH</div>
    <h2>Temukan literatur yang relevan.</h2>
    <p>Mulai dari kata kunci atau unggah dokumen penelitian. Langkah ini bisa dipakai tanpa model AI.</p>
    <div className="literature-intro"><BookOpen size={19}/><span>Urutan memakai kecocokan kata pada judul dan abstrak yang tersedia. Ini bukan penilaian kualitas atau bukti isi artikel.</span></div>
    {guided&&<div className="literature-intro"><BookOpen size={19}/><div>
      <strong>{selected} artikel terpilih · target eksplorasi awal 10–15 yang relevan</strong>
      <p>Jumlah bukan bukti kebaruan. Bandingkan penelitian terdekat dan periksa artikel lengkap. Tiga artikel dasar tetap dipilih di semua filter.</p>
      {!direction&&<p>Sepakati arah di Diskusi TA untuk membuka pembuatan draf AI.</p>}
    </div></div>}
    <ReadinessEditor key={data.version} path={path} version={data.version} value={data.readiness} disabled={!!pending} onSave={value=>run("readiness",()=>request<Workspace>(path+"/readiness",{method:"PUT",body:JSON.stringify({...value,version:data.version})}))}/>
    <ImportArticles path={path} version={data.version} disabled={!!pending} onUpdate={setData}/>
    <div className="literature-inputs">
      {direction&&<details className="literature-direction"><summary>Arah TA yang disepakati</summary>
        <p>{direction.summary}</p><button type="button" className="secondary-button" disabled={!!pending} onClick={()=>editQuery(direction.keywords)}>Pulihkan kata kunci diskusi</button>
      </details>}
      <label className="literature-upload"><FileUp size={19}/><span><strong>Gunakan dokumen sebagai titik awal</strong><small>PDF teks, DOCX, atau TXT · maksimal 5 MB · diproses lokal</small></span><input aria-label="Unggah dokumen penelitian" type="file" accept=".pdf,.docx,.txt" disabled={!!pending} onChange={e=>{const file=e.target.files?.[0]; if(file)void upload(file); e.target.value="";}}/></label>
      {fileInfo && <p className="literature-file">{fileInfo}</p>}
      <label htmlFor="literature-query">Kata kunci penelitian</label>
      <p>Periksa kata kunci sebelum mencari. Kata kunci dikirim ke {guided?"OpenAlex, Semantic Scholar, dan Europe PMC":"Crossref, OpenAlex, Semantic Scholar, dan Europe PMC"}; isi dokumen tidak dikirim.</p>
      <div className="literature-years"><label htmlFor="literature-year-from">Tahun awal <small>(opsional)</small><input id="literature-year-from" type="number" min="1900" max="2100" value={yearFrom} disabled={!!pending} onChange={e=>setYearFrom(e.target.value)} placeholder="Contoh: 2020"/></label><label htmlFor="literature-year-to">Tahun akhir <small>(opsional)</small><input id="literature-year-to" type="number" min="1900" max="2100" value={yearTo} disabled={!!pending} onChange={e=>setYearTo(e.target.value)} placeholder="Contoh: 2025"/></label></div>
      <div className="literature-options">
        <label><input type="checkbox" checked={openOnly} disabled={!!pending||guided} onChange={e=>setOpenOnly(e.target.checked)}/> Open access</label>
        <label><input type="checkbox" checked={elsevierOnly} disabled={!!pending} onChange={e=>setElsevierOnly(e.target.checked)}/> Penerbit Elsevier</label>
        <label><input type="checkbox" checked={autoSelect} disabled={!!pending} onChange={e=>setAutoSelect(e.target.checked)}/> Pilih otomatis {guided?"hingga 17 artikel tambahan":"10 prioritas"} saat mencari</label>
      </div>
      <p>{guided?"Prioritas mengikuti cakupan kata kunci, kecocokan judul dan abstrak, kedekatan dengan kata kunci ide, lalu tahun terbaru. Untuk mengganti artikel, lepas satu centang dulu.":"Peringkat mengikuti kecocokan judul dan abstrak, lalu tahun terbaru."} Lu bisa mencentang sumber lain setelah pencarian. Pencarian baru memperbarui centang otomatis. Pilihan manual dan sumber yang lu batal pilih tetap diingat.</p>
      {invalidYears && <p className="literature-error" role="alert">Gunakan tahun 1900–2100; tahun awal tidak boleh lebih besar dari tahun akhir.</p>}
      <form className="literature-search" onSubmit={e=>{e.preventDefault();if(invalidYears)return;void run("search",()=>request<Workspace>(path+"/search",{method:"POST",body:JSON.stringify({query,version:data.version,auto_select:autoSelect,open_only:openOnly,elsevier_only:elsevierOnly,year_from:yearFrom?Number(yearFrom):null,year_to:yearTo?Number(yearTo):null})}));}}>
        <input id="literature-query" disabled={!!pending} value={query} onChange={e=>editQuery(e.target.value)} placeholder="Contoh: solar microgrid energy management" maxLength={300}/>
        <button className="primary-button" type="submit" disabled={!!pending||invalidYears||query.trim().length<3}>{pending==="search"?<LoaderCircle size={16} className="spin"/>:<Search size={16}/>} {pending==="search"?"Mencari...":"Cari literatur"}</button>
      </form>

    </div>
    {pending && <p role="status" className="literature-feedback"><LoaderCircle className="spin" size={15}/> {pending==="document"?"Membaca dokumen secara lokal...":pending==="search"?"Mencari sumber...":pending==="draft"?"Menyusun Bab I–III dari arah TA dan sumber terpilih…":"Menyimpan pilihan..."}</p>}
    {error && <p role="alert" className="literature-error">{error} {(/model|AI Settings|cloud|Ollama/i.test(error))&&<button type="button" onClick={onSettings}>AI Settings</button>} {/tab lain|berubah|sudah ada/i.test(error) && <button type="button" onClick={()=>setReload(x=>x+1)}>Muat ulang</button>}</p>}
    {notice && <p role="status" className="literature-feedback">{notice}</p>}
    {data.warnings.map((warning,i)=><p className="literature-warning" key={i}>{warning}</p>)}
    <div className="literature-results-heading"><div><h3>Hasil literatur</h3><p>{visibleSources.length} ditampilkan dari {data.sources.length} sumber tersimpan · {open} open access · {unknown} status akses belum diketahui · {selected} dipilih</p>{(yearFrom||yearTo)&&<p>Filter menyembunyikan sumber di luar rentang dan sumber yang tahunnya belum diketahui. Sumber pilihan tetap tersimpan.</p>}</div>{selected>0&&<a className="literature-download" onClick={()=>recordCitation(projectId, `${selected} sitasi terpilih`)} href={API_BASE_URL+path+"/citations.ris"} download><Download size={15}/> Unduh {selected} sitasi (RIS)</a>}</div>
    {visibleSources.length===0 ? <div className="literature-empty">{data.sources.length ? "Tidak ada sumber yang cocok. Coba longgarkan filter." : "Belum ada sumber. Cari dengan kata kunci yang menggambarkan topik lu."}</div> : <div className="literature-results">{visibleSources.map(source=><article className="literature-card" key={source.doi}>
      <label className="literature-card-title"><input type="checkbox" checked={data.selected_dois.includes(source.doi)} disabled={!!pending||data.seeds.includes(source.doi)} onChange={e=>{const dois=e.target.checked?[...data.selected_dois,source.doi]:data.selected_dois.filter(x=>x!==source.doi);void run("selection",()=>request<Workspace>(path+"/sources?query="+encodeURIComponent(query),{method:"PUT",body:JSON.stringify({dois,version:data.version})}));}}/><strong>[S{source.number}] {source.title||"Judul belum tersedia"}</strong></label>
      <div className="literature-card-body"><p>{source.authors||"Penulis belum tersedia"} · {source.year||"Tahun belum tersedia"} · {source.venue||"Jurnal belum tersedia"}</p>
        <div className="literature-badges">{data.seeds.includes(source.doi)&&<span className="priority-mark">Ruang Ide</span>}{data.priority?.includes(source.doi)&&<span className="priority-mark">Prioritas {data.priority.indexOf(source.doi)+1}</span>}<span>{source.is_open_access===true?"Open access":source.is_open_access===false?"Tidak teridentifikasi open access":"Akses belum diketahui"}</span><span>Kuartil belum diketahui</span><span>{source.publisher ? "Penerbit: " + source.publisher : "Penerbit belum diketahui"}</span>{(source.sources?.length ? source.sources : source.source ? [source.source] : []).filter(Boolean).map(name=><span key={name}>{name}</span>)}</div>
        {source.matched_terms?.length ? <small>Cocok dengan: {source.matched_terms.join(", ")}</small> : <small>Belum ada kecocokan kata pada judul atau abstrak yang tersedia.</small>}
        {source.abstract ? <details><summary>Lihat abstrak</summary><p>{source.abstract}</p></details> : <small>Abstrak belum tersedia; buka artikel untuk memeriksa isi.</small>}
        <div className="literature-links"><a href={"https://doi.org/"+encodeURIComponent(source.doi)} target="_blank" rel="noopener noreferrer">Buka DOI ↗</a>{source.is_open_access===true&&source.open_access_pdf?.startsWith("https://")&&<a href={source.open_access_pdf} target="_blank" rel="noopener noreferrer">Buka / unduh akses terbuka ↗</a>}<a onClick={()=>recordCitation(projectId, source.title)} href={API_BASE_URL+path+"/citations.ris?doi="+encodeURIComponent(source.doi)} download>Unduh sitasi RIS</a>{!data.seeds.includes(source.doi)&&<button type="button" disabled={!!pending} onClick={()=>removeSource(source)}>Hapus sumber</button>}</div>
        {data.selected_dois.includes(source.doi) && <CitationTrail path={path} doi={source.doi}/>}
        {data.selected_dois.includes(source.doi) && <MatrixEditor key={source.doi} source={source} disabled={!!pending} onSave={matrix=>run("matrix",()=>request<Workspace>(path+"/matrix?query="+encodeURIComponent(query),{method:"PUT",body:JSON.stringify({doi:source.doi,version:data.version,...matrix})}))}/>}
      </div>
    </article>)}</div>}
    {selected>0&&<div className="literature-offer">
      <div><h3>{data.has_draft?"Lanjutkan draf untuk bimbingan":"Siapkan bahan konsultasi pertama"}</h3>
        <p>{selected} sumber dipilih, termasuk {data.priority?.length??0} prioritas otomatis. {selected-visibleSources.filter(s=>data.selected_dois.includes(s.doi)).length} pilihan di luar filter tetap digunakan.</p>
        {!data.has_draft&&<p>Gunakan model aktif untuk menyusun Bab I–III{direction?" dari rangkuman diskusi dan referensi pilihan":" dari profil dan referensi pilihan"}. Periksa sitasi sebelum konsultasi.</p>}
      </div>
      <div>{!data.has_draft&&<button className="primary-button" type="button" disabled={!!pending||(guided&&!direction)} onClick={()=>void firstDraft(data.version)}>{pending==="draft"&&<LoaderCircle className="spin" size={15}/>}Buat draf pertama dengan AI</button>}
      <button className="secondary-button" type="button" disabled={!!pending} onClick={onProposal}>Buka Proposal Studio</button></div>
    </div>}
    <div className="literature-next"><p>Literatur yang dipilih tersimpan di riset ini dan dapat digunakan di Proposal Studio. Periksa artikel lengkap dan sesuaikan dengan masukan pembimbing.</p><button type="button" className="primary-button" onClick={onContinue} disabled={!!pending}>{revising?"Kembali ke revisi":"Lanjut ke pembimbing"} <ArrowRight size={16}/></button></div>
  </section>;
}

function MatrixEditor({source, disabled, onSave}:{source:Source;disabled:boolean;onSave:(matrix:Matrix)=>Promise<void>}) {
  const [matrix, setMatrix] = useState<Matrix>(()=>({problem:"",method:"",data:"",findings:"",limitations:"",gap:"",evidence:"",...source.matrix}));
  return <details className="literature-matrix"><summary>Matriks penelitian terdahulu</summary>
    <p>Isi berdasarkan artikel yang sudah dibaca. Kosong berarti belum tersedia; catat halaman atau bagian sebagai bukti. Celah masih perlu diverifikasi dengan literatur lain.</p>
    <div className="matrix-fields">{matrixFields.map(([key,label])=><label key={key}>{label}<textarea value={matrix[key]} maxLength={3000} placeholder="Belum tersedia" onChange={e=>setMatrix({...matrix,[key]:e.target.value})}/></label>)}</div>
    <button className="secondary-button" type="button" disabled={disabled} onClick={()=>void onSave(matrix)}>Simpan matriks</button>
  </details>;
}

function ReadinessEditor({path,version,value,disabled,onSave}:{path:string;version:number;value?:Partial<Readiness>;disabled:boolean;onSave:(value:Readiness)=>Promise<void>}) {
  const [analysis,setAnalysis]=useState<Partial<Readiness>|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [scope,setScope]=useState("");
  async function analyze(){
    setBusy(true);setError("");setAnalysis(null);
    const send=(confirm_cloud_data_transfer=false)=>request<{analysis:Partial<Readiness>;source_count:number;truncated:boolean}>(path+"/readiness/analyze",{
      method:"POST",body:JSON.stringify({version,question:data.question,confirm_cloud_data_transfer})
    });
    try{
      let result;
      try {result=await send();}
      catch(e){
        if((e as {status?:number}).status!==428)throw e;
        if(!window.confirm("Kirim pertanyaan, metadata, cuplikan abstrak dan dokumen unggahan, matriks artikel terpilih serta catatan kesiapan tersimpan ke model AI cloud?"))return;
        result=await send(true);
      }
      setAnalysis(result.analysis);
      setScope(`Memakai ${result.source_count} artikel${result.truncated?" pertama dari pilihan lu":""}. Periksa semua penanda dan klaim.`);
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  const [data,setData]=useState<Readiness>({question:"",comparison:"",supporting:"",opposing:"",feasibility:"",searches:"",next_step:"",status:"Perlu eksplorasi",...value});
  const fields:[keyof Readiness,string][]=[["question","Pertanyaan penelitian"],["comparison","Persamaan dan perbedaan penelitian terdekat"],["supporting","Bukti yang mendukung kandidat gap"],["opposing","Bukti yang menentang atau menjawab pertanyaan"],["feasibility","Kelayakan dan cara menguji"],["searches","Riwayat pencarian, tanggal, sumber dan filter"],["next_step","Langkah berikutnya"]];
  return <details className="literature-matrix"><summary>Kesiapan research gap</summary>
    <p>Catat berdasarkan sumber yang sudah lu periksa. Status dipilih oleh lu untuk konsultasi, belum membuktikan kebaruan.</p>
    <div className="matrix-fields">{fields.map(([key,label])=><label key={key}>{label}<textarea value={data[key]} maxLength={2000} disabled={disabled} onChange={e=>setData({...data,[key]:e.target.value})}/></label>)}</div>
    <label>Status <select value={data.status} disabled={disabled} onChange={e=>setData({...data,status:e.target.value})}>{["Perlu eksplorasi","Kandidat gap","Cukup untuk konsultasi","Perlu revisi"].map(x=><option key={x}>{x}</option>)}</select></label>
    <button className="secondary-button" disabled={disabled||busy||data.question.trim().length<5} onClick={()=>void analyze()}>{busy?"Menganalisis…":"Analisis dengan AI"}</button>
    {error&&<p role="alert">{error}</p>}
    {analysis&&<div className="proposal-review"><strong>Usulan AI · perlu diperiksa</strong><p>{scope}</p>{Object.entries(analysis).map(([key,value])=><p key={key}><strong>{key}</strong> {value}</p>)}<button type="button" disabled={disabled||busy} onClick={()=>{setData({...data,...analysis});setAnalysis(null);}}>Gunakan usulan untuk disunting</button></div>}
    <button className="secondary-button" disabled={disabled||busy} onClick={()=>void onSave(data)}>Simpan kesiapan</button>
  </details>;
}

function ImportArticles({path,version,disabled,onUpdate}:{path:string;version:number;disabled:boolean;onUpdate:(x:Workspace)=>void}) {
  const [doi,setDoi]=useState("");const [title,setTitle]=useState("");const [authors,setAuthors]=useState("");
  const [venue,setVenue]=useState("");const [year,setYear]=useState("");const [file,setFile]=useState<File|null>(null);
  const [busy,setBusy]=useState(false);const [notice,setNotice]=useState("");
  async function submit(e:React.FormEvent){
    e.preventDefault();setBusy(true);setNotice("");
    try {
      let text="";
      if(file){
        const result=await request<{text:string}>(path+"/import/extract?filename="+encodeURIComponent(file.name),{method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}});
        text=result.text;
        if(text.length>200000)throw new Error("Teks PDF terlalu panjang. Pisahkan dokumen sebelum mengunggah.");
      }
      const result=await request<Workspace>(path+"/import",{method:"POST",body:JSON.stringify({version,doi,title,authors,venue,year:year?Number(year):null,text})});
      onUpdate(result);setDoi("");setTitle("");setAuthors("");setVenue("");setYear("");setFile(null);setNotice("Referensi tersimpan. Pilih artikel untuk memasukkannya ke analisis.");
    } catch(e){setNotice((e as Error).message);} finally{setBusy(false);}
  }
  return <details className="literature-matrix"><summary>Tambahkan referensi yang lu temukan</summary>
    <p>Masukkan metadata dan PDF teks yang boleh lu akses. PDF diproses sebagai teks dan disimpan dalam riset ini. Periksa izin sebelum mengirim cuplikannya ke AI cloud.</p>
    <form onSubmit={e=>void submit(e)} className="matrix-fields">
      <label>DOI<input required value={doi} onChange={e=>setDoi(e.target.value)}/></label>
      <label>Judul<input required value={title} onChange={e=>setTitle(e.target.value)}/></label>
      <label>Penulis<input value={authors} onChange={e=>setAuthors(e.target.value)}/></label>
      <label>Jurnal<input value={venue} onChange={e=>setVenue(e.target.value)}/></label>
      <label>Tahun<input type="number" min="1800" max="2100" value={year} onChange={e=>setYear(e.target.value)}/></label>
      <label>PDF teks, maksimal 5 MB<input type="file" accept=".pdf" onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
      <button className="secondary-button" disabled={busy||disabled}>{busy?"Membaca…":"Simpan referensi"}</button>
    </form>{notice&&<p role="status">{notice}</p>}
  </details>;
}

function CitationTrail({path,doi}:{path:string;doi:string}) {
  const [papers,setPapers]=useState<{title:string;year:number|null;doi:string}[]>([]);
  const [loading,setLoading]=useState(false);const [notice,setNotice]=useState("");
  async function find(direction:string){
    setLoading(true);setNotice("");setPapers([]);
    try{
      const result=await request<{papers:{title:string;year:number|null;doi:string}[];message:string}>(path+"/citation-trail?doi="+encodeURIComponent(doi)+"&direction="+direction);
      setPapers(result.papers);setNotice(result.papers.length?result.message:"Belum ada artikel yang ditemukan.");
    }catch(e){setNotice((e as Error).message);}finally{setLoading(false);}
  }
  return <details><summary>Telusuri hubungan sitasi</summary>
    <p>Cari artikel yang dirujuk atau mengutip sumber ini. Tinjau kecocokannya sebelum ditambahkan.</p>
    <button type="button" disabled={loading} onClick={()=>void find("references")}>Referensi artikel</button>
    <button type="button" disabled={loading} onClick={()=>void find("citations")}>Artikel yang mengutip</button>
    {loading&&<p role="status">Mencari…</p>}{notice&&<p role="status">{notice}</p>}
    <ul>{papers.map((p,i)=><li key={i}>{p.title} · {p.year||"tahun tidak tersedia"} {p.doi&&<a href={"https://doi.org/"+encodeURIComponent(p.doi)} target="_blank" rel="noopener noreferrer">{p.doi} ↗</a>}</li>)}</ul>
  </details>;
}
