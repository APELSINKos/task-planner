/* Behavior for the static API documentation catalog page (api-docs/). */
(function () {
  var liveBtn = document.getElementById("btn-live-docs");
  var liveHint = document.getElementById("api-live-hint");

  function detectLiveDocs() {
    if (
      location.protocol === "file:" ||
      location.hostname.endsWith("github.io") ||
      typeof fetch !== "function"
    ) {
      return Promise.resolve(false);
    }
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timer = controller
      ? setTimeout(function () {
          controller.abort();
        }, 1500)
      : null;
    var opts = { cache: "no-store" };
    if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function") {
      if (timer) clearTimeout(timer);
      opts.signal = AbortSignal.timeout(1500);
    } else if (controller) {
      opts.signal = controller.signal;
    }
    return fetch("../openapi.json", opts)
      .then(function (res) {
        if (!res.ok) return false;
        return res.json().then(function (data) {
          return Boolean(data && data.openapi && data.paths);
        });
      })
      .catch(function () {
        return false;
      })
      .finally(function () {
        if (timer) clearTimeout(timer);
      });
  }

  detectLiveDocs().then(function (isLiveDocs) {
    if (!isLiveDocs) return;
    if (liveBtn) liveBtn.hidden = false;
    if (liveHint) {
      liveHint.textContent =
        "Вы открыли приложение с сервера: живой Swagger UI с выполнением запросов к PostgreSQL доступен по адресу ";
      var link = document.createElement("a");
      link.className = "about-spec__link";
      link.href = "/docs";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "/docs";
      liveHint.appendChild(link);
      liveHint.appendChild(document.createTextNode("."));
    }
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("../sw.js").catch(function () {});
    });
  }
})();
