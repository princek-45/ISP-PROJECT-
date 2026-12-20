/* Helpers shared by customer.html and staff.html. Everything from the server goes in through textContent, never innerHTML. */
var PF = (function () {
  function h(tag, attrs) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (k === "class") el.className = v;
      else if (k.slice(0, 2) === "on") el[k] = v;
      else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
    });
    for (var i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  }
  function add(el, kid) {
    if (kid == null || kid === false) return;
    if (Array.isArray(kid)) kid.forEach(function (k) { add(el, k); });
    else el.appendChild(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  function put(box, node) { box.replaceChildren(node); }

  function api(path, body) {
    var opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    return PFCloud.fetch(path, opt).then(function (r) {
      return r.json().then(function (d) {
        if (r.status === 401) { location.href = "login.html"; throw new Error("Please sign in."); }
        if (!r.ok) throw new Error(d.error || "Something went wrong.");
        return d;
      });
    });
  }

  function when(epoch) {
    if (!epoch) return "";
    var d = new Date(epoch * 1000), now = new Date(), days = Math.floor((new Date(now.toDateString()) - new Date(d.toDateString())) / 864e5);
    var t = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
    return days === 0 ? t : days === 1 ? "Yesterday" : days < 7 ? d.toLocaleDateString([], { weekday: "short" }) : d.toLocaleDateString([], { day: "numeric", month: "short" });
  }

  function chip(text, cls) { return h("span", { class: "chip " + (cls || text) }, text || "—"); }

  var LOGO = '<svg width="30" height="30" viewBox="0 0 34 34" aria-hidden="true"><rect width="34" height="34" rx="9" fill="#e8a33d"/><path d="M9 17.5l5.5 5.5L25 11" fill="none" stroke="#1a1204" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  function logo() {
    var a = h("a", { class: "logo", href: "index.html", "aria-label": "PreFile home" }, h("div", null, "Pre", h("span", null, "File")));
    var s = document.createElement("span"); s.innerHTML = LOGO; a.insertBefore(s.firstChild, a.firstChild);  // fixed markup above, not server data
    return a;
  }

  /* header + context strip. tabs: [[label, hash]], active: hash */
  function frame(user, kind, tabs, active, roleLabel) {
    var initials = user.name.split(/\s+/).slice(0, 2).map(function (w) { return w[0]; }).join("").toUpperCase();
    var top = h("header", { class: "top" },
      h("div", { class: "bar" }, logo(),
        h("nav", { class: "tabs", "aria-label": "Portal" }, tabs.map(function (t) {
          return h("a", { href: t[1], "aria-current": t[1] === active ? "page" : false }, t[0]);
        })),
        h("div", { class: "who" }, h("span", { class: "role " + (kind === "customer" ? "cust" : "") }, roleLabel),
          h("span", { class: "avatar", title: user.name }, initials),
          h("button", { class: "btn sm", onclick: signOut }, "Sign out"))),
      h("div", { class: "strip" }, h("p", null, kind === "customer"
        ? [h("b", null, "Customer view. "), "You see only your own case. You can upload documents, send your case for checking and read the progress. You cannot confirm, override or hand off."]
        : [h("b", null, "Staff view. "), "Staff see every case in the system, and do the confirming, reviewing and hand-off. What you can do depends on your role."])));
    return top;
  }
  function signOut() { PFCloud.fetch("/api/logout", { method: "POST" }).catch(function(){}).finally(function () { if(PFCloud.cloud)PFCloud.clear(); location.href = "login.html"; }); }

  var FOOT = "PreFile is a student project (Group 2, ISP 2026). It prepares and flags. People decide and file. Synthetic data only.";

  /* four-step bar. each: [state, title, subtitle]; state done|now|bad|todo */
  function steps(list) {
    return h("div", { class: "steps", role: "list" }, list.map(function (s, i) {
      return h("div", { class: "step " + s[0], role: "listitem" },
        h("i", null, s[0] === "done" ? "✓" : s[0] === "bad" ? "!" : i + 1),
        h("div", null, s[1], h("small", null, s[2])));
    }));
  }

  return { h: h, put: put, api: api, when: when, chip: chip, frame: frame, steps: steps, foot: FOOT, signOut: signOut };
})();
