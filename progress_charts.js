/* The progress charts: draws an SVG for each chart of a <div class="progress-charts"> from the
   JSON inside it (evaluation_tools/pages/progress_section.py). Drag across a chart to zoom, on
   every chart of the block at once; hover, or focus and use the arrow keys, to read the numbers;
   "Enlarge" fills the window. Shared by every page; no libraries. */
(function () {
  "use strict";
  var SVG = "http://www.w3.org/2000/svg";
  var DAY = 86400000;
  var MARGIN = { top: 12, right: 118, bottom: 26, left: 44 };

  function element(tag, className, text) {
    var made = document.createElement(tag);
    if (className) { made.className = className; }
    if (text !== undefined) { made.textContent = text; }
    return made;
  }

  function shape(parent, tag, attributes, text) {
    var made = document.createElementNS(SVG, tag);
    Object.keys(attributes).forEach(function (name) { made.setAttribute(name, attributes[name]); });
    if (text !== undefined) { made.textContent = text; }
    parent.appendChild(made);
    return made;
  }

  function button(text, action) {
    var made = element("button", "", text);
    made.type = "button";
    made.addEventListener("click", action);
    return made;
  }

  /* The index of the last point at or before a time: a count holds until the next commit. */
  function indexAt(times, time) {
    var low = 0, high = times.length - 1;
    while (low < high) {
      var middle = Math.ceil((low + high) / 2);
      if (times[middle] <= time) { low = middle; } else { high = middle - 1; }
    }
    return low;
  }

  function niceStep(span, count) {
    var rough = span / count, power = Math.pow(10, Math.floor(Math.log(rough) / Math.LN10));
    var found = [1, 2, 5, 10].filter(function (each) { return each * power >= rough; })[0];
    return found * power;
  }

  function dayLabel(time) {
    return new Date(time).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  }

  function timeLabel(time) {
    return dayLabel(time) + ", " + new Date(time).toISOString().slice(11, 16) + " UTC";
  }

  function start(block) {
    var data = JSON.parse(block.querySelector("script").textContent);
    var full = [data.times[0], data.end];
    if (full[1] - full[0] < DAY) { full = [full[1] - DAY, full[1]]; }
    var state = { range: full, choice: {} };
    var charts = [];

    function valuesOf(chart) {
      var key = data.controls.map(function (control) { return state.choice[control.name]; }).join("/");
      return chart.views[key];
    }

    /* The unit of a chart's values: that of the option chosen in the control it names. */
    function unitOf(chart) {
      var control = data.controls.filter(function (each) { return each.name === chart.unit_of; })[0];
      if (!control) { return ""; }
      return control.options.filter(function (each) { return each[0] === state.choice[control.name]; })[0][2];
    }

    function textOf(chart, value) { return value === null ? "–" : value + unitOf(chart); }

    function drawAll() { charts.forEach(function (chart) { chart.draw(); }); fillTable(); }

    function setRange(from, to) {
      var least = DAY / 8;
      if (to - from < least) { var middle = (from + to) / 2; from = middle - least / 2; to = middle + least / 2; }
      state.range = [Math.max(full[0], from), Math.min(full[1], to)];
      drawAll();
    }

    function zoom(factor) {
      var middle = (state.range[0] + state.range[1]) / 2;
      var half = (state.range[1] - state.range[0]) * factor / 2;
      setRange(middle - half, middle + half);
    }

    /* One scale for the charts of a group, so that the tools can be compared by eye. */
    function largestOf(group) {
      var from = indexAt(data.times, state.range[0]), to = indexAt(data.times, state.range[1]);
      var largest = 0;
      data.charts.forEach(function (chart) {
        if (chart.group !== group) { return; }
        valuesOf(chart).forEach(function (values) {
          values.slice(from, to + 1).forEach(function (value) {
            if (value !== null && value > largest) { largest = value; }
          });
        });
      });
      return largest || 1;
    }

    // ------------------------------------------------------------------ the controls
    var bar = element("div", "progress-bar");
    data.controls.forEach(function (control) {
      var set = element("span", "progress-choice");
      set.setAttribute("role", "group");
      set.setAttribute("aria-label", control.label);
      state.choice[control.name] = control.options[0][0];
      control.options.forEach(function (option) {
        var made = button(option[1], function () {
          state.choice[control.name] = option[0];
          set.querySelectorAll("button").forEach(function (each) {
            each.setAttribute("aria-pressed", String(each === made));
          });
          drawAll();
        });
        made.setAttribute("aria-pressed", String(option === control.options[0]));
        set.appendChild(made);
      });
      bar.appendChild(set);
    });
    var zooms = element("span", "progress-choice");
    zooms.setAttribute("role", "group");
    zooms.setAttribute("aria-label", "Time shown");
    zooms.appendChild(button("Last 7 days", function () { setRange(full[1] - 7 * DAY, full[1]); }));
    [["+", 0.5, "Zoom in"], ["−", 2, "Zoom out"]].forEach(function (each) {
      var made = button(each[0], function () { zoom(each[1]); });
      made.setAttribute("aria-label", each[2]);
      zooms.appendChild(made);
    });
    zooms.appendChild(button("Show all", function () { setRange(full[0], full[1]); }));
    bar.appendChild(zooms);
    block.appendChild(bar);

    // -------------------------------------------------------------------- the charts
    var grid = element("div", "progress-grid");
    block.appendChild(grid);
    data.charts.forEach(function (chart) {
      var figure = element("figure", "progress-chart");
      var head = element("figcaption", "progress-head");
      head.appendChild(element("strong", "", chart.title));
      var enlarge = button("Enlarge", function () {
        var open = figure.classList.toggle("enlarged");
        document.body.classList.toggle("lightbox-open", open);
        enlarge.textContent = open ? "Close" : "Enlarge";
        chart.draw();
      });
      head.appendChild(enlarge);
      figure.appendChild(head);
      var legend = element("div", "progress-legend");
      chart.lines.forEach(function (line) {
        var entry = element("span"), key = element("i");
        key.style.borderTopColor = line.colour;
        if (line.dashed) { key.style.borderTopStyle = "dashed"; }
        entry.appendChild(key);
        entry.appendChild(document.createTextNode(line.name));
        legend.appendChild(entry);
      });
      figure.appendChild(legend);
      var plate = element("div", "progress-plate");
      var svg = document.createElementNS(SVG, "svg");
      svg.setAttribute("tabindex", "0");
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", chart.title + ". Arrow keys read the values.");
      var tip = element("div", "progress-tip");
      tip.setAttribute("aria-live", "polite");
      tip.hidden = true;
      plate.appendChild(svg);
      plate.appendChild(tip);
      figure.appendChild(plate);
      grid.appendChild(figure);

      var x, y, size, cursor, dragFrom = null, brush = null, shown = null;

      function timeAt(event) {
        var left = event.clientX - svg.getBoundingClientRect().left;
        var share = (left - MARGIN.left) / (size.width - MARGIN.left - MARGIN.right);
        share = Math.min(1, Math.max(0, share));
        return state.range[0] + share * (state.range[1] - state.range[0]);
      }

      function read(index, at) {
        shown = index;
        var place = x(Math.min(state.range[1], Math.max(state.range[0], at)));
        cursor.setAttribute("x1", place);
        cursor.setAttribute("x2", place);
        cursor.setAttribute("visibility", "visible");
        tip.textContent = "";
        tip.appendChild(element("div", "", timeLabel(data.times[index])));
        valuesOf(chart).forEach(function (values, number) {
          var line = element("div"), key = element("i");
          key.style.borderTopColor = chart.lines[number].colour;
          line.appendChild(key);
          line.appendChild(element("b", "", textOf(chart, values[index])));
          line.appendChild(document.createTextNode(" " + chart.lines[number].name));
          tip.appendChild(line);
        });
        tip.hidden = false;
        var right = place + 14 + tip.offsetWidth > size.width;
        tip.style.left = (right ? Math.max(0, place - 14 - tip.offsetWidth) : place + 14) + "px";
      }

      function hide() { tip.hidden = true; shown = null; cursor.setAttribute("visibility", "hidden"); }

      chart.draw = function () {
        size = { width: plate.clientWidth, height: plate.clientHeight };
        if (!size.width) { return; }  // in a closed section: drawn when it opens
        svg.textContent = "";
        svg.setAttribute("viewBox", "0 0 " + size.width + " " + size.height);
        var bottom = size.height - MARGIN.bottom, right = size.width - MARGIN.right;
        var step = niceStep(largestOf(chart.group), 4);
        if (chart.whole) { step = Math.max(1, step); }
        var top = step * Math.ceil(largestOf(chart.group) / step);
        x = function (time) {
          return MARGIN.left + (time - state.range[0]) / (state.range[1] - state.range[0]) * (right - MARGIN.left);
        };
        y = function (value) { return bottom - value / top * (bottom - MARGIN.top); };
        for (var tick = 0; tick <= top + step / 2; tick += step) {
          shape(svg, "line", { x1: MARGIN.left, x2: right, y1: y(tick), y2: y(tick), class: "grid" });
          shape(svg, "text", { x: MARGIN.left - 6, y: y(tick) + 4, "text-anchor": "end" }, textOf(chart, +tick.toFixed(6)));
        }
        var days = Math.max(1, Math.ceil((state.range[1] - state.range[0]) / DAY / Math.max(2, (right - MARGIN.left) / 70)));
        for (var day = Math.ceil(state.range[0] / DAY) * DAY; day <= state.range[1]; day += days * DAY) {
          shape(svg, "text", { x: x(day), y: bottom + 18, "text-anchor": "middle" }, dayLabel(day));
        }
        var from = indexAt(data.times, state.range[0]), to = indexAt(data.times, state.range[1]);
        var ends = [];
        valuesOf(chart).forEach(function (values, number) {
          var path = "", line = chart.lines[number];
          for (var index = from; index <= to; index += 1) {
            if (values[index] === null) { continue; }
            var place = x(Math.max(state.range[0], data.times[index]));
            path += (path ? "H" + place + "V" : "M" + place + " ") + y(values[index]);
          }
          if (values[to] === null) { return; }
          shape(svg, "path", { d: path + "H" + right, class: "series", stroke: line.colour, "stroke-dasharray": line.dashed ? "5 4" : "none" });
          ends.push({ at: y(values[to]), text: textOf(chart, values[to]) + " " + line.name });
        });
        ends.sort(function (one, other) { return one.at - other.at; });
        ends.forEach(function (end, number) {  // labels that would touch are moved apart
          end.label = number ? Math.max(end.at, ends[number - 1].label + 14) : end.at;
        });
        var over = ends.length ? Math.max(0, ends[ends.length - 1].label - bottom) : 0;
        ends.forEach(function (end) {
          shape(svg, "text", { x: right + 6, y: end.label - over + 4, class: "end" }, end.text);
        });
        cursor = shape(svg, "line", { y1: MARGIN.top, y2: bottom, class: "cursor", visibility: "hidden" });
        hide();
      };

      svg.addEventListener("pointerdown", function (event) {
        dragFrom = timeAt(event);
        brush = shape(svg, "rect", { y: MARGIN.top, height: size.height - MARGIN.top - MARGIN.bottom, x: x(dragFrom), width: 0, class: "brush" });
        svg.setPointerCapture(event.pointerId);
      });
      svg.addEventListener("pointermove", function (event) {
        var time = timeAt(event);
        read(indexAt(data.times, time), time);
        if (dragFrom !== null) {
          brush.setAttribute("x", x(Math.min(dragFrom, time)));
          brush.setAttribute("width", Math.abs(x(time) - x(dragFrom)));
        }
      });
      function drop(event, use) {
        if (dragFrom === null) { return; }
        var from = dragFrom, to = timeAt(event);
        dragFrom = null;
        brush.remove();
        if (use && Math.abs(x(to) - x(from)) > 8) { setRange(Math.min(from, to), Math.max(from, to)); }
      }
      svg.addEventListener("pointerup", function (event) { drop(event, true); });
      svg.addEventListener("pointercancel", function (event) { drop(event, false); });
      svg.addEventListener("pointerleave", function () { if (dragFrom === null) { hide(); } });
      svg.addEventListener("dblclick", function () { setRange(full[0], full[1]); });
      svg.addEventListener("blur", hide);
      svg.addEventListener("keydown", function (event) {
        var step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
        if (!step) { return; }
        event.preventDefault();
        var last = indexAt(data.times, state.range[1]), first = indexAt(data.times, state.range[0]);
        var next = shown === null ? last : Math.min(last, Math.max(first, shown + step));
        read(next, data.times[next]);
      });
      document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && figure.classList.contains("enlarged")) { enlarge.click(); }
      });
      if (window.ResizeObserver) { new ResizeObserver(function () { chart.draw(); }).observe(plate); }
      charts.push(chart);
    });

    // ---------------------------------------------------- the same numbers as a table
    var details = element("details", "more");
    details.appendChild(element("summary", "", "The numbers, at the end of each day"));
    var holder = element("div", "scroll");
    details.appendChild(holder);
    block.appendChild(details);
    details.addEventListener("toggle", fillTable);

    function fillTable() {
      if (!details.open) { return; }
      holder.textContent = "";
      var table = element("table"), head = element("tr");
      head.appendChild(element("th", "", "Day"));
      data.charts.forEach(function (chart) {
        chart.lines.forEach(function (line) {
          head.appendChild(element("th", "num", chart.short + ": " + line.name));
        });
      });
      table.appendChild(head);
      for (var index = data.times.length - 1; index >= 0; index -= 1) {
        var later = data.times[index + 1];
        if (later && dayLabel(later) === dayLabel(data.times[index])) { continue; }
        var row = element("tr");
        row.appendChild(element("td", "", dayLabel(data.times[index])));
        data.charts.forEach(function (chart) {
          valuesOf(chart).forEach(function (values) {
            row.appendChild(element("td", "num", textOf(chart, values[index])));
          });
        });
        table.appendChild(row);
      }
      holder.appendChild(table);
    }

    drawAll();
  }

  document.querySelectorAll(".progress-charts").forEach(start);
})();
