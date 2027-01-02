/* "Open in RayCrafter" buttons on the design pages. Shared by every page; no libraries.

   RayCrafter's Help > Comparison with Zemax (web) opens this site with
   #raycrafter=<port>:<token> in the address. That fragment is never sent to a server. It is kept
   in sessionStorage (this browser tab only) and taken out of the address bar. A button then sends
   the design's path to RayCrafter's listener on this computer (127.0.0.1), which checks the token
   and downloads the file from this site itself. Without the link the download button still works
   and this one says how to get it. */
(function () {
  var STORAGE_KEY = "raycrafter-link";
  var FRAGMENT = /(?:^#|&)raycrafter=(\d{1,5}):([A-Za-z0-9_-]+)/;
  var NO_LINK_NOTE = "Open this page from RayCrafter’s Help > Comparison with Zemax (web) " +
    "to open designs directly.";

  function keepLinkFromAddress() {
    var found = FRAGMENT.exec(window.location.hash);
    if (!found) { return; }
    try { window.sessionStorage.setItem(STORAGE_KEY, found[1] + ":" + found[2]); } catch (error) { /* no storage */ }
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
  }

  function storedLink() {
    var stored = null;
    try { stored = window.sessionStorage.getItem(STORAGE_KEY); } catch (error) { return null; }
    var found = stored && /^(\d{1,5}):([A-Za-z0-9_-]+)$/.exec(stored);
    return found ? { port: found[1], token: found[2] } : null;
  }

  function openUrl(link, repoPath) {
    return "http://127.0.0.1:" + link.port + "/open?token=" + encodeURIComponent(link.token) +
      "&file=" + encodeURIComponent(repoPath);
  }

  function addButton(holder) {
    var repoPath = holder.getAttribute("data-repo-path");
    var button = document.createElement("button");
    button.type = "button";
    button.className = "download open-button";
    button.innerHTML = '<span class="download-kind">RayCrafter</span>' +
      '<span class="download-name">Open in RayCrafter</span>';
    var note = document.createElement("p");
    note.className = "open-note";
    note.setAttribute("role", "status");
    note.hidden = true;
    note.textContent = NO_LINK_NOTE;

    button.addEventListener("click", function () {
      var link = storedLink();
      if (link) {
        note.hidden = true;
        window.open(openUrl(link, repoPath), "_blank", "noopener,noreferrer");
      } else {
        note.hidden = false;
      }
    });
    holder.appendChild(button);
    holder.appendChild(note);
    holder.hidden = false;
  }

  keepLinkFromAddress();
  document.addEventListener("DOMContentLoaded", function () {
    var holders = document.querySelectorAll(".open-in-raycrafter[data-repo-path]");
    for (var index = 0; index < holders.length; index++) { addButton(holders[index]); }
  });
})();
