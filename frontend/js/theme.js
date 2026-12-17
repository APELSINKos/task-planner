/* Shared theme manager: prevents FOUC, syncs across tabs/pages, and uses View Transitions when safe. */
(function () {
  var THEME_KEY = "task_planner_theme";
  var root = document.documentElement;
  var darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var motionQuery = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var activeTransition = null;

  function readSavedTheme() {
    try {
      var raw = localStorage.getItem(THEME_KEY);
      return raw === "dark" || raw === "light" ? raw : null;
    } catch (_e) {
      return null;
    }
  }

  function resolveTheme() {
    var saved = readSavedTheme();
    if (saved) return saved;
    return darkQuery && darkQuery.matches ? "dark" : "light";
  }

  function updateButtonAndMeta(theme) {
    var isDark = theme === "dark";
    var btn = document.getElementById("btn-theme-toggle");
    if (btn) {
      btn.setAttribute("aria-label", isDark ? "Включить светлую тему" : "Включить тёмную тему");
      btn.setAttribute("title", isDark ? "Светлая тема" : "Тёмная тема");
      btn.setAttribute("aria-pressed", String(isDark));
    }
    var metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute("content", isDark ? "#0c100f" : "#0b6a55");
    }
  }

  function applyDom(theme) {
    if (theme === "dark") {
      root.setAttribute("data-theme", "dark");
    } else {
      root.removeAttribute("data-theme");
    }
    updateButtonAndMeta(theme);
  }

  function cancelTransition() {
    if (activeTransition && typeof activeTransition.skipTransition === "function") {
      try {
        activeTransition.skipTransition();
      } catch (_e) {}
    }
    activeTransition = null;
  }

  function applyTheme(theme, useTransition) {
    cancelTransition();
    var reduceMotion = Boolean(motionQuery && motionQuery.matches);
    var hasOpenModal = Boolean(document.querySelector(".modal:not([hidden])"));
    if (
      useTransition &&
      !reduceMotion &&
      !hasOpenModal &&
      typeof document.startViewTransition === "function"
    ) {
      var next = document.startViewTransition(function () {
        applyDom(theme);
      });
      activeTransition = next;
      if (next && next.finished && typeof next.finished.finally === "function") {
        next.finished.finally(function () {
          if (activeTransition === next) activeTransition = null;
        });
      }
      return;
    }
    applyDom(theme);
  }

  function toggleTheme() {
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (_e) {}
    applyTheme(next, true);
  }

  function syncTheme() {
    applyTheme(resolveTheme(), false);
  }

  // Apply immediately in <head> before first paint
  applyDom(resolveTheme());

  document.addEventListener("DOMContentLoaded", function () {
    updateButtonAndMeta(root.getAttribute("data-theme") === "dark" ? "dark" : "light");
    var btn = document.getElementById("btn-theme-toggle");
    if (btn && !btn.dataset.themeBound) {
      btn.dataset.themeBound = "1";
      btn.addEventListener("click", toggleTheme);
    }
  });

  window.addEventListener("storage", function (ev) {
    if (ev.key === null || ev.key === THEME_KEY) {
      syncTheme();
    }
  });

  window.addEventListener("pageshow", syncTheme);
  window.addEventListener("pagehide", cancelTransition);

  if (darkQuery && typeof darkQuery.addEventListener === "function") {
    darkQuery.addEventListener("change", function () {
      if (!readSavedTheme()) {
        syncTheme();
      }
    });
  }

  window.plannerTheme = {
    current: function () {
      return root.getAttribute("data-theme") === "dark" ? "dark" : "light";
    },
    apply: applyTheme,
    toggle: toggleTheme,
    sync: syncTheme,
  };
})();
