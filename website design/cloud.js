/* The production portal uses Supabase; the original localhost Python server remains usable. */
window.PFCloud = (() => {
  "use strict";
  const API = "https://gfqctpfsuegnfctsvxrw.supabase.co/functions/v1/prefile-api";
  const KEY = "sb_publishable_Ck1n5h7F06wzK7mdn7G6ow_tWMaVPuO";
  const cloud = location.protocol === "https:" && /(^|\.)vercel\.app$/.test(location.hostname);
  const STORE = "prefile.cloud.session.v1";
  const AUTH = "https://gfqctpfsuegnfctsvxrw.supabase.co/auth/v1";
  const PROD = "https://prefile-isp-project.vercel.app";
  const CALLBACK = PROD + "/auth-callback.html";
  const OAUTH = "prefile.cloud.google.pkce.v1";
  const googleSupported = cloud && location.origin === PROD && !!window.crypto?.subtle;
  const base64url = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/g,"");
  async function googleStatus() {
    if (!googleSupported) return false;
    const r = await window.fetch(AUTH + "/settings", {headers:{apikey:KEY},credentials:"omit",cache:"no-store"});
    if (!r.ok) throw Error("Cannot check Google sign-in availability.");
    const d = await r.json();
    return d.external?.google === true;
  }
  async function googleSignIn(portal) {
    if (!googleSupported) throw Error("Use the live PreFile website for Google sign-in.");
    if (!(await googleStatus())) throw Error("Google sign-in is not enabled yet.");
    if (portal !== "staff" && portal !== "customer") throw Error("Invalid portal.");
    const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));
    const challenge = base64url(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(verifier)));
    sessionStorage.setItem(OAUTH,JSON.stringify({verifier,portal,created:Date.now()}));
    const u = new URL(AUTH + "/authorize");
    u.search = new URLSearchParams({provider:"google",redirect_to:CALLBACK,scopes:"openid email profile",code_challenge:challenge,code_challenge_method:"s256",prompt:"select_account"});
    location.assign(u.toString());
  }
  async function completeGoogle() {
    if (!googleSupported || location.pathname !== "/auth-callback.html") throw Error("Open the live PreFile sign-in page.");
    const params = new URLSearchParams(location.search);
    const hash = new URLSearchParams(location.hash.slice(1));
    // Strip the code and any unexpected tokens immediately; never accept implicit-flow tokens.
    history.replaceState(null,"",location.pathname);
    let p=null;
    try {p=JSON.parse(sessionStorage.getItem(OAUTH)||"null");} catch {}
    sessionStorage.removeItem(OAUTH);
    if (params.has("error") || hash.has("error")) throw Error("Google sign-in was cancelled or could not be completed. Please try again.");
    const code = params.get("code");
    if (!code || !p || !/^[A-Za-z0-9_-]{43}$/.test(p.verifier||"") || !["customer","staff"].includes(p.portal) || typeof p.created!=="number" || Date.now()-p.created>900000 || p.created>Date.now()) throw Error("This Google sign-in request expired or was not started in this tab. Please sign in again.");
    const r = await window.fetch(AUTH+"/token?grant_type=pkce",{method:"POST",headers:{apikey:KEY,"Content-Type":"application/json"},credentials:"omit",cache:"no-store",body:JSON.stringify({auth_code:code,code_verifier:p.verifier})});
    if (!r.ok) throw Error("Google sign-in could not be verified. Please start again.");
    const s = await r.json();
    if (!s.access_token || !s.refresh_token) throw Error("Supabase did not return a valid session.");
    // Only the Edge Function's verified profile determines access. Never trust provider metadata for roles.
    const me = await raw("/api/me",{},s.access_token);
    if (!me.ok) { await raw("/api/logout",{method:"POST"},s.access_token).catch(()=>{}); throw Error("Your PreFile profile could not be verified. Please sign in again."); }
    const u = await me.json();
    const staffRole = ["officer","legal","signatory","admin"].includes(u.role);
    const customerRole = ["customer","admin"].includes(u.role);
    if ((p.portal==="staff" && !staffRole) || (p.portal==="customer" && !customerRole)) {
      await raw("/api/logout",{method:"POST"},s.access_token).catch(()=>{});
      throw Error(p.portal==="staff"?"This Google account is not authorized for the staff portal. Ask your administrator to assign the appropriate role.":"This account belongs to the staff portal. Please select Staff when signing in.");
    }
    save(s);
    return p.portal==="staff"?"staff.html":"customer.html";
  }
  let refreshing = null;
  const session = () => { try { return JSON.parse(sessionStorage.getItem(STORE) || "null"); } catch { return null; } };
  function save(s) {
    if (s && s.access_token && s.refresh_token) sessionStorage.setItem(STORE, JSON.stringify({access_token:s.access_token,refresh_token:s.refresh_token,expires_at:s.expires_at||Math.floor(Date.now()/1000)+(s.expires_in||3600)}));
    else sessionStorage.removeItem(STORE);
  }
  async function raw(path, options, token) {
    const headers = new Headers(options?.headers || {});
    headers.set("apikey", KEY);
    if (token) headers.set("Authorization", "Bearer " + token);
    return window.fetch(API + path, {...options,headers,credentials:"omit",cache:"no-store"});
  }
  async function refresh() {
    if (refreshing) return refreshing;
    const s = session(); if (!s?.refresh_token) return null;
    refreshing = (async () => {
      try {
        const r = await raw("/api/refresh", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({refresh_token:s.refresh_token})});
        if (!r.ok) { if (r.status === 401) save(null); return null; }
        const v = await r.json(); save(v.session); return session();
      } catch { return null; } finally { refreshing = null; }
    })();
    return refreshing;
  }
  async function request(path, options = {}) {
    if (!cloud) return window.fetch(path, options);
    if (!path.startsWith("/api/")) throw Error("Invalid API route");
    const login = path === "/api/login" || path === "/api/signup";
    let s = login ? null : session();
    if (s && s.expires_at <= Date.now()/1000 + 60) s = await refresh();
    let r=await raw(path,options,s?.access_token);
    if (!login && r.status===401 && s) {
      s = await refresh();
      if (s) r=await raw(path,options,s.access_token);
    }
    if (login && r.ok) { const d=await r.clone().json(); if(d.session)save(d.session); }
    if (path === "/api/logout") save(null);
    return r;
  }
  if (cloud) {
    // Confirmation links may carry an Auth token. Remove it from the URL; sign in normally.
    if (location.pathname.endsWith("/login.html") && /(?:access_token|refresh_token)=/.test(location.hash))
      history.replaceState(null,"",location.pathname+location.search);
    document.addEventListener("click", async e => {
      const a=e.target.closest?.('a[href^="/api/file?"]');
      if (!a) return;
      e.preventDefault();
      const w=window.open("about:blank", "_blank");
      if (w) { w.opener=null; w.document.body.textContent="Opening private document…"; }
      try {
        const r=await request(a.getAttribute("href"));
        if(!r.ok)throw Error((await r.json()).error||"Cannot open the document.");
        let url;
        if((r.headers.get("content-type")||"").includes("application/json")){
          url=(await r.json()).url;
          if(new URL(url).origin!=="https://gfqctpfsuegnfctsvxrw.supabase.co")throw Error("Invalid document address");
        }else if((r.headers.get("content-type")||"").includes("application/pdf")){
          url=URL.createObjectURL(await r.blob());setTimeout(()=>URL.revokeObjectURL(url),120000);
          // a blob address always gets a random name in the browser, so save the report under its real name instead
          const d=document.createElement("a");d.href=url;d.download=new URL(a.getAttribute("href"),location.href).searchParams.get("name")||"report.pdf";document.body.appendChild(d);d.click();d.remove();
          if(w)w.close();return;
        }else throw Error("Unexpected document type");
        if(w)w.location.replace(url);else location.assign(url);
      }catch(err){if(w)w.close();alert(err.message);}
    });
  }
  return {fetch:request, cloud, clear:()=>{save(null);sessionStorage.removeItem(OAUTH);},googleSupported,googleStatus,googleSignIn,completeGoogle};
})();