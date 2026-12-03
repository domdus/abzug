/* Lädt das Lucide-Sprite (MIT) einmalig in die Seite, damit <use href="#i-…">
   ohne Build-Schritt funktioniert. Keine externen Schriften, kein CDN. */
(function () {
  fetch("/assets/icons.svg", { cache: "force-cache" })
    .then((r) => (r.ok ? r.text() : Promise.reject(r.status)))
    .then((svg) => {
      const host = document.createElement("div");
      host.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
      host.innerHTML = svg;
      document.body.prepend(host);
      document.dispatchEvent(new Event("icons-ready"));
    })
    .catch((err) => console.warn("Icons nicht geladen:", err));
})();
