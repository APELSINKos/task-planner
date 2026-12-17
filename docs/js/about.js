/* Behavior for the standalone developer profile page (about/). */
(function () {
  var progressFill = document.getElementById("scroll-progress-fill");
  var copyBtn = document.getElementById("btn-copy-compose");

  function updateProgress() {
    if (!progressFill) return;
    var maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    var ratio = Math.max(0, Math.min(1, window.scrollY / maxScroll));
    progressFill.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
  }

  window.addEventListener("scroll", updateProgress, { passive: true });
  window.addEventListener("resize", updateProgress, { passive: true });
  updateProgress();

  if (copyBtn) {
    var copyTimer = null;
    copyBtn.addEventListener("click", function () {
      var text = copyBtn.getAttribute("data-copy-text") || "docker compose up --build -d";
      var labelEl = copyBtn.querySelector(".about-cmd__copy-text");
      var resetLater = function () {
        clearTimeout(copyTimer);
        copyTimer = setTimeout(function () {
          copyBtn.removeAttribute("data-copied");
          if (labelEl) labelEl.textContent = "Копировать";
        }, 1800);
      };
      var onSuccess = function () {
        copyBtn.setAttribute("data-copied", "true");
        if (labelEl) labelEl.textContent = "Скопировано";
        resetLater();
      };
      var onFailure = function () {
        copyBtn.removeAttribute("data-copied");
        if (labelEl) labelEl.textContent = "Выделите вручную";
        resetLater();
      };
      var fallbackCopy = function () {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        var copied = false;
        try {
          copied = Boolean(document.execCommand("copy"));
        } catch (_e) {
          copied = false;
        }
        document.body.removeChild(ta);
        if (copied) {
          onSuccess();
        } else {
          onFailure();
        }
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(onSuccess).catch(fallbackCopy);
      } else {
        fallbackCopy();
      }
    });
  }

  var reduceMotion =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var revealNodes = Array.prototype.slice.call(document.querySelectorAll(".reveal-on-scroll"));
  if (!reduceMotion && "IntersectionObserver" in window) {
    revealNodes.forEach(function (n) {
      n.classList.add("is-pending-reveal");
    });
    var obs = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.remove("is-pending-reveal");
            entry.target.classList.add("is-revealed");
            obs.unobserve(entry.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.06 }
    );
    revealNodes.forEach(function (n) {
      obs.observe(n);
    });
  }

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("../sw.js").catch(function () {});
    });
  }
})();
