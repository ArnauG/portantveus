/* Cistella de la compra de Portantveus: es desa al navegador (localStorage) i es comparteix entre pàgines. */
(function () {
  var K = "pv-cistella";
  function llegir() { try { return JSON.parse(localStorage.getItem(K)) || []; } catch (e) { return []; } }
  function desar(c) {
    c = c.filter(function (x) { return x.q > 0; });
    try { localStorage.setItem(K, JSON.stringify(c)); } catch (e) {}
    pinta();
    document.dispatchEvent(new CustomEvent("cistella"));
  }
  function total() { return llegir().reduce(function (s, x) { return s + x.q; }, 0); }
  function pinta() {
    var n = total();
    document.querySelectorAll("[data-cistella-n]").forEach(function (el) { el.textContent = n; el.hidden = !n; });
  }
  window.Cistella = {
    llegir: llegir, desar: desar,
    afegir: function (slug, q) {
      var c = llegir(), x = c.filter(function (i) { return i.s === slug; })[0];
      if (x) x.q = Math.min(50, x.q + q); else c.push({ s: slug, q: q });
      desar(c);
    },
    buidar: function () { desar([]); }
  };
  window.addEventListener("storage", pinta);
  /* Previsualització local (file://): alguns navegadors (Safari) guarden una cistella diferent per a
     cada fitxer. Per això, en local, la cistella viatja a l'enllaç (?cistella=...) en canviar de pàgina. */
  if (location.protocol === "file:") {
    var m = location.search.match(/[?&]cistella=([^&]*)/);
    if (m) {
      try { localStorage.setItem(K, decodeURIComponent(m[1])); } catch (e) {}
      try { history.replaceState(null, "", location.pathname + location.hash); } catch (e) {}
    }
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest("a[href]");
      if (!a) return;
      var h = a.getAttribute("href");
      if (/^[a-z]+:|^\/\/|^#/i.test(h)) return;
      var parts = h.match(/^([^#?]*)(\?[^#]*)?(#.*)?$/);
      var resta = (parts[2] || "").replace(/^\?/, "").split("&").filter(function (x) { return x && x.indexOf("cistella=") !== 0; }).join("&");
      var q = "?" + (resta ? resta + "&" : "") + "cistella=" + encodeURIComponent(JSON.stringify(llegir()));
      a.setAttribute("href", parts[1] + q + (parts[3] || ""));
    }, true);
  }
  pinta();
  document.querySelectorAll("form[data-afegir]").forEach(function (f) {
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var q = Math.max(1, Math.min(50, parseInt(f.querySelector("input[name=q]").value, 10) || 1));
      Cistella.afegir(f.dataset.afegir, q);
      var ok = f.parentNode.querySelector("[data-afegit]");
      if (ok) { ok.hidden = false; ok.querySelector("[data-n]").textContent = q === 1 ? "1 exemplar afegit" : q + " exemplars afegits"; }
    });
  });
})();
