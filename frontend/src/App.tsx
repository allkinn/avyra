import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, Lightbulb, BookOpen, Check, CheckCircle2, ChevronRight, ClipboardCheck, FileText, UserRound, LoaderCircle, MessageCircle, Menu, PanelLeftOpen, PanelLeftClose, Plus, RefreshCw, Send, Settings, ShieldCheck, Sparkles, X } from "lucide-react";
import { ProposalStudio } from "./features/proposal/ProposalStudio";
import { ProjectList, ProjectDialog, type ProjectAction } from "./ProjectList";
import { api, request } from "./lib/api";
import { AISettingsPage } from "./features/ai-settings/AISettingsPage";
import { ProfileDialog, readProfileName } from "./features/profile/LocalProfile";
import { IdeaRoom } from "./features/IdeaRoom";
import { Discussion } from "./features/Discussion";
import { useAccount } from "./features/account/AccountGate";
import { CitationHistory } from "./features/profile/CitationHistory";
import { AIText } from "./components/AIText";
import { LiteratureResearch } from "./features/literature/LiteratureResearch";
import type { AcademicProfileSummary, ApiHealth, DiscoveryState, ResearchProject, SupervisorReview } from "./types";

type View = "discovery" | "ideas" | "discussion" | "literature" | "supervisor" | "proposal";
type DiscoverySuggestion = {field:string;source:string;value:string};
const discoveryNames:Record<string,string> = {interests:"Minat",skills:"Pengalaman",method_preference:"Metode",facilities:"Fasilitas",budget:"Anggaran",timeline:"Waktu",constraints:"Kendala"};
const stageLabel: Record<string,string> = { discovery:"Discovery",topic_exploration:"Eksplorasi topik",topic_validation:"Validasi topik",awaiting_supervisor:"Menunggu pembimbing",supervisor_revision:"Perlu revisi",topic_approved:"Topik disetujui",proposal_drafting:"Penyusunan proposal",proposal_review:"Review proposal",completed:"Selesai" };

type DraftField = "message" | "topic" | "feedback" | "revision" | "decision";
const draftKey=(id:string,field:DraftField)=>`avyra.draft.${id}.${field}`;
function readDraft(id:string,field:DraftField):string|null {
  try{return localStorage.getItem(draftKey(id,field));}catch{return null;}
}
function writeDraft(id:string,field:DraftField,value:string){
  try{if(value)localStorage.setItem(draftKey(id,field),value);else localStorage.removeItem(draftKey(id,field));}catch{/* Editing still works when browser storage is unavailable. */}
}
function clearDrafts(id:string){
  for(const field of ["message","topic","feedback","revision","decision"] as const)writeDraft(id,field,"");
  try{localStorage.removeItem("avyra.proposal.draft."+id);localStorage.removeItem("avyra.literature.query."+id);localStorage.removeItem("avyra.literature.direction."+id);localStorage.removeItem("avyra.view."+id);}catch{/* Browser storage is optional. */}
}

export default function App() {
  const account=useAccount();
  const [health,setHealth]=useState<ApiHealth|null>(null);
  const [profile,setProfile]=useState<AcademicProfileSummary|null>(null);
  const [projects,setProjects]=useState<ResearchProject[]>([]);
  const [project,setProject]=useState<ResearchProject|null>(null);
  const [discovery,setDiscovery]=useState<DiscoveryState|null>(null);
  const [suggestions,setSuggestions]=useState<DiscoverySuggestion[]>([]);
  const [suggestionNotice,setSuggestionNotice]=useState("");
  const [reviews,setReviews]=useState<SupervisorReview[]>([]);
  const [view,setView]=useState<View>("discovery");
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [topicBrief,setTopicBrief]=useState("");
  const [topicAssessment,setTopicAssessment]=useState("");
  const [checkingTopic,setCheckingTopic]=useState(false);
  const [feedback,setFeedback]=useState("");
  const [revisionSummary,setRevisionSummary]=useState("");
  const [decision,setDecision]=useState<"changes_requested"|"approved">("changes_requested");
  const [error,setError]=useState("");
  const [showAISettings,setShowAISettings]=useState(false);
  const [showProfile,setShowProfile]=useState(false);
  const [profileName,setProfileName]=useState(readProfileName);

  const [action,setAction]=useState<ProjectAction|null>(null);
  const [useAI,setUseAI]=useState(false);
  const chatBox=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const box=chatBox.current;
    if(!box)return;
    const latestMessage=()=>{box.scrollTop=box.scrollHeight;};
    latestMessage();
    const observer=new ResizeObserver(latestMessage);
    observer.observe(box);
    return ()=>observer.disconnect();
  },[discovery,view]);

  const refreshProjects=useCallback(async()=>{const rows=await api.projects();setProjects(rows);return rows;},[]);
  useEffect(()=>{
    if(!project || view!=="discovery" || discovery?.completed){setSuggestions([]);return;}
    let active=true;
    request<DiscoverySuggestion[]>(`/projects/${encodeURIComponent(project.id)}/discovery/suggestions`)
      .then(items=>{if(active)setSuggestions(items);}).catch(()=>{if(active)setSuggestions([]);});
    return ()=>{active=false;};
  },[project?.id,view,discovery?.completed]);
  const openProject=useCallback(async(row:ResearchProject)=>{
    const [chat,rounds]=await Promise.all([api.discovery(row.id),api.supervisorReviews(row.id)]);
    localStorage.setItem("avyra.active",row.id);
    setTopicAssessment("");setSuggestionNotice("");setMessage(readDraft(row.id,"message")??"");setFeedback(readDraft(row.id,"feedback")??"");setRevisionSummary(readDraft(row.id,"revision")??"");setDecision(readDraft(row.id,"decision")==="approved"?"approved":"changes_requested");setUseAI(false);
    setProject(row);setTopicBrief(readDraft(row.id,"topic")??row.topic_brief??"");
    setDiscovery(chat);setReviews(rounds);
    const savedView=localStorage.getItem("avyra.view."+row.id);
    if(savedView && ["discovery","discussion","literature","proposal"].includes(savedView))setView(savedView as View);
    else if(["awaiting_supervisor","supervisor_revision","topic_approved"].includes(row.current_stage))setView("supervisor");
    else if(["proposal_drafting","proposal_review","completed"].includes(row.current_stage))setView("proposal");
    else setView(row.current_stage==="topic_exploration"||row.current_stage==="topic_validation"?"ideas":"discovery");
  },[]);
  useEffect(()=>{if(project)try{localStorage.setItem("avyra.view."+project.id,view);}catch{/* optional */}},[project?.id,view]);
  async function select(row:ResearchProject){
    if(row.id===project?.id||busy)return;
    setBusy(true);setError("");
    try{await openProject(row);}
    catch(e){setError(e instanceof Error?e.message:"Riset tidak bisa dibuka.");}
    finally{setBusy(false);}
  }
  const load=useCallback(async()=>{
    setLoading(true);setError("");
    try{
      const [h,profiles,rows]=await Promise.all([api.health(),api.profiles(),api.projects()]);
      setHealth(h);setProfile(profiles.find(x=>x.profile_id==="fisika-elektronika-instrumentasi")??profiles[0]??null);
      setProjects(rows);
      if(rows.length)await openProject(rows.find(p=>p.id===localStorage.getItem("avyra.active"))??rows[0]);else{setProject(null);setDiscovery(null);setReviews([]);}
    }catch(e){setHealth(null);setError(e instanceof Error?e.message:"Gagal memuat Avyra.");}
    finally{setLoading(false);}
  },[openProject]);
  useEffect(()=>{void load();},[load]);
  const [projectsOpen,setProjectsOpen]=useState(false);
  const [sidebarCollapsed,setSidebarCollapsed]=useState(()=>localStorage.getItem("avyra.sidebar.collapsed")==="true");
  const [profileMenu,setProfileMenu]=useState(false);
  const [showCitationHistory,setShowCitationHistory]=useState(false);
  const latest=reviews[reviews.length-1];
  async function saveProject(change:ProjectAction,title:string){
    setBusy(true);setError("");
    try{
      if(change.kind==="create"){
        const row=await api.createProject(profile?.profile_id??"fisika-elektronika-instrumentasi",title);
        setProjects([row,...projects]);
        setAction(null);
        await openProject(row);
        setView(change.entry??"discovery");
      }else if(change.kind==="rename"){
        const row=await api.renameProject(change.row.id,title);
        setProjects([row,...projects.filter(p=>p.id!==row.id)]);
        if(project?.id===row.id)setProject(row);
      }else if(change.kind==="delete"){
        await api.deleteProject(change.row.id);
        clearDrafts(change.row.id);
        const remaining=projects.filter(p=>p.id!==change.row.id);
        setProjects(remaining);
        if(project?.id===change.row.id){
          setProject(null);setDiscovery(null);setReviews([]);setView("discovery");
          localStorage.removeItem("avyra.active");
          if(remaining.length)await select(remaining[0]);
        }
      }
    }finally{setBusy(false);}
  }
  async function chatTurn(field?:string){
    if(!project||!discovery||busy||(!field&&!message.trim()))return;
    setBusy(true);setError("");
    try{
      const send=(confirmed=false)=>api.sendDiscoveryMessage(project.id,message.trim(),discovery.current_field,useAI,confirmed);
      let next:DiscoveryState;
      try{next=field?await api.revisit(project.id,field):await send();}
      catch(e){
        if(field||!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
        if(!window.confirm("Kirim pesan ini, lima pesan terakhir, dan profil Discovery ke penyedia cloud pilihan lu?"))return;
        next=await send(true);
      }
      setDiscovery(next);setSuggestions(items=>items.filter(item=>!next.student_context[item.field]));if(next.completed)setView("ideas");if(!field){setMessage("");writeDraft(project.id,"message","");}
      const updated=await api.project(project.id);setProject(updated);await refreshProjects();
    }catch(e){setError(e instanceof Error?e.message:"Pesan gagal disimpan.");}
    finally{setBusy(false);}
  }
  async function acceptDiscoverySuggestion(suggestion:DiscoverySuggestion){
    if(!project||busy)return;
    setBusy(true);setError("");
    try{
      const next=await request<DiscoveryState>(`/projects/${encodeURIComponent(project.id)}/discovery/suggestions/apply`,{method:"POST",body:JSON.stringify(suggestion)});
      setDiscovery(next);setSuggestions(items=>items.filter(item=>item.field!==suggestion.field));setProject(await api.project(project.id));
    }catch(e){setError(e instanceof Error?e.message:"Usulan belum dapat disimpan.");}
    finally{setBusy(false);}
  }
  async function analyzeDiscussionForDiscovery(){
    if(!project||busy)return;
    setBusy(true);setError("");setSuggestionNotice("");
    const path=`/projects/${encodeURIComponent(project.id)}/discovery/suggestions/from-discussion`;
    const run=(confirmed=false)=>request<DiscoverySuggestion[]>(path,{method:"POST",body:JSON.stringify({confirm_cloud_data_transfer:confirmed})});
    try{
      let found:DiscoverySuggestion[];
      try{found=await run();}catch(e){
        if(!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
        if(!window.confirm("Kirim cuplikan hingga lima pesan terakhir yang lu tulis di Diskusi TA ke penyedia AI untuk mencari kutipan profil?"))return;
        found=await run(true);
      }
      setSuggestions(items=>[...items.filter(item=>item.source!=="discussion_quote"),...found]);
      setSuggestionNotice(found.length?"Periksa kutipan berikut sebelum menyimpan.":"Belum ada kutipan yang bisa diusulkan dari lima pesan terakhir.");
    }catch(e){setError(e instanceof Error?e.message:"Diskusi belum dapat dianalisis.");}
    finally{setBusy(false);}
  }
  async function checkTopic(){
    if(!project||busy||topicBrief.trim().length<20)return;
    setBusy(true);setCheckingTopic(true);setError("");setTopicAssessment("");
    const run=(confirm_cloud_data_transfer=false)=>request<{assessment:string}>("/projects/"+encodeURIComponent(project.id)+"/check-topic",{method:"POST",body:JSON.stringify({topic_brief:topicBrief,confirm_cloud_data_transfer})});
    try{
      let result;
      try{result=await run();}
      catch(e){
        if(!(e instanceof Error)||!("status" in e)||e.status!==428)throw e;
        if(!window.confirm("Kirim ringkasan topik dan profil riset ke penyedia AI cloud pilihan lu?"))return;
        result=await run(true);
      }
      setTopicAssessment(result.assessment);
    }catch(e){setError(e instanceof Error?e.message:"Pemeriksaan topik gagal.");}
    finally{setBusy(false);setCheckingTopic(false);}
  }
  async function submitTopic(event:FormEvent){
    event.preventDefault();if(!project||busy)return;setBusy(true);setError("");
    try{await api.submitTopic(project.id,topicBrief);writeDraft(project.id,"topic","");const updated=await api.project(project.id);setProject(updated);setView("supervisor");setReviews(await api.supervisorReviews(project.id));await refreshProjects();}
    catch(e){setError(e instanceof Error?e.message:"Usulan gagal diajukan.");}
    finally{setBusy(false);}
  }
  async function saveFeedback(event:FormEvent){
    event.preventDefault();if(!project||busy)return;setBusy(true);setError("");
    try{await api.recordSupervisorReview(project.id,feedback,decision);writeDraft(project.id,"feedback","");writeDraft(project.id,"decision","");setFeedback("");setDecision("changes_requested");const updated=await api.project(project.id);setProject(updated);setReviews(await api.supervisorReviews(project.id));setView("supervisor");await refreshProjects();}
    catch(e){setError(e instanceof Error?e.message:"Catatan gagal disimpan.");}
    finally{setBusy(false);}
  }
  async function resubmit(event:FormEvent){
    event.preventDefault();if(!project||!latest||busy)return;setBusy(true);setError("");
    try{await api.resubmitAfterRevision(project.id,latest.id,revisionSummary);writeDraft(project.id,"revision","");setRevisionSummary("");const updated=await api.project(project.id);setProject(updated);setReviews(await api.supervisorReviews(project.id));await refreshProjects();}
    catch(e){setError(e instanceof Error?e.message:"Revisi gagal dikirim ulang.");}
    finally{setBusy(false);}
  }
  async function reopenTopic(){
    if(!project||busy)return;
    if(!window.confirm("Buka kembali usulan topik? Persetujuan sebelumnya tidak lagi berlaku untuk tahap berikutnya. Riwayat pembimbing dan draf proposal tetap tersimpan."))return;
    setBusy(true);setError("");
    try{await api.reopenTopic(project.id);const updated=await api.project(project.id);await openProject(updated);setView("supervisor");await refreshProjects();}
    catch(e){setError(e instanceof Error?e.message:"Usulan belum bisa dibuka ulang.");}
    finally{setBusy(false);}
  }
  async function beginProposal(){
    if(!project||busy)return;setBusy(true);setError("");
    try{await api.startProposal(project.id);const updated=await api.project(project.id);setProject(updated);setView("proposal");await refreshProjects();}
    catch(e){setError(e instanceof Error?e.message:"Proposal belum dapat dimulai.");}
    finally{setBusy(false);}
  }
  const tabs = [
    ["discovery", "Discovery", MessageCircle],
    ["ideas", "Ruang Ide", Lightbulb],
    ["discussion", "Diskusi TA", Sparkles],
    ["literature", "Literatur", BookOpen],
    ["supervisor", "Pembimbing", ClipboardCheck],
    ["proposal", "Proposal", FileText],
  ] as const;
  useEffect(()=>{
    const close=(e:KeyboardEvent)=>{if(e.key==="Escape")setProjectsOpen(false);};
    if(projectsOpen)window.addEventListener("keydown",close);
    return ()=>window.removeEventListener("keydown",close);
  },[projectsOpen]);

  return <div className={"app-shell"+(sidebarCollapsed?" sidebar-collapsed":"")}>
    {projectsOpen&&<button className="drawer-shade" aria-label="Tutup daftar riset" onClick={()=>setProjectsOpen(false)}/>}
    <div className="sidebar-rail" aria-label="Sidebar ringkas">
      <button type="button" className="rail-toggle" aria-label="Buka sidebar" title="Buka sidebar" aria-controls="research-sidebar" aria-expanded={!sidebarCollapsed} onClick={()=>{setSidebarCollapsed(false);localStorage.setItem("avyra.sidebar.collapsed","false");}}>
        <img src="/favicon.svg" alt=""/><PanelLeftOpen className="rail-toggle-icon" size={21}/>
      </button>
      <button type="button" className="rail-action" aria-label="Buat riset baru" title="Buat riset baru" disabled={busy||loading} onClick={()=>setAction({kind:"create"})}><Plus size={19}/></button>
      <div className="rail-spacer"/>
      <button type="button" className="rail-action" aria-label="AI Settings" title="AI Settings" onClick={()=>setShowAISettings(true)}><Settings size={19}/></button>
      <button type="button" className="rail-profile" aria-label="Buka menu profil" title="Buka menu profil" onClick={()=>{setSidebarCollapsed(false);setProfileMenu(true);localStorage.setItem("avyra.sidebar.collapsed","false");}}><span className="profile-avatar">{(account?.name||profileName)?.charAt(0).toLocaleUpperCase("id-ID")||<UserRound size={17}/>}</span></button>
    </div>
    <aside id="research-sidebar" className={"sidebar"+(projectsOpen?" open":"")}>
      <a className="brand" href="/" aria-label="Avyra home"><span className="brand-mark"><img src="/favicon.svg" alt="" /></span><span><strong>Avyra</strong></span></a>
      <button className="drawer-close icon-button" aria-label="Tutup menu" onClick={()=>setProjectsOpen(false)}><X size={18}/></button>
      <button type="button" className="sidebar-collapse icon-button" aria-label="Perkecil sidebar" title="Perkecil sidebar" aria-controls="research-sidebar" aria-expanded={!sidebarCollapsed} onClick={()=>{setProfileMenu(false);setSidebarCollapsed(true);localStorage.setItem("avyra.sidebar.collapsed","true");}}><PanelLeftClose size={19}/></button>
      <div className="workspace-label">Riset saya</div>
      <ProjectList projects={projects} active={project?.id} disabled={busy||loading} select={row=>{setProjectsOpen(false);void select(row);}} edit={action=>{setProjectsOpen(false);setAction(action);}}/>
      <div className="sidebar-spacer"/>
      <div className="sidebar-bottom">
        <button type="button" className="settings-button" onClick={()=>{setProjectsOpen(false);setShowAISettings(true);}}><Settings size={15}/><span>AI Settings</span></button>
        {profileMenu&&<div className="profile-menu" role="menu">
          {!account&&<button type="button" role="menuitem" onClick={()=>{setProfileMenu(false);setShowProfile(true);}}>Profil lokal</button>}
          {import.meta.env.VITE_AVYRA_MULTIUSER === "true"&&<button type="button" role="menuitem" onClick={()=>window.dispatchEvent(new Event("avyra-logout"))}>Keluar</button>}
          <button type="button" role="menuitem" onClick={()=>{setProfileMenu(false);setShowCitationHistory(true);}}>Riwayat sitasi</button>
          <button type="button" role="menuitem" disabled={!project} onClick={()=>{setProfileMenu(false);setProjectsOpen(false);setView("literature");}}>Referensi riset ini</button>
        </div>}
        <button type="button" className="sidebar-profile" aria-expanded={profileMenu} onClick={()=>setProfileMenu(!profileMenu)} aria-label="Buka profil lokal" title="Buka profil lokal"><span className="profile-avatar">{account?.name?account.name.charAt(0).toLocaleUpperCase("id-ID"):profileName?profileName.charAt(0).toLocaleUpperCase("id-ID"):<UserRound size={17}/>}</span><span className="sidebar-profile-text"><strong>{account?.name||profileName||"Profil lu"}</strong><small>{account?.email||(profileName?"Profil lokal":"Atur nama tampilan")}</small></span><ChevronRight className="sidebar-profile-chevron" size={15}/></button>
      </div>
    </aside>
    <main className="main-area">
      <header className="topbar">
        <button className="drawer-toggle icon-button" aria-expanded={projectsOpen} aria-controls="research-sidebar" aria-label="Buka menu riset" onClick={()=>setProjectsOpen(true)}><Menu size={19}/></button>
        <div className="workspace-title">
          <h1 title={project?.title}>{project?.title??"Avyra"}</h1>
          {project&&<span>{stageLabel[project.current_stage]??project.current_stage}</span>}
        </div>
        <div className="topbar-actions">
          {project&&["awaiting_supervisor","supervisor_revision","topic_approved","proposal_drafting","proposal_review"].includes(project.current_stage)&&
            <button type="button" className="reopen-topic" disabled={busy} onClick={()=>void reopenTopic()}>Perbaiki topik</button>}
          <span className={"connection-dot"+(health?" online":"")} title={health?"API terhubung":"API offline"} role="img" aria-label={health?"API terhubung":"API offline"}/>
          <button className="icon-button" type="button" onClick={()=>void load()} disabled={loading||busy} aria-label="Muat ulang riset"><RefreshCw size={15} className={loading?"spin":""}/></button>
        </div>
      </header>
      <div className="content-wrap">
        {error?<div className="error-banner" role="alert"><span>{error}{/Batas penggunaan ChatGPT/i.test(error)&&<> <a href="https://chatgpt.com/settings/usage" target="_blank" rel="noopener noreferrer">Kelola penggunaan</a></>}</span><button type="button" onClick={()=>setError("")}>Tutup</button></div>:null}
        {!project?<section className="first-visit">
          <div className="welcome-orbit"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit-core"><Sparkles size={30}/></div></div>
          <div className="eyebrow"><span className="eyebrow-dot"/> RISET PERTAMA</div>
          <h1>Mulai dari kebutuhan lu.<br/><span>Avyra bantu lanjutkan.</span></h1>
          <p>Belum punya topik, mau cari jurnal, mendiskusikan ide, atau menyusun draf? Pilih titik awal yang cocok. Lu bisa berpindah kapan saja.</p>
          <div className="first-visit-points"><span><Check size={15}/> Mulai dari obrolan santai</span><span><Check size={15}/> Pertimbangkan skill, alat, waktu, dan budget</span><span><Check size={15}/> Siapkan draf awal untuk dibahas bersama pembimbing</span></div>
          <button type="button" className="primary-button large" onClick={()=>setAction({kind:"create",entry:"discovery"})} disabled={busy||loading}><MessageCircle size={17}/> Belum punya topik <ArrowRight size={16}/></button>
          <button type="button" className="secondary-button large" onClick={()=>setAction({kind:"create",entry:"literature"})} disabled={busy||loading}><BookOpen size={17}/> Sudah punya ide</button>
          <div className="first-visit-note"><ShieldCheck size={15}/> Tidak perlu upload dokumen di tahap awal. Dokumen baru digunakan saat memang dibutuhkan.</div>
        </section>:<>
          <nav className="stage-tabs" aria-label="Tahap riset">
            {tabs.map(([id,label,Icon])=><button key={id} type="button" aria-current={view===id?"page":undefined}
              className={view===id?"active":""} disabled={(id==="ideas"||id==="supervisor")&&!discovery?.completed}
              onClick={()=>setView(id)}><Icon size={16}/><span>{label}</span></button>)}
          </nav>
          {view==="discovery"?<section className="discovery-layout"><div className="chat-panel">
            {!discovery?.completed&&<div className="discovery-complete"><div><strong>Lengkapi dari Diskusi TA</strong><small>AI mencari kutipan dari hingga lima pesan terakhir yang lu tulis, maksimal 2.000 karakter per pesan. Periksa setiap usulan sebelum disimpan; informasi dari jurnal bukan fakta pribadi.</small>{suggestionNotice&&<span role="status">{suggestionNotice}</span>}</div><button type="button" disabled={busy} onClick={()=>void analyzeDiscussionForDiscovery()}>{busy?"Memproses...":"Cari usulan dengan AI"}</button></div>}
            {suggestions.map(s=><div className="discovery-complete" key={s.source+":"+s.field}><div><strong>{discoveryNames[s.field]??s.field} · {s.source==="discussion_quote"?"kutipan diskusi":s.source==="discussion"?"diskusi yang disepakati":"referensi terpilih"}</strong><span>{s.value}</span><small>Periksa dulu. Perubahan profil dapat meminta peninjauan ulang arah diskusi.</small></div><button type="button" disabled={busy} onClick={()=>void acceptDiscoverySuggestion(s)}>Gunakan di Discovery</button></div>)}
            <div className="chat-panel-header"><div className="chat-avatar"><Sparkles size={18}/></div><div><strong>Avyra Discovery</strong><small>Pendampingan awal · Fisika Elektronika & Instrumentasi</small></div><span className="guided-pill">{useAI?"AI":"LOKAL"}</span></div>
            <div ref={chatBox} role="log" className="chat-messages">{discovery?.messages.map(item=><div className={"chat-message "+item.role} key={item.id}>{item.role==="assistant"?<div className="message-avatar"><Sparkles size={14}/></div>:null}<div className="message-bubble"><div>{item.role==="assistant"?<AIText text={item.content}/>:item.content}</div><small>{item.role==="assistant"?"Avyra":"Lu"}</small></div></div>)}{!discovery?<div className="empty-state">Memuat percakapan...</div>:null}</div>
            {discovery?.completed?<div className="discovery-complete"><CheckCircle2 size={18}/><div><strong>Profil awal sudah terkumpul.</strong><span>Cari masalah atau telaah ide lu dengan tiga artikel terbuka.</span></div><button type="button" onClick={()=>setView("ideas")}>Ruang Ide <ArrowRight size={14}/></button></div>:<form className="chat-composer" onSubmit={e=>{e.preventDefault();void chatTurn();}}><textarea aria-label="Pesan Discovery" maxLength={4000} readOnly={busy} onKeyDown={e=>{
              if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void chatTurn();}
            }} value={message} onChange={e=>{setMessage(e.target.value);writeDraft(project.id,"message",e.target.value);}} placeholder="Ceritakan aja dengan bahasa lu sendiri..." rows={2}/><button type="submit" disabled={busy||!message.trim()} aria-label="Kirim">{busy?<LoaderCircle className="spin" size={17}/>:<Send size={17}/>}</button></form>}
            {!discovery?.completed&&<div className="chat-footnote">
              <label><input type="checkbox" checked={useAI} disabled={busy} onChange={e=>setUseAI(e.target.checked)}/> Gunakan model AI</label>
              <span>{useAI?"Draf tersimpan di browser ini. Pesan dan profil diproses sesuai AI Settings.":"Draf tersimpan di browser ini · Enter untuk kirim, Shift + Enter untuk baris baru"}</span>
            </div>}
          </div>
          <aside className="discovery-aside"><div className="panel">
            <div className="section-kicker">PROFIL RISET</div>
            <h3>{discovery?.completed?"Ringkasan jawaban":"Kenali kondisi lu dulu"}</h3>
            {[
              ["interests","Minat","Fenomena atau bidang yang bikin penasaran"],
              ["skills","Pengalaman","Praktikum, software, elektronika"],
              ["method_preference","Metode","Eksperimen, simulasi, instrumentasi"],
              ["facilities","Fasilitas","Laboratorium, alat, data"],
              ["budget","Anggaran","Batas biaya"],
              ["timeline","Waktu","Target pengerjaan"],
              ["constraints","Kendala","Hal yang perlu dihindari"],
            ].map(([key,title,hint],i)=>{
              const answer=discovery?.student_context[key];
              const current=discovery?.current_field===key;
              return <div className={"discovery-dimension "+(current?"current":"")} key={key}>
                <span>{answer?<Check size={14}/>:current?"→":"0"+(i+1)}</span>
                <div><strong>{title}</strong><small>{answer?String(answer):hint}</small></div>
                {Boolean(answer)&&["discovery","topic_exploration"].includes(project.current_stage)&&
                  <button disabled={busy} onClick={()=>{
                    if(window.confirm("Kosongkan jawaban "+title+" dan jawab ulang? Riwayat chat tetap tersimpan."))void chatTurn(key);
                  }} aria-label={"Ubah "+title}>Ubah</button>}
              </div>;
            })}
          </div><div className="local-note"><ShieldCheck size={16}/><span>Riwayat chat tersimpan di riset ini. Jawaban yang masih perlu diperjelas belum masuk profil.</span></div></aside></section>:null}
          {view==="ideas"&&discovery?.completed&&<IdeaRoom key={project.id} projectId={project.id}
            interest={String(discovery.student_context.interests||"")} onDiscuss={()=>setView("discussion")}/>}
          {view==="discussion"&&<Discussion key={project.id} projectId={project.id}
            interest={String(discovery?.student_context.interests||"")}
            onLiterature={direction=>{
              if(direction){
                try{
                  localStorage.setItem("avyra.literature.query."+project.id,direction.keywords);
                  localStorage.setItem("avyra.literature.direction."+project.id,String(direction.version));
                }catch{/* Database carries the approved direction. */}
                if(!topicBrief.trim()&&["topic_exploration","topic_validation"].includes(project.current_stage)){
                  setTopicBrief(direction.summary);writeDraft(project.id,"topic",direction.summary);
                }
              }
              setView("literature");
            }}/>}
          {view==="literature"?<LiteratureResearch onProposal={()=>setView("proposal")} onSettings={()=>setShowAISettings(true)} key={project.id} projectId={project.id} revising={project.current_stage==="supervisor_revision"} onContinue={()=>setView("supervisor")}/>:null}
          {view==="supervisor"?<section className="supervisor-layout"><div className="panel supervisor-main"><div className="section-kicker">BIMBINGAN</div><h2>Diskusi dengan pembimbing</h2><p className="muted-copy">Siapkan ringkasan usulan topik, bawa ke pembimbing, lalu catat keputusan dan masukannya di sini. Ulangi sampai pembimbing menyatakan setuju.</p>
            {project.current_stage==="supervisor_revision"&&<p><button type="button" className="secondary-button" onClick={()=>setView("literature")}><BookOpen size={15}/> Cari literatur lagi (opsional)</button></p>}
            {["topic_exploration","topic_validation"].includes(project.current_stage)?<form className="topic-brief-form" onSubmit={submitTopic}><label htmlFor="topic-brief">Ringkasan usulan topik untuk pembimbing</label><textarea id="topic-brief" value={topicBrief} maxLength={8000} readOnly={busy} onChange={e=>{setTopicBrief(e.target.value);setTopicAssessment("");writeDraft(project.id,"topic",e.target.value);}} rows={7} placeholder="Tuliskan masalah, objek/fenomena, pendekatan awal, alasan memilih topik, dan fasilitas yang mungkin digunakan."/><button className="secondary-button" type="button" onClick={()=>void checkTopic()} disabled={busy||topicBrief.trim().length<20}>{checkingTopic?<LoaderCircle className="spin" size={16}/>:<Sparkles size={16}/>} {checkingTopic?"Memeriksa...":"Periksa dengan AI"}</button>{topicAssessment&&<div className="proposal-review"><strong>Masukan AI · perlu ditinjau</strong>{"\n"}{topicAssessment}</div>}<button className="primary-button" type="submit" disabled={busy||topicBrief.trim().length<20}>{busy&&!checkingTopic?<LoaderCircle className="spin" size={16}/>:<Send size={16}/>} Ajukan ke pembimbing</button><small>Ini ringkasan ide, bukan proposal Bab I–III.</small></form>:null}
            {project.current_stage==="awaiting_supervisor"?<form className="feedback-form" onSubmit={saveFeedback}><div className="awaiting-banner"><ClipboardCheck size={17}/><div><strong>Menunggu hasil konsultasi</strong><span>Masukkan catatan pembimbing dan keputusan yang benar-benar disampaikan.</span></div></div><label htmlFor="feedback">Catatan pembimbing</label><textarea id="feedback" rows={6} value={feedback} maxLength={8000} readOnly={busy} onChange={e=>{setFeedback(e.target.value);writeDraft(project.id,"feedback",e.target.value);}} placeholder="Tempel atau tuliskan catatan pembimbing di sini..."/><label htmlFor="decision">Keputusan pembimbing</label><select id="decision" value={decision} disabled={busy} onChange={e=>{const value=e.target.value as "changes_requested"|"approved";setDecision(value);writeDraft(project.id,"decision",value);}}><option value="changes_requested">Perlu revisi / ada catatan</option><option value="approved">Topik disetujui</option></select><button className="primary-button" type="submit" disabled={busy||feedback.trim().length<3}>{busy?<LoaderCircle className="spin" size={16}/>:<CheckCircle2 size={16}/>} Simpan hasil konsultasi</button><small>Avyra hanya mencatat hasil yang lu masukkan; aplikasi tidak menghubungi pembimbing.</small></form>:null}
            {project.current_stage==="supervisor_revision"&&latest?<div className="revision-box"><div className="awaiting-banner warning"><RefreshCw size={17}/><div><strong>Topik perlu direvisi</strong><span>Catatan pembimbing putaran {latest.round_number}</span></div></div><blockquote>{latest.feedback_text}</blockquote><form onSubmit={resubmit}><label htmlFor="revision">Ringkasan perubahan yang sudah lu lakukan</label><textarea id="revision" rows={5} value={revisionSummary} maxLength={8000} readOnly={busy} onChange={e=>{setRevisionSummary(e.target.value);writeDraft(project.id,"revision",e.target.value);}} placeholder="Jelaskan perubahan sesuai catatan pembimbing..."/><button type="submit" className="primary-button" disabled={busy||revisionSummary.trim().length<3}>{busy?<LoaderCircle className="spin" size={16}/>:<Send size={16}/>} Tandai revisi selesai & ajukan ulang</button></form><small>Untuk merevisi draf per bab, buka Proposal.</small></div>:null}
            {project.current_stage==="topic_approved"?<div className="approved-state"><div className="approved-icon"><CheckCircle2 size={26}/></div><h3>Topik sudah disetujui pembimbing.</h3><p>Persetujuan dicatat berdasarkan konfirmasi yang lu masukkan. Sekarang Avyra bisa melanjutkan ke penyusunan proposal.</p><button className="primary-button" type="button" onClick={()=>void beginProposal()} disabled={busy}>{busy?<LoaderCircle className="spin" size={16}/>:<ArrowRight size={16}/>} Mulai proposal Bab I–III</button></div>:null}
            <div className="review-history"><h3>Riwayat putaran pembimbing</h3>{reviews.length===0?<p className="muted-copy">Belum ada catatan pembimbing.</p>:reviews.map(item=><article className="review-round" key={item.id}><div><strong>Putaran {item.round_number}</strong><span className={"review-status "+item.status}>{item.status==="approved"?"Disetujui":item.status==="resubmitted"?"Diajukan ulang":"Perlu revisi"}</span></div><p>{item.feedback_text}</p>{item.revision_summary?<small>Revisi mahasiswa: {item.revision_summary}</small>:null}</article>)}</div>
          </div><aside className="panel loop-aside"><div className="section-kicker">ALUR BIMBINGAN</div><h3>Tahap konsultasi</h3>{[["01","Ajukan ide","Bawa ringkasan topik ke dosen."],["02","Catat masukan","Simpan catatan dan keputusan."],["03","Perbaiki","Revisi usulan berdasarkan masukan."],["04","Ajukan ulang","Ulangi sampai ada persetujuan."],["05","Susun proposal","Draf bisa disiapkan dan direvisi selama bimbingan."]].map(([n,t,d])=><div className="loop-step" key={n}><span>{n}</span><div><strong>{t}</strong><small>{d}</small></div></div>)}</aside></section>:null}
          {view==="proposal"?<ProposalStudio key={project.id} projectId={project.id} topic={project.topic_brief} canEditTopic={["discovery","topic_exploration","topic_validation"].includes(project.current_stage)} onTopicSaved={row=>{setProject(row);setTopicBrief(row.topic_brief??"");}} onOpenSettings={()=>setShowAISettings(true)}/>:null}
        </>}
      </div>
    </main>
    {action&&<ProjectDialog action={action} projects={projects} busy={busy} close={()=>setAction(null)} save={saveProject}/>}
    {showAISettings ? <AISettingsPage onClose={() => setShowAISettings(false)} /> : null}
    {showCitationHistory&&<CitationHistory onClose={()=>setShowCitationHistory(false)}/>}
    {showProfile ? <ProfileDialog name={profileName} onClose={()=>setShowProfile(false)} onSave={setProfileName} /> : null}
  </div>;
}
