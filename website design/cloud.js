/* The production portal uses Supabase; the original localhost Python server remains usable. */
window.PFCloud = (() => {
  "use strict";
  const API = "https://gfqctpfsuegnfctsvxrw.supabase.co/functions/v1/prefile-api";
  const KEY = "sb_publishable_Ck1n5h7F06wzK7mdn7G6ow_tWMaVPuO";
  const cloud = location.protocol === "https:" && /(^|\.)vercel\.app$/.test(location.hostname);
  const STORE = "prefile.cloud.session.v1";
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
        }else throw Error("Unexpected document type");
        if(w)w.location.replace(url);else location.assign(url);
      }catch(err){if(w)w.close();alert(err.message);}
    });
  }
  return {fetch:request, cloud, clear:()=>save(null)};
})();