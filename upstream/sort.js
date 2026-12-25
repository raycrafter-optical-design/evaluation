/* Reorders the unfiled rows of upstream/index.html by the menu above the table. Rows at other
   statuses stay where they are, above and below. Ties go to the other rating, then to the newest. */
(function () {
  var menu = document.getElementById("sort-unfiled");
  var rows = Array.prototype.slice.call(document.querySelectorAll("tr[data-sortable]"));
  if (!menu || !rows.length) { return; }

  var body = rows[0].parentNode;
  var firstRowAfter = rows[rows.length - 1].nextElementSibling;

  // Missing values sort last: an empty date is "oldest", a missing rank is given as `missing`.
  function rank(row, key, missing) { return Number(row.dataset[key]) || missing; }
  function byNumber(a, b) { return a.dataset.number - b.dataset.number; }
  function newest(a, b) {
    return b.dataset.found.localeCompare(a.dataset.found) || byNumber(b, a);
  }
  function simplest(a, b) { return rank(a, "complexity", 9) - rank(b, "complexity", 9); }
  function weightiest(a, b) { return rank(b, "importance", 0) - rank(a, "importance", 0); }

  var orders = {
    number: byNumber,
    found: newest,
    complexity: function (a, b) { return simplest(a, b) || weightiest(a, b) || newest(a, b); },
    importance: function (a, b) { return weightiest(a, b) || simplest(a, b) || newest(a, b); }
  };

  function apply() {
    rows.slice().sort(orders[menu.value]).forEach(function (row) {
      body.insertBefore(row, firstRowAfter);
    });
  }

  menu.addEventListener("change", apply);
  menu.parentNode.hidden = false;
  apply();  // a browser may restore the menu's choice on reload
})();
