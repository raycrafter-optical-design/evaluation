/* Click a figure's image to see it full-window at its native size (scroll if larger).
   Click or Escape closes. Shared by every page; no libraries. */
(function () {
  var overlay = null;

  function close() {
    if (overlay) { overlay.remove(); overlay = null; document.body.classList.remove("lightbox-open"); }
  }

  function open(image) {
    close();
    overlay = document.createElement("div");
    overlay.className = "lightbox";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-label", image.alt || "Enlarged figure");
    var big = document.createElement("img");
    big.src = image.currentSrc || image.src;
    big.alt = image.alt;
    overlay.appendChild(big);
    overlay.addEventListener("click", close);
    document.body.appendChild(overlay);
    document.body.classList.add("lightbox-open");
  }

  document.addEventListener("click", function (event) {
    var image = event.target.closest && event.target.closest("figure img");
    if (image && !overlay) { open(image); }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { close(); }
  });
  document.querySelectorAll("figure img").forEach(function (image) {
    image.classList.add("zoomable");
  });
})();
