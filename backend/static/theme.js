/* Provisional default: blueprint. DESIGN.md section 3 has not chosen the default theme. */
(function () {
  var key = "qr_theme";
  var allowed = { blueprint: true, paper: true, scan: true };
  var saved = "";
  try {
    saved = window.localStorage.getItem(key) || "";
  } catch (error) {
    saved = "";
  }
  var theme = allowed[saved] ? saved : "blueprint";
  document.documentElement.setAttribute("data-theme", theme);

  function apply(next) {
    if (!allowed[next]) {
      return;
    }
    theme = next;
    document.documentElement.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem(key, theme);
    } catch (error) {
      /* storage may be blocked */
    }
    var buttons = document.querySelectorAll("[data-set-theme]");
    for (var index = 0; index < buttons.length; index += 1) {
      var button = buttons[index];
      button.setAttribute("aria-pressed", button.getAttribute("data-set-theme") === theme ? "true" : "false");
    }
  }

  document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || !target.closest) {
      return;
    }
    var button = target.closest("[data-set-theme]");
    if (!button) {
      return;
    }
    apply(button.getAttribute("data-set-theme"));
  });

  window.addEventListener("DOMContentLoaded", function () {
    apply(theme);
  });
})();
