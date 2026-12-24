import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, FileUp, LoaderCircle, Search } from "lucide-react";
import { API_BASE_URL, request } from "../../lib/api";
import "./literature.css";

type Source = { doi: string; number: number; title: string; authors: string; year: number | null; venue: string; abstract: string; source?: string; is_open_access?: boolean | null; oa_status?: string; open_access_pdf?: string; relevance_score?: number; matched_terms?: string[] };
type Workspace = {version: number; sources: Source[]; selected_dois: string[]; warnings: string[]; sciencedirect_configured: boolean};
type DocumentResult = {filename:string; suggested_terms:string[]; message:string};

export function LiteratureResearch({projectId, onContinue, revising}:{projectId:string;onContinue:()=>void;revising:boolean}) {
  const path = "/projects/" + encodeURIComponent(projectId) + "/literature";
  const queryKey = "avyra.literature.query." + projectId;
  const [query, setQuery] = useState(() => { try { return localStorage.getItem(queryKey) || ""; } catch { return ""; } });
  const [data, setData] = useState<Workspace|null>(null);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [fileInfo, setFileInfo] = useState("");
  const [scienceDirect, setScienceDirect] = useState(false);
  const [reload, setReload] = useState(0);
  const active = useRef(false);

  useEffect(() => {
    let live = true;
    setData(null); setError("");
    request<Workspace>(path + "?query=" + encodeURIComponent(query)).then(value => { if(live) setData(value); })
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
      setNotice(kind === "search" ? "Pencarian selesai. Periksa kecocokan dan isi sumber sebelum memilih." : kind === "remove" ? "Sumber dihapus dari riset ini." : "Pilihan literatur tersimpan.");
    } catch(e) { setError(e instanceof Error ? e.message : "Permintaan gagal."); }
    finally { active.current = false; setPending(""); }
  }
  async function upload(file:File) {
    if(active.current) return;
    if(file.size > 5 * 1024 * 1024) { setError("Dokumen maksimal 5 MB."); return; }
    active.current = true; setPending("document"); setError(""); setNotice("");
    try {
      const response = await fetch(API_BASE_URL + path + "/document?filename=" + encodeURIComponent(file.name), {method:"POST", headers:{"Content-Type":"application/octet-stream"}, body:file});
      if(!response.ok) { const payload = await response.json().catch(()=>({})); throw new Error(typeof payload.detail === "string" ? payload.detail : "Dokumen gagal dibaca."); }
      const result = await response.json() as DocumentResult;
      editQuery(result.suggested_terms.join(" ").slice(0, 300));
      setFileInfo(result.filename + " · " + result.message);
      setNotice("Kata kunci dari dokumen siap diperiksa dan disunting.");
    } catch(e) { setError(e instanceof Error ? e.message : "Dokumen gagal dibaca."); }
    finally { active.current = false; setPending(""); }
  }
  if(!data) return <section className="panel literature-panel"><h2>Riset literatur</h2>{error ? <p role="alert">{error} <button type="button" onClick={()=>setReload(x=>x+1)}>Coba lagi</button></p> : <p>Memuat literatur...</p>}</section>;
  const selected = data.selected_dois.length;
  const open = data.sources.filter(s=>s.is_open_access===true).length;
  const unknown = data.sources.filter(s=>s.is_open_access==null).length;
  return <section className="panel literature-panel">
    <div className="section-kicker">LITERATURE RESEARCH</div>
    <h2>Temukan literatur yang relevan.</h2>
    <p>Mulai dari kata kunci atau unggah dokumen penelitian. Langkah ini bisa dipakai tanpa model AI.</p>
    <div className="literature-intro"><BookOpen size={19}/><span>Urutan memakai kecocokan kata pada judul dan abstrak yang tersedia. Ini bukan penilaian kualitas atau bukti isi artikel.</span></div>
    <div className="literature-inputs">
      <label className="literature-upload"><FileUp size={19}/><span><strong>Gunakan dokumen sebagai titik awal</strong><small>PDF teks, DOCX, atau TXT · maksimal 5 MB · diproses lokal</small></span><input aria-label="Unggah dokumen penelitian" type="file" accept=".pdf,.docx,.txt" disabled={!!pending} onChange={e=>{const file=e.target.files?.[0]; if(file)void upload(file); e.target.value="";}}/></label>
      {fileInfo && <p className="literature-file">{fileInfo}</p>}
      <label htmlFor="literature-query">Kata kunci penelitian</label>
      <p>Periksa kata kunci sebelum mencari. Kata kunci dikirim ke Crossref dan OpenAlex{scienceDirect ? ", serta ScienceDirect" : ""}; isi dokumen tidak dikirim.</p>
      <form className="literature-search" onSubmit={e=>{e.preventDefault();void run("search",()=>request<Workspace>(path+"/search",{method:"POST",body:JSON.stringify({query,version:data.version,use_sciencedirect:scienceDirect})}));}}>
        <input id="literature-query" value={query} onChange={e=>editQuery(e.target.value)} placeholder="Contoh: solar microgrid energy management" maxLength={300}/>
        <button className="primary-button" type="submit" disabled={!!pending||query.trim().length<3}>{pending==="search"?<LoaderCircle size={16} className="spin"/>:<Search size={16}/>} {pending==="search"?"Mencari...":"Cari literatur"}</button>
      </form>
      <label className="literature-check"><input type="checkbox" checked={scienceDirect} disabled={!data.sciencedirect_configured||!!pending} onChange={e=>setScienceDirect(e.target.checked)}/> Sertakan ScienceDirect</label>
      {!data.sciencedirect_configured && <small className="literature-hint">ScienceDirect opsional; perlu API key backend dan hak akses institusi yang sesuai.</small>}
    </div>
    {pending && <p role="status" className="literature-feedback"><LoaderCircle className="spin" size={15}/> {pending==="document"?"Membaca dokumen secara lokal...":pending==="search"?"Mencari sumber...":"Menyimpan pilihan..."}</p>}
    {error && <p role="alert" className="literature-error">{error} {error.includes("tab lain") && <button type="button" onClick={()=>setReload(x=>x+1)}>Muat ulang</button>}</p>}
    {notice && <p role="status" className="literature-feedback">{notice}</p>}
    {data.warnings.map((warning,i)=><p className="literature-warning" key={i}>{warning}</p>)}
    <div className="literature-results-heading"><div><h3>Hasil literatur</h3><p>{data.sources.length} sumber tersimpan · {open} open access · {unknown} status akses belum diketahui · {selected}/15 dipilih</p></div></div>
    {data.sources.length===0 ? <div className="literature-empty">Belum ada sumber. Cari dengan kata kunci yang menggambarkan topik lu.</div> : <div className="literature-results">{data.sources.map(source=><article className="literature-card" key={source.doi}>
      <label className="literature-card-title"><input type="checkbox" checked={data.selected_dois.includes(source.doi)} disabled={!!pending||(!data.selected_dois.includes(source.doi)&&selected>=15)} onChange={e=>{const dois=e.target.checked?[...data.selected_dois,source.doi]:data.selected_dois.filter(x=>x!==source.doi);void run("selection",()=>request<Workspace>(path+"/sources?query="+encodeURIComponent(query),{method:"PUT",body:JSON.stringify({dois,version:data.version})}));}}/><strong>[S{source.number}] {source.title||"Judul belum tersedia"}</strong></label>
      <div className="literature-card-body"><p>{source.authors||"Penulis belum tersedia"} · {source.year||"Tahun belum tersedia"} · {source.venue||"Jurnal belum tersedia"}</p>
        <div className="literature-badges"><span>{source.is_open_access===true?"Open access":source.is_open_access===false?"Tidak teridentifikasi open access":"Akses belum diketahui"}</span><span>Kuartil belum diketahui</span>{source.source && <span>{source.source}</span>}</div>
        {source.matched_terms?.length ? <small>Cocok dengan: {source.matched_terms.join(", ")}</small> : <small>Belum ada kecocokan kata pada judul atau abstrak yang tersedia.</small>}
        {source.abstract ? <details><summary>Lihat abstrak</summary><p>{source.abstract}</p></details> : <small>Abstrak belum tersedia; buka artikel untuk memeriksa isi.</small>}
        <div className="literature-links"><a href={"https://doi.org/"+encodeURIComponent(source.doi)} target="_blank" rel="noopener noreferrer">Buka DOI ↗</a>{source.is_open_access===true&&source.open_access_pdf?.startsWith("https://")&&<a href={source.open_access_pdf} target="_blank" rel="noopener noreferrer">Akses terbuka ↗</a>}<button type="button" disabled={!!pending} onClick={()=>removeSource(source)}>Hapus sumber</button></div>
      </div>
    </article>)}</div>}
    <div className="literature-next"><p>Literatur yang dipilih tersimpan di riset ini dan dapat digunakan di Proposal Studio. Periksa artikel lengkap dan sesuaikan dengan masukan pembimbing.</p><button type="button" className="primary-button" onClick={onContinue} disabled={!!pending}>{revising?"Kembali ke revisi":"Lanjut ke pembimbing"} <ArrowRight size={16}/></button></div>
  </section>;
}
