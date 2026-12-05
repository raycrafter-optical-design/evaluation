/* Tabs of the "Failures by cause" page: show one tool's section at a time. Without this script
   every section is shown, one after the other. */
(function () {
  var buttons = Array.prototype.slice.call(document.querySelectorAll(".tabbar .tab"));
  var panes = Array.prototype.slice.call(document.querySelectorAll(".toolpane"));
  if (!buttons.length) { return; }
  function show(tool) {
    buttons.forEach(function (button) {
      var on = button.getAttribute("data-tool") === tool;
      button.setAttribute("aria-selected", on ? "true" : "false");
    });
    panes.forEach(function (pane) { pane.hidden = pane.getAttribute("data-tool") !== tool; });
  }
  buttons.forEach(function (button) {
    button.addEventListener("click", function () { show(button.getAttribute("data-tool")); });
  });
  show(buttons[0].getAttribute("data-tool"));
}());
