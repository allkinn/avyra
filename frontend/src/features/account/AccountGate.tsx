import { createContext, useContext, useEffect, useState } from "react";
import { API_BASE_URL } from "../../lib/api";
import "./account.css";

type Account = {id:string; name:string; email:string};
const AccountContext = createContext<Account|null>(null);
export const useAccount = () => useContext(AccountContext);
async function accountRequest(path:string, data?:object):Promise<Account> {
  let response: Response;
  try { response=await fetch(API_BASE_URL+"/account/"+path,{method:data?"POST":"GET",credentials:"include",headers:{"Content-Type":"application/json"},body:data?JSON.stringify(data):undefined}); }
  catch { throw new Error("Tidak bisa terhubung ke server Avyra. Periksa koneksi atau konfigurasi alamat API, lalu coba lagi."); }
  if(!response.ok){let message="Tidak bisa terhubung. Coba lagi.";try {const result=await response.json();if(typeof result.detail==="string")message=result.detail;} catch {} throw new Error(message);}
  return response.json();
}
export function AccountGate({children}:{children:React.ReactNode}) {
  const [account,setAccount]=useState<Account|null>(null), [checking,setChecking]=useState(true), [register,setRegister]=useState(false), [busy,setBusy]=useState(false), [error,setError]=useState("");
  const [email,setEmail]=useState(""),[password,setPassword]=useState(""),[name,setName]=useState("");
  const [beta,setBeta]=useState(false), [invite,setInvite]=useState("");
  useEffect(()=>{fetch(API_BASE_URL+"/account/beta-status",{credentials:"include"}).then(r=>r.ok?r.json():null).then(v=>setBeta(v?.enabled===true)).catch(()=>{});},[]);
  useEffect(()=>{accountRequest("me").then(setAccount).catch(()=>setAccount(null)).finally(()=>setChecking(false));},[]);
  useEffect(()=>{const handler=()=>{void accountRequest("logout",{}).then(()=>{setAccount(null);setPassword("");sessionStorage.removeItem("avyra.account.id");}).catch(()=>setError("Gagal keluar. Coba lagi."));};window.addEventListener("avyra-logout",handler);return()=>window.removeEventListener("avyra-logout",handler);},[]);
  useEffect(()=>{const expired=()=>{setAccount(null);setPassword("");sessionStorage.removeItem("avyra.account.id");setError("Sesi habis. Masuk kembali untuk melanjutkan.");};window.addEventListener("avyra-session-expired",expired);return()=>window.removeEventListener("avyra-session-expired",expired);},[]);
  if(checking)return <div className="account-page">Memuat…</div>;
  if(account) { sessionStorage.setItem("avyra.account.id", account.id); return <AccountContext.Provider value={account}>{children}</AccountContext.Provider>; }
  return <main className="account-page"><form className="account-card" onSubmit={e=>{e.preventDefault();setBusy(true);setError("");void accountRequest(register?"register":"login",register?{email,password,name,...(beta?{invite_code:invite}:{})}:{email,password}).then(async()=>{
      try { setAccount(await accountRequest("me")); }
      catch { setError("Akun berhasil diproses, tapi sesi tidak tersimpan. Pastikan Avyra dibuka dengan alamat yang sama dengan API dan cookie diizinkan, lalu masuk kembali."); setRegister(false); }
    }).catch(e=>setError(e.message)).finally(()=>setBusy(false));}}>
    <div className="account-mark"><img src="/favicon.svg" alt="" /></div><h1>{register?"Buat akun Avyra":"Selamat datang di Avyra"}</h1><p>{register?"Mulai ruang riset lu.":"Masuk untuk melanjutkan riset lu."}</p>
    {register&&<label>Nama<input value={name} onChange={e=>setName(e.target.value)} autoComplete="name" maxLength={80} required/></label>}
    {register&&beta&&<label>Kode undangan beta<input type="password" value={invite} onChange={e=>setInvite(e.target.value)} autoComplete="off" maxLength={128} required/></label>}
    <label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email" maxLength={254} required/></label>
    <label>Kata sandi<input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete={register?"new-password":"current-password"} maxLength={256} required/></label>
    {register&&<small>Gunakan kata sandi unik yang sulit ditebak.</small>}{error&&<p role="alert" className="account-error">{error}</p>}
    <button type="submit" disabled={busy}>{busy?"Memproses…":register?"Buat akun":"Masuk"}</button>
    <button type="button" className="account-switch" onClick={()=>{setRegister(!register);setError("");}}>{register?"Sudah punya akun? Masuk":"Belum punya akun? Daftar"}</button>
  </form></main>;
}
