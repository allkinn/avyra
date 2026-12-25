import { useEffect, useRef, useState } from "react";
import { ExternalLink, LoaderCircle } from "lucide-react";
import { aiSettingsApi } from "./api";

type Attempt={id:string;url:string};
export function ChatGPTLogin({connectionId, disabled, onComplete, onError, onCancel}:{connectionId?:string;disabled:boolean;onComplete:(id:string)=>void;onError:(message:string)=>void;onCancel?:()=>void}) {
  const [attempt,setAttempt]=useState<Attempt|null>(null);
  const [starting,setStarting]=useState(false);
  const [popupBlocked,setPopupBlocked]=useState(false);
  const active=useRef<string|null>(null);
  const popup=useRef<Window|null>(null);
  const mounted=useRef(true);
  const completeRef=useRef(onComplete);
  const errorRef=useRef(onError);
  const cancelRef=useRef(onCancel);
  completeRef.current=onComplete;errorRef.current=onError;cancelRef.current=onCancel;

  useEffect(()=>{
    mounted.current=true;
    return ()=>{
      mounted.current=false;
      if(active.current)void aiSettingsApi.cancelChatGPT(active.current).catch(()=>{});
      active.current=null;
      popup.current?.close();
    };
  },[]);
  useEffect(()=>{
    if(!attempt)return;
    let cancelled=false;
    let timer:number;
    const poll=async()=>{
      try{
        const result=await aiSettingsApi.chatGPTAttempt(attempt.id);
        if(cancelled)return;
        if(result.status==="complete"&&result.connection_id){
          active.current=null;setAttempt(null);popup.current?.close();popup.current=null;
          completeRef.current(result.connection_id);return;
        }
        if(result.status==="error"||result.status==="cancelled"){
          active.current=null;setAttempt(null);popup.current?.close();popup.current=null;
          if(result.status==="error")errorRef.current(result.message||"Login ChatGPT gagal.");
          else cancelRef.current?.();
          return;
        }
        timer=window.setTimeout(()=>void poll(),1200);
      }catch(err){
        if(cancelled)return;
        active.current=null;setAttempt(null);popup.current?.close();popup.current=null;
        void aiSettingsApi.cancelChatGPT(attempt.id).catch(()=>{});
        errorRef.current(err instanceof Error?err.message:"Status login tidak dapat diperiksa.");
      }
    };
    void poll();
    return ()=>{cancelled=true;window.clearTimeout(timer);};
  },[attempt]);

  async function start(){
    if(starting||disabled)return;
    setStarting(true);setPopupBlocked(false);
    popup.current=window.open("", "_blank", "popup,width=620,height=780");
    if(popup.current)popup.current.opener=null;
    try{
      const result=await aiSettingsApi.startChatGPT(connectionId);
      const url=new URL(result.authorize_url);
      if(url.protocol!=="https:"||url.hostname!=="auth.openai.com"){
        void aiSettingsApi.cancelChatGPT(result.attempt_id).catch(()=>{});
        throw new Error("Alamat login ChatGPT tidak valid.");
      }
      if(!mounted.current){void aiSettingsApi.cancelChatGPT(result.attempt_id).catch(()=>{});return;}
      active.current=result.attempt_id;setAttempt({id:result.attempt_id,url:result.authorize_url});
      if(popup.current)popup.current.location.href=result.authorize_url;
      else setPopupBlocked(true);
    }catch(err){if(active.current)void aiSettingsApi.cancelChatGPT(active.current).catch(()=>{});active.current=null;setAttempt(null);popup.current?.close();popup.current=null;errorRef.current(err instanceof Error?err.message:"Login ChatGPT belum dapat dimulai.");}
    finally{if(mounted.current)setStarting(false);}
  }
  async function cancel(){
    if(!attempt)return;
    try{
      const result=await aiSettingsApi.cancelChatGPT(attempt.id);
      if(!result.cancelled){errorRef.current("Login sudah selesai atau sedang berakhir. Perbarui daftar koneksi.");return;}
      active.current=null;setAttempt(null);popup.current?.close();popup.current=null;onCancel?.();
    }catch(err){errorRef.current(err instanceof Error?err.message:"Login belum bisa dibatalkan.");}
  }
  return <div className="chatgpt-login">
    {!connectionId&&<><strong>Gunakan paket ChatGPT</strong><p>Masuk lewat OpenAI dan izinkan penggunaan paket pada Avyra. Ketersediaan mengikuti akun dan batas paket. Token disimpan di perangkat ini.</p></>}
    {!attempt?<button type="button" className="ai-secondary-button" disabled={disabled||starting} onClick={()=>void start()}>
      {starting?<LoaderCircle size={15} className="spin"/>:<ExternalLink size={15}/>} {connectionId?"Hubungkan kembali":"Continue with ChatGPT"}
    </button>:<div className="chatgpt-pending" role="status"><LoaderCircle size={16} className="spin"/><span>Menunggu izin di browser...</span><button type="button" onClick={()=>void cancel()}>Batalkan</button></div>}
    {attempt&&popupBlocked&&<p>Browser memblokir jendela login. <a href={attempt.url} target="_blank" rel="noopener noreferrer">Buka login ChatGPT</a></p>}
    {!connectionId&&<a href="https://chatgpt.com/settings/usage" target="_blank" rel="noopener noreferrer">Kelola penggunaan ChatGPT</a>}
  </div>;
}
