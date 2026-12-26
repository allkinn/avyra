import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  Activity, AlertCircle, Check, CheckCircle2, Cloud, Cpu, Eye, EyeOff,
  LoaderCircle, LockKeyhole, Plus, RefreshCw, Server, ShieldCheck,
  LogOut, Sparkles, Trash2, Wifi, WifiOff, X,
} from "lucide-react";
import { aiSettingsApi } from "./api";
import { request } from "../../lib/api";
import { ChatGPTLogin } from "./ChatGPTLogin";
import type { AIConnection, AIAssignment, AIModel, AIProvider, AIProviderInfo, AIPreferences, AIUsageSummary } from "./types";
import "./ai-settings.css";

interface Props { onClose: () => void; }

const AGENTS = [
  ["discovery", "Discovery Agent"],
  ["profile_synthesizer", "Student Profile Synthesizer"],
  ["topic_research", "Topic Research Agent"],
  ["literature_analyst", "Literature Analyst"],
  ["proposal_writer", "Proposal Writer"],
  ["academic_reviewer", "Academic Reviewer"],
  ["revision", "Revision Agent"],
] as const;

const PROVIDER_ICON: Record<AIProvider, typeof Cloud> = {
  openai: Cpu, anthropic: Activity, gemini: Cloud, deepseek: Cpu, ollama: Server, chatgpt: Sparkles,
};

const PROVIDER_KEY_URL: Partial<Record<AIProvider, string>> = {
  openai: "https://platform.openai.com/api-keys",
  anthropic: "https://console.anthropic.com/",
  gemini: "https://aistudio.google.com/",
  deepseek: "https://platform.deepseek.com/",
};

type AgentDraft = { strategy: "inherit" | "pinned"; connectionId: string; modelId: string; };

export function AISettingsPage({ onClose }: Props) {
  const [providers, setProviders] = useState<AIProviderInfo[]>([]);
  const [connections, setConnections] = useState<AIConnection[]>([]);
  const [models, setModels] = useState<AIModel[]>([]);
  const [preferences, setPreferences] = useState<AIPreferences | null>(null);
  const [usage, setUsage] = useState<AIUsageSummary | null>(null);
  const [betaQuota,setBetaQuota]=useState<{enabled:boolean;sponsored_model?:string;daily_remaining?:number;total_remaining?:number}|null>(null);
  const [ollamaAvailable, setOllamaAvailable] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [chatGPTProgress, setChatGPTProgress] = useState("");
  const [testingId, setTestingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [provider, setProvider] = useState<AIProvider>("openai");
  const [source, setSource] = useState<"managed" | "byok" | "local">("byok");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("http://127.0.0.1:11434");
  const [label, setLabel] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [agentDrafts, setAgentDrafts] = useState<Record<string, AgentDraft>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const results = await Promise.all([
        aiSettingsApi.providers(),
        aiSettingsApi.connections(),
        aiSettingsApi.models(),
        aiSettingsApi.preferences(),
        aiSettingsApi.assignments(),
        aiSettingsApi.usage(),
        aiSettingsApi.ollamaStatus().catch(()=>({available:false})),
        request<{enabled:boolean;sponsored_model?:string;daily_remaining?:number;total_remaining?:number}>("/ai/beta-quota").catch(()=>null),
      ]);
      const providerRows = results[0] as AIProviderInfo[];
      const connectionRows = results[1] as AIConnection[];
      const modelRows = results[2] as AIModel[];
      const prefs = results[3] as AIPreferences;
      const assignmentRows = results[4] as AIAssignment[];
      setProviders(providerRows);
      setConnections(connectionRows);
      setModels(modelRows);
      setPreferences(prefs);
      setUsage(results[5] as AIUsageSummary);
      setOllamaAvailable((results[6] as { available: boolean }).available);
      setBetaQuota(results[7] as typeof betaQuota);
      const drafts: Record<string, AgentDraft> = {};
      for (const [key] of AGENTS) {
        const row = assignmentRows.find((item) => item.agent_key === key);
        drafts[key] = {
          strategy: row?.selection_strategy ?? "inherit",
          connectionId: row?.provider_connection_id ?? "",
          modelId: row?.model_id ?? "",
        };
      }
      setAgentDrafts(drafts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tidak dapat memuat pengaturan AI.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const selectedProvider = providers.find((item) => item.provider === provider);
  const defaultConnection = connections.find((item) => item.id === preferences?.default_connection_id);
  const defaultModels = useMemo(
    () => models.filter((item) => item.provider === defaultConnection?.provider && (item.provider!=="chatgpt" || item.connection_id===defaultConnection.id)),
    [models, defaultConnection?.provider, defaultConnection?.id],
  );

  async function completeChatGPT(id:string){
    setSaving(true);setChatGPTProgress("Memuat model akun ChatGPT...");setError("");setNotice("");
    try{
      const result=await aiSettingsApi.testConnection(id);
      await load();
      setNotice(`ChatGPT terhubung. ${result.models.length} model ditemukan. Pilih koneksi dan model default, lalu izinkan pemrosesan cloud jika diperlukan.`);
    }catch(err){
      const message=err instanceof Error?err.message:"Daftar model belum dapat dimuat.";
      await load();setError("Login ChatGPT tersimpan, tetapi tes koneksi gagal. "+message);
    }finally{setSaving(false);setChatGPTProgress("");}
  }
  async function signOutChatGPT(connection:AIConnection){
    if(!window.confirm("Keluar dari akun ChatGPT ini? Koneksi tetap tersimpan. Pilihan model yang memakai akun ini akan dilepas sampai lu memilihnya kembali."))return;
    setSaving(true);setChatGPTProgress("Mengeluarkan akun ChatGPT...");setError("");setNotice("");
    try{
      const result=await aiSettingsApi.signOutChatGPT(connection.id);
      await load();
      if(result.revoked)setNotice("Akun ChatGPT keluar dari Avyra.");
      else setError("Akun sudah keluar dari perangkat ini, tetapi pencabutan akses di OpenAI belum terkonfirmasi. Periksa Login connections di ChatGPT Settings.");
    }catch(err){setError(err instanceof Error?err.message:"Akun ChatGPT belum bisa dikeluarkan.");}
    finally{setSaving(false);setChatGPTProgress("");}
  }

  function changeProvider(value: AIProvider) {
    setProvider(value);
    setApiKey("");
    setLabel("");
    if (value === "ollama") {
      setSource("local");
      setBaseUrl("http://127.0.0.1:11434");
    } else {
      setSource("byok");
    }
  }


  async function addConnection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    let createdLabel: string | null = null;
    try {
      const created = await aiSettingsApi.createConnection({
        provider,
        connection_type: source,
        label: label.trim() || undefined,
        ...(source === "byok" ? { api_key: apiKey.trim() } : {}),
        ...(source === "local" ? { base_url: baseUrl.trim() } : {}),
      });
      createdLabel = created.label;
      setApiKey("");
      setShowKey(false);
      const tested = await aiSettingsApi.testConnection(created.id);
      setNotice("Koneksi " + created.label + " berhasil diuji. " + tested.models.length + " model terdeteksi.");
      await load();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Koneksi provider belum berhasil ditambahkan.";
      if (createdLabel) await load();
      setError(createdLabel ? `Koneksi ${createdLabel} tersimpan, tetapi tes gagal. ${message}` : message);
    } finally {
      setSaving(false);
    }
  }

  async function testConnection(connection: AIConnection) {
    setTestingId(connection.id);
    setError("");
    setNotice("");
    try {
      const result = await aiSettingsApi.testConnection(connection.id);
      setNotice(connection.label + ": " + result.models.length + " model tersedia.");
      await load();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Tes koneksi gagal.";
      await load();
      setError(message);
    } finally {
      setTestingId(null);
    }
  }

  async function removeConnection(connection: AIConnection) {
    if (!window.confirm("Hapus koneksi " + connection.label + "? Penugasan agent yang memakai koneksi ini akan kembali ke default.")) return;
    setSaving(true);
    try {
      await aiSettingsApi.deleteConnection(connection.id);
      setNotice("Koneksi " + connection.label + " dihapus.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Koneksi belum dapat dihapus.");
    } finally {
      setSaving(false);
    }
  }

  async function updatePreferences(patch: Partial<AIPreferences>) {
    if (!preferences) return;
    setSaving(true);
    setError("");
    try {
      const updated = await aiSettingsApi.updatePreferences(patch);
      setPreferences(updated);
      setNotice("Preferensi AI diperbarui.");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Preferensi tidak berhasil disimpan.";
      await load();
      setError(message);
    } finally {
      setSaving(false);
    }
  }

  async function saveDefault(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!preferences) return;
    setSaving(true);
    setError("");
    try {
      const updated = await aiSettingsApi.updatePreferences({
        default_connection_id: preferences.default_connection_id,
        default_model_id: preferences.default_model_id,
      });
      setPreferences(updated);
      setNotice("Model default berhasil disimpan.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Model default gagal disimpan.");
    } finally {
      setSaving(false);
    }
  }

  function updateAgentDraft(agentKey: string, patch: Partial<AgentDraft>) {
    setAgentDrafts((current) => ({
      ...current,
      [agentKey]: { ...(current[agentKey] ?? { strategy: "inherit", connectionId: "", modelId: "" }), ...patch },
    }));
  }

  async function saveAgent(agentKey: string) {
    const draft = agentDrafts[agentKey];
    if (!draft) return;
    setSaving(true);
    setError("");
    try {
      await aiSettingsApi.updateAssignment(agentKey, {
        selection_strategy: draft.strategy,
        provider_connection_id: draft.strategy === "pinned" ? draft.connectionId : null,
        model_id: draft.strategy === "pinned" ? draft.modelId : null,
        quality_profile: "balanced",
      });
      setNotice("Assignment untuk " + (AGENTS.find((item) => item[0] === agentKey)?.[1] ?? agentKey) + " disimpan.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Penugasan model tidak berhasil disimpan.");
    } finally {
      setSaving(false);
    }
  }

  const providerLabel = (value: string) =>
    providers.find((item) => item.provider === value)?.display_name ?? (value==="chatgpt"?"ChatGPT":""+value);

  return (
    <div className="ai-settings-overlay" role="dialog" aria-modal="true" aria-label="AI Settings">
      <section className="ai-settings-page">
        <header className="ai-settings-header">
          <div className="ai-settings-brand">
            <div className="ai-settings-mark"><Cpu size={19} /></div>
            <div>
              <div className="ai-settings-eyebrow">Avyra CONFIGURATION</div>
              <h1>AI Settings</h1>
              <p>Atur provider, model, dan kebijakan pemrosesan AI.</p>
            </div>
          </div>
          <button className="ai-close-button" type="button" onClick={onClose} aria-label="Tutup pengaturan"><X size={19} /></button>
        </header>
        {chatGPTProgress&&<div className="ai-chatgpt-progress" role="status"><LoaderCircle size={16} className="spin"/>{chatGPTProgress}</div>}
        <div className="ai-settings-content">
          {error ? <div className="ai-alert error" role="alert"><AlertCircle size={16}/><span>{error}{/Batas penggunaan ChatGPT/i.test(error)&&<> <a href="https://chatgpt.com/settings/usage" target="_blank" rel="noopener noreferrer">Kelola penggunaan</a></>}</span><button type="button" onClick={()=>setError("")}>Tutup</button></div> : null}
          {notice ? <div className="ai-alert success"><CheckCircle2 size={15} />{notice}<button type="button" onClick={() => setNotice("")}>Tutup</button></div> : null}

          {betaQuota?.enabled&&<div className="ai-managed-note"><ShieldCheck size={16}/><span>{betaQuota.sponsored_model?`AI Sponsor Beta: ${betaQuota.sponsored_model}. Sisa hari ini ${betaQuota.daily_remaining}, sisa kuota bersama ${betaQuota.total_remaining}. Berlaku otomatis jika belum memilih model pribadi. Izinkan pemrosesan cloud untuk menggunakannya.`:"AI Sponsor Beta belum dikonfigurasi. Gunakan BYOK atau fitur tanpa AI."}</span></div>}
          <section className="ai-section">
            <div className="ai-section-title">
              <div><span>01 / PROVIDERS</span><h2>Koneksi AI</h2><p>Hubungkan API key sendiri, key operator, atau Ollama lokal.</p></div>
              <div className={"ai-runtime-pill " + (ollamaAvailable ? "online" : "offline")}>
                {ollamaAvailable ? <Wifi size={13} /> : <WifiOff size={13} />}
                Ollama {ollamaAvailable ? "terdeteksi" : "offline"}
              </div>
            </div>
            <ChatGPTLogin disabled={saving||loading} onComplete={id=>void completeChatGPT(id)} onError={setError} onCancel={()=>setNotice("Login ChatGPT dibatalkan.")}/>
            {!loading && providers.length > 0 && !providers.some(item => item.provider === "deepseek") && <div className="ai-version-warning" role="status"><AlertCircle size={16}/><span>DeepSeek belum tersedia di backend yang sedang terhubung. Pastikan Avyra sudah diperbarui, lalu hentikan dan jalankan ulang backend dan frontend.</span></div>}
            <div className="ai-provider-grid">
              {providers.map((item) => {
                const Icon = PROVIDER_ICON[item.provider];
                const count = connections.filter((connection) => connection.provider === item.provider).length;
                return (
                  <button type="button" className={"ai-provider-tile " + (provider === item.provider ? "selected" : "")}
                    key={item.provider} onClick={() => changeProvider(item.provider)}>
                    <Icon size={20} /><strong>{item.display_name}</strong>
                    <small>{count ? count + " koneksi" : item.provider === "ollama" ? "Local inference" : "Cloud provider"}</small>
                  </button>
                );
              })}
            </div>

            <form className="ai-connection-form" onSubmit={addConnection}>
              <div className="ai-form-heading"><Plus size={17} /><strong>Tambah koneksi {selectedProvider?.display_name ?? provider}</strong></div>
              <div className="ai-form-grid">
                <label>Sumber credential
                  <select value={source} onChange={(event) => setSource(event.target.value as "managed" | "byok" | "local")}>
                    {provider !== "ollama" && selectedProvider?.managed_available ? <option value="managed">Avyra managed key</option> : null}
                    {provider !== "ollama" ? <option value="byok">API key sendiri (BYOK)</option> : null}
                    {provider === "ollama" ? <option value="local">Ollama lokal</option> : null}
                  </select>
                </label>
                <label>Nama koneksi (opsional)
                  <input value={label} onChange={(event) => setLabel(event.target.value)} placeholder="Misalnya akun pribadi" maxLength={120} />
                </label>
              </div>
              {source === "byok" ? <label className="ai-full-field">API key {selectedProvider?.display_name}
                <div className="ai-secret-input"><input type={showKey ? "text" : "password"} value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)} placeholder="Tempel API key di sini"
                  autoComplete="off" spellCheck={false} required minLength={8} />
                  <button type="button" onClick={() => setShowKey((value) => !value)} aria-label={showKey ? "Sembunyikan key" : "Tampilkan key"}>
                    {showKey ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
                <small>Gunakan API key dari platform provider; langganan aplikasi chat tidak otomatis mencakup API. Key disimpan terenkripsi di backend lokal. {PROVIDER_KEY_URL[provider] && <a href={PROVIDER_KEY_URL[provider]} target="_blank" rel="noopener noreferrer">Buka platform {selectedProvider?.display_name} ↗</a>}</small>
              </label> : null}
              {source === "local" ? <label className="ai-full-field">Ollama base URL
                <input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} placeholder="http://127.0.0.1:11434" required />
                <small>MVP lokal hanya mengizinkan localhost atau loopback.</small>
              </label> : null}
              {source === "managed" ? <div className="ai-managed-note"><LockKeyhole size={16} /><span>Avyra mengambil key dari environment backend. Key tidak disimpan dalam database aplikasi.</span></div> : null}
              <button className="ai-primary-button" type="submit" disabled={saving || (source === "byok" && apiKey.trim().length < 8)}>
                {saving ? <LoaderCircle size={16} className="spin" /> : <Plus size={16} />}Simpan & tes koneksi
              </button>
            </form>

            <div className="ai-connection-list"><h3>Koneksi tersimpan</h3>
              {loading ? <div className="ai-empty"><LoaderCircle className="spin" size={18} /> Memuat koneksi...</div> : null}
              {!loading && connections.length === 0 ? <div className="ai-empty">Belum ada koneksi AI. Tambahkan provider di atas.</div> : null}
              {connections.map((connection) => {
                const Icon = PROVIDER_ICON[connection.provider];
                return <article className="ai-connection-row" key={connection.id}>
                  <div className="ai-connection-icon"><Icon size={18} /></div>
                  <div className="ai-connection-info"><strong>{connection.label}</strong>
                    <small>{providerLabel(connection.provider)} · {connection.provider==="chatgpt"?"PAKET CHATGPT":connection.connection_type.toUpperCase()}</small>
                    {connection.last_test_message ? <small>{connection.last_test_message}</small> : null}
                  </div>
                  <span className={"ai-status-chip " + connection.connection_status}>{connection.connection_status}</span>
                  {connection.provider==="chatgpt"?<ChatGPTLogin connectionId={connection.id} disabled={saving} onComplete={id=>void completeChatGPT(id)} onError={setError} onCancel={()=>setNotice("Login ChatGPT dibatalkan.")}/>:null}
                  {connection.provider==="chatgpt"&&connection.connection_status!=="signed_out"?<button className="ai-icon-button" type="button" onClick={()=>void signOutChatGPT(connection)} disabled={saving} title="Keluar dari ChatGPT" aria-label="Keluar dari ChatGPT"><LogOut size={15}/></button>:null}
                  <button className="ai-icon-button" type="button" onClick={() => void testConnection(connection)}
                    disabled={testingId === connection.id || saving || connection.connection_status==="signed_out"} title="Tes koneksi">
                    {testingId === connection.id ? <LoaderCircle className="spin" size={15} /> : <RefreshCw size={15} />}
                  </button>
                  <button className="ai-icon-button danger" type="button" onClick={() => void removeConnection(connection)}
                    disabled={saving || (connection.provider==="chatgpt" && connection.connection_status!=="signed_out")} title={connection.provider==="chatgpt"&&connection.connection_status!=="signed_out"?"Keluar dulu sebelum menghapus":"Hapus koneksi"}><Trash2 size={15} /></button>
                </article>;
              })}
            </div>
          </section>

          <section className="ai-section">
            <div className="ai-section-title"><div><span>02 / MODEL ROUTING</span><h2>Pemilihan model</h2><p>Gunakan satu model default atau atur model berbeda untuk setiap agent.</p></div></div>
            <div className="ai-mode-grid">
              <label>Mode pengaturan
                <select value={preferences?.mode ?? "simple"} onChange={(event) => void updatePreferences({ mode: event.target.value as "simple" | "advanced" })} disabled={!preferences || saving}>
                  <option value="simple">Simple Mode</option><option value="advanced">Advanced Mode</option>
                </select>
              </label>
              <label>Performance mode
                <select value={preferences?.performance_mode ?? "auto"} onChange={(event) => void updatePreferences({ performance_mode: event.target.value as AIPreferences["performance_mode"] })} disabled={!preferences || saving}>
                  <option value="auto">Auto · gunakan model default</option><option value="fast">Fast</option>
                  <option value="balanced">Balanced</option><option value="quality">Best Quality</option>
                  <option value="local">Local Only · Ollama</option>
                </select>
              </label>
            </div>
            <p className="ai-footnote">Pada rilis awal, Auto/Fast/Balanced/Best Quality memakai model default yang dipilih. Pemilihan model otomatis berdasarkan benchmark kapabilitas akan dikembangkan terpisah.</p>
            <form className="ai-default-form" onSubmit={saveDefault}>
              <label>Default connection
                <select value={preferences?.default_connection_id ?? ""} onChange={(event) => {
                  setPreferences((current) => current ? { ...current, default_connection_id: event.target.value || null, default_model_id: null } : current);
                }} disabled={!preferences}>
                  <option value="">Pilih koneksi</option>
                  {connections.map((item) => <option key={item.id} value={item.id}>{item.label} · {item.connection_status}</option>)}
                </select>
              </label>
              <label>Default model
                <select value={preferences?.default_model_id ?? ""} onChange={(event) => setPreferences((current) => current ? { ...current, default_model_id: event.target.value || null } : current)} disabled={!preferences?.default_connection_id}>
                  <option value="">Pilih model setelah tes koneksi</option>
                  {defaultModels.map((model) => <option key={model.model_id} value={model.model_id}>{model.display_name}</option>)}
                </select>
              </label>
              <button className="ai-secondary-button" type="submit" disabled={saving || !preferences?.default_connection_id || !preferences.default_model_id}>
                {saving ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />}Simpan model default
              </button>
            </form>
            {preferences?.mode === "advanced" ? <div className="ai-agent-list">
              <h3>Penugasan model per agent</h3>
              {AGENTS.map(([key, title]) => {
                const draft = agentDrafts[key] ?? { strategy: "inherit" as const, connectionId: "", modelId: "" };
                const providerForAgent = connections.find((item) => item.id === draft.connectionId)?.provider;
                const available = models.filter((item) => item.provider === providerForAgent && (item.provider!=="chatgpt" || item.connection_id===draft.connectionId));
                return <article className="ai-agent-row" key={key}>
                  <div className="ai-agent-name"><Cpu size={16} /><strong>{title}</strong></div>
                  <div className="ai-agent-fields">
                    <select value={draft.strategy} onChange={(event) => updateAgentDraft(key, { strategy: event.target.value as "inherit" | "pinned" })}>
                      <option value="inherit">Ikuti model default</option><option value="pinned">Pilih model khusus</option>
                    </select>
                    {draft.strategy === "pinned" ? <>
                      <select value={draft.connectionId} onChange={(event) => updateAgentDraft(key, { connectionId: event.target.value, modelId: "" })}>
                        <option value="">Pilih koneksi</option>
                        {connections.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
                      </select>
                      <select value={draft.modelId} onChange={(event) => updateAgentDraft(key, { modelId: event.target.value })} disabled={!draft.connectionId}>
                        <option value="">Pilih model</option>
                        {available.map((item) => <option key={item.model_id} value={item.model_id}>{item.display_name}</option>)}
                      </select>
                    </> : null}
                  </div>
                  <button className="ai-icon-button" type="button" onClick={() => void saveAgent(key)}
                    disabled={saving || (draft.strategy === "pinned" && (!draft.connectionId || !draft.modelId))} title="Simpan assignment">
                    {saving ? <LoaderCircle className="spin" size={15} /> : <Check size={15} />}
                  </button>
                </article>;
              })}
            </div> : <div className="ai-managed-note"><Activity size={16} /><span>Simple Mode menggunakan model default yang lu pilih. Advanced Mode memungkinkan model berbeda untuk setiap agent.</span></div>}
          </section>

          <section className="ai-section">
            <div className="ai-section-title"><div><span>03 / PRIVACY & COST</span><h2>Privasi dan penggunaan</h2><p>Cloud tidak pernah dipakai diam-diam.</p></div></div>
            <div className="ai-policy-list">
              <label className="ai-policy-row"><span><strong>Izinkan pemrosesan cloud</strong><small>Memungkinkan data dikirim ke ChatGPT, OpenAI, Anthropic, Gemini, atau DeepSeek.</small></span>
                <input type="checkbox" checked={preferences?.cloud_allowed ?? false} onChange={(event) => void updatePreferences({ cloud_allowed: event.target.checked })} disabled={!preferences || saving || preferences.performance_mode === "local"} /></label>
              <label className="ai-policy-row"><span><strong>Minta konfirmasi setiap kali ke cloud</strong><small>Setiap permintaan cloud memerlukan persetujuan eksplisit.</small></span>
                <input type="checkbox" checked={preferences?.ask_before_cloud ?? true} onChange={(event) => void updatePreferences({ ask_before_cloud: event.target.checked })} disabled={!preferences || saving} /></label>
              <label className="ai-policy-row"><span><strong>Prioritaskan model lokal</strong><small>Preferensi; tidak mengaktifkan fallback otomatis.</small></span>
                <input type="checkbox" checked={preferences?.local_preferred ?? true} onChange={(event) => void updatePreferences({ local_preferred: event.target.checked })} disabled={!preferences || saving} /></label>
            </div>
            <div className="ai-managed-note"><ShieldCheck size={16} /><span>BYOK dienkripsi di backend. Key tidak dikembalikan ke browser. Rilis ini masih single-user lokal; isolasi credential per mahasiswa memerlukan autentikasi multi-user.</span></div>
            <div className="ai-usage-summary">
              <div><small>REQUEST · 30 HARI</small><strong>{usage?.request_count ?? "—"}</strong></div>
              <div><small>INPUT TOKENS</small><strong>{(usage?.input_tokens ?? 0).toLocaleString("id-ID")}</strong></div>
              <div><small>OUTPUT TOKENS</small><strong>{(usage?.output_tokens ?? 0).toLocaleString("id-ID")}</strong></div>
              <div><small>ESTIMASI BIAYA</small><strong>{usage?.estimated_cost == null ? "Belum tersedia" : "$" + usage.estimated_cost.toFixed(4)}</strong></div>
            </div>
            <p className="ai-footnote">Biaya hanya dihitung jika tersedia snapshot harga terverifikasi. Billing provider tetap menjadi sumber tagihan resmi. Batas budget tersimpan sebagai preferensi, belum menjadi hard spending cap pada rilis ini.</p>
          </section>

          <footer className="ai-settings-footer">
            <span>Avyra AI GATEWAY · LOCAL DEVELOPMENT</span>
            <button className="ai-secondary-button" type="button" onClick={() => void load()} disabled={loading}>
              <RefreshCw size={14} /> Refresh status
            </button>
          </footer>
        </div>
      </section>
    </div>
  );
}
