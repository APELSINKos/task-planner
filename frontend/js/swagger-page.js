/* Behavior for the embedded Swagger UI page (api-docs/swagger.html). */
(function () {
  var liveLink = document.getElementById("swagger-live-docs-link");
  var modeNote = document.getElementById("swagger-mode-note");
  var fallbackEl = document.getElementById("swagger-fallback");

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

  detectLiveDocs().then(function (isLiveServer) {
    if (isLiveServer) {
      if (liveLink) liveLink.hidden = false;
      if (modeNote) {
        modeNote.textContent = "Спецификация загружена из статического ";
        var code = document.createElement("code");
        code.textContent = "./openapi.json";
        modeNote.appendChild(code);
        modeNote.appendChild(
          document.createTextNode(
            ". Живой серверный Swagger с прямой проверкой PostgreSQL также открыт на "
          )
        );
        var link = document.createElement("a");
        link.className = "about-spec__link";
        link.href = "/docs";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "/docs";
        modeNote.appendChild(link);
        modeNote.appendChild(document.createTextNode("."));
      }
    }

    if (typeof window.SwaggerUIBundle === "function") {
      var cfg = {
        url: "./openapi.json",
        dom_id: "#swagger-ui",
        persistAuthorization: Boolean(isLiveServer),
        displayRequestDuration: true,
        docExpansion: "list",
        validatorUrl: null,
      };
      if (!isLiveServer) {
        cfg.supportedSubmitMethods = [];
      }
      window.SwaggerUIBundle(cfg);
    } else if (fallbackEl) {
      fallbackEl.hidden = false;
    }
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("../sw.js").catch(function () {});
    });
  }
})();
