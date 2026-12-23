/* report.js: tells about an error report saved by error_report.py, on the setup
 * page and the OBS dock.  Never on the overlay itself: that one is on stream. */
(function () {
  "use strict";
  var call = window.ObsMenu.call;
  function watch(box) {
    var shown = "";
    function check() {
      call("last_report").then(function (r) {
        if (!r || r.path === shown) return;
        shown = r.path;
        box.textContent = "";
        var b = document.createElement("b"); b.textContent = "DanOverlay had an error."; box.appendChild(b);
        box.appendChild(document.createTextNode(" A report was saved in \"DanOverlay error logs\", on your desktop: " + r.file));
        var row = document.createElement("div"); box.appendChild(row);
        [["Send it on Discord", "discord"], ["Copy path", "path"], ["Show file", "folder"], ["Close", "close"]].forEach(function (a) {
          var x = document.createElement("button"); x.type = "button"; x.textContent = a[0];
          x.onclick = function () {
            if (a[1] === "close") { box.hidden = true; return; }
            call("report_action", [a[1]]).then(function (m) { if (m) x.textContent = m; });
          };
          row.appendChild(x);
        });
        box.hidden = false;
      }).catch(function () { });
    }
    check(); setInterval(check, 5000);
  }
  window.ErrorReport = { watch: watch };
})();
