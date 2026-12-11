  /* ===== GLOSS MOTION ENGINE (Powered by tree-shaken `motion/mini` + `@floating-ui/dom`) ===== */

  var GlossMotion = (function () {
    function vendor() {
      return (typeof window !== "undefined" && window.__glossVendor) || null;
    }

    function prefersReduced() {
      try {
        return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
      } catch (e) {
        return false;
      }
    }

    /* #1 Deceleration & #2 Real Physics Spring Animation */
    function animateEl(el, keyframes, opts) {
      if (!el || prefersReduced()) return null;
      var v = vendor();
      var o = opts || {};
      try {
        if (v && typeof v.animate === "function") {
          var mOpts = { duration: o.duration || 0.28, ease: [0.22, 1, 0.36, 1] };
          if (o.spring && typeof v.spring === "function") {
            mOpts = {
              type: v.spring,
              visualDuration: o.visualDuration || 0.30,
              bounce: o.bounce !== undefined ? o.bounce : 0.24,
            };
          }
          if (o.delay) mOpts.delay = o.delay;
          return v.animate(el, keyframes, mOpts);
        }
        if (el.animate) {
          var frames = [];
          var keys = Object.keys(keyframes);
          var len = 2;
          keys.forEach(function (k) { if (Array.isArray(keyframes[k])) len = Math.max(len, keyframes[k].length); });
          for (var i = 0; i < len; i++) {
            var fr = {};
            keys.forEach(function (k) {
              var val = keyframes[k];
              fr[k] = Array.isArray(val) ? val[Math.min(i, val.length - 1)] : val;
            });
            frames.push(fr);
          }
          return el.animate(frames, {
            duration: Math.round((o.visualDuration || o.duration || 0.26) * 1000),
            easing: o.spring ? "cubic-bezier(0.34, 1.56, 0.64, 1)" : "cubic-bezier(0.22, 1, 0.36, 1)",
            delay: Math.round((o.delay || 0) * 1000),
            fill: "both",
          });
        }
      } catch (e) {}
      return null;
    }

    /* #3 Directional View Transition (left/right spatial hierarchy slide & wipe) */
    function runDirectionalTransition(dir, mutateFn, targetElFn) {
      var d = dir >= 0 ? 1 : -1;
      if (prefersReduced()) {
        mutateFn();
        return;
      }
      document.documentElement.style.setProperty("--vt-dir-x", (d * 20) + "px");
      if (typeof document.startViewTransition === "function") {
        try {
          document.startViewTransition(function () { mutateFn(); });
          return;
        } catch (e) {}
      }
      mutateFn();
      var el = typeof targetElFn === "function" ? targetElFn() : null;
      if (el) {
        el.classList.remove("dir-enter-right", "dir-enter-left");
        void el.offsetWidth;
        el.classList.add(d >= 0 ? "dir-enter-right" : "dir-enter-left");
      }
    }

    /* #4 Staggered List / Card Entrance (capped at 8 items so large lists never feel sluggish) */
    function staggerEnter(container, selector, opts) {
      if (!container || prefersReduced()) return;
      var o = opts || {};
      var maxN = o.maxItems || 8;
      var stepSec = o.stepSec || 0.032;
      var nodes = Array.prototype.slice.call(container.querySelectorAll(selector)).slice(0, maxN);
      if (!nodes.length) return;
      var v = vendor();
      try {
        if (v && typeof v.animate === "function" && typeof v.stagger === "function") {
          v.animate(
            nodes,
            { opacity: [0, 1], transform: ["translateY(9px)", "translateY(0px)"] },
            { duration: o.duration || 0.26, delay: v.stagger(stepSec), ease: [0.22, 1, 0.36, 1] }
          );
          return;
        }
      } catch (e) {}
      nodes.forEach(function (nd, idx) {
        nd.style.setProperty("--stagger-i", String(idx));
        nd.classList.add("gk-stagger-in");
      });
    }

    /* #6 Shared Sliding Indicator (FLIP-style smooth spring thumb for Surface Switcher & Dock Tabs) */
    function syncSlidingIndicator(trackEl, activeItemEl, indicatorClass) {
      if (!trackEl || !activeItemEl) return;
      var cls = indicatorClass || "sliding-thumb";
      var thumb = trackEl.querySelector("." + cls);
      if (!thumb) {
        thumb = document.createElement("span");
        thumb.className = cls;
        thumb.setAttribute("aria-hidden", "true");
        trackEl.insertBefore(thumb, trackEl.firstChild);
      }
      var targetX = activeItemEl.offsetLeft;
      var targetW = activeItemEl.offsetWidth;
      if (!targetW) return;

      var prevX = parseFloat(thumb.getAttribute("data-tx") || "NaN");
      var prevW = parseFloat(thumb.getAttribute("data-tw") || "NaN");
      thumb.setAttribute("data-tx", String(targetX));
      thumb.setAttribute("data-tw", String(targetW));

      if (prefersReduced() || !isFinite(prevX) || !isFinite(prevW)) {
        thumb.style.transform = "translateX(" + targetX + "px)";
        thumb.style.width = targetW + "px";
        return;
      }
      if (Math.abs(prevX - targetX) < 0.5 && Math.abs(prevW - targetW) < 0.5) return;

      var anim = animateEl(
        thumb,
        {
          transform: ["translateX(" + prevX + "px)", "translateX(" + targetX + "px)"],
          width: [prevW + "px", targetW + "px"],
        },
        { spring: true, visualDuration: 0.28, bounce: 0.18 }
      );
      thumb.style.transform = "translateX(" + targetX + "px)";
      thumb.style.width = targetW + "px";
      return anim;
    }

    /* #7 Origin-Anchored Popover Positioning via @floating-ui/dom (auto flip/shift + transform-origin) */
    function _originFromPlacement(placement) {
      var p = String(placement || "bottom-start");
      if (p.indexOf("top") === 0) return p.indexOf("end") > 0 ? "bottom right" : (p.indexOf("start") > 0 ? "bottom left" : "bottom center");
      if (p.indexOf("left") === 0) return "center right";
      if (p.indexOf("right") === 0) return "center left";
      return p.indexOf("end") > 0 ? "top right" : (p.indexOf("start") > 0 ? "top left" : "top center");
    }

    function positionAnchoredPopover(anchorOrPoint, floatingEl, opts) {
      if (!floatingEl || !anchorOrPoint) return;
      var o = opts || {};
      var v = vendor();
      var isPoint = typeof anchorOrPoint.x === "number" && typeof anchorOrPoint.y === "number" && !anchorOrPoint.nodeType;
      var refEl = isPoint
        ? {
            getBoundingClientRect: function () {
              return {
                x: anchorOrPoint.x,
                y: anchorOrPoint.y,
                left: anchorOrPoint.x,
                top: anchorOrPoint.y,
                right: anchorOrPoint.x,
                bottom: anchorOrPoint.y,
                width: 0,
                height: 0,
              };
            },
          }
        : anchorOrPoint;

      function applyOriginPop(originStr) {
        floatingEl.style.transformOrigin = originStr;
        if (!prefersReduced()) {
          animateEl(
            floatingEl,
            { opacity: [0, 1], transform: ["scale(0.92)", "scale(1)"] },
            { spring: true, visualDuration: 0.22, bounce: 0.22 }
          );
        }
      }

      if (v && typeof v.computePosition === "function") {
        var mw = [
          v.offset(o.offset !== undefined ? o.offset : 10),
          v.flip({ padding: 12 }),
          v.shift({ padding: 12 }),
        ];
        v.computePosition(refEl, floatingEl, {
          placement: o.placement || "top",
          strategy: o.strategy || "fixed",
          middleware: mw,
        }).then(function (pos) {
          floatingEl.style.left = Math.round(pos.x) + "px";
          floatingEl.style.top = Math.round(pos.y) + "px";
          applyOriginPop(_originFromPlacement(pos.placement));
        }).catch(function () {
          applyOriginPop("top left");
        });
      } else {
        applyOriginPop(o.fallbackOrigin || "top left");
      }
    }

    /* #9 Width-Locked Loading Button (prevents layout jitter of adjacent controls) */
    function withButtonLoading(btn, taskFn) {
      if (!btn || btn.classList.contains("is-loading")) return Promise.resolve();
      var rect = btn.getBoundingClientRect();
      var origW = rect.width;
      var origHtml = btn.innerHTML;
      var origMinW = btn.style.minWidth;
      if (origW > 10) btn.style.minWidth = Math.ceil(origW) + "px";
      btn.classList.add("is-loading");
      btn.disabled = true;
      btn.innerHTML = '<span class="btn-spinner" aria-hidden="true"></span>';

      var start = Date.now();
      return Promise.resolve()
        .then(function () { return taskFn(); })
        .catch(function (err) { throw err; })
        .finally(function () {
          var elapsed = Date.now() - start;
          var hold = Math.max(0, 180 - elapsed);
          setTimeout(function () {
            btn.classList.remove("is-loading");
            btn.disabled = false;
            btn.innerHTML = origHtml;
            btn.style.minWidth = origMinW;
          }, hold);
        });
    }

    /* #10 Smooth Exit Slide-Fade-Collapse */
    function animateExitAndRun(el, onDone) {
      if (!el || prefersReduced()) {
        if (onDone) onDone();
        return;
      }
      el.style.maxHeight = Math.max(24, el.scrollHeight) + "px";
      void el.offsetHeight;
      el.classList.add("gk-exiting");
      setTimeout(function () {
        if (onDone) onDone();
      }, 240);
    }

    /* #13 Per-Digit Odometer Rolling Counter (rolls ONLY digits that actually changed!) */
    function computeOdometerDiff(prevText, nextText) {
      var p = String(prevText || "");
      var n = String(nextText || "");
      var pNum = parseFloat((p.match(/-?\d+(\.\d+)?/) || [""])[0]);
      var nNum = parseFloat((n.match(/-?\d+(\.\d+)?/) || [""])[0]);
      var dir = (isFinite(pNum) && isFinite(nNum) && nNum < pNum) ? "down" : "up";
      var out = [];
      for (var i = 0; i < n.length; i++) {
        var ch = n[i];
        var pIdx = p.length - (n.length - i);
        var prevCh = pIdx >= 0 ? p[pIdx] : "";
        var changed = Boolean(p) && ch !== prevCh && /\d/.test(ch);
        out.push({ ch: ch, roll: changed ? dir : null });
      }
      return out;
    }

    function renderOdometer(el, nextText) {
      if (!el) return;
      var nextStr = String(nextText);
      var prevStr = el.getAttribute("data-odo-prev");
      el.setAttribute("data-odo-prev", nextStr);
      if (prefersReduced() || prevStr === null || prevStr === nextStr) {
        el.textContent = nextStr;
        return;
      }
      var cols = computeOdometerDiff(prevStr, nextStr);
      el.innerHTML =
        '<span class="odo-wrap">' +
        cols.map(function (c) {
          var cls = c.roll ? ("odo-ch roll-" + c.roll) : "odo-ch";
          var safe = c.ch === " " ? "&nbsp;" : escHtml(c.ch);
          return '<span class="' + cls + '"><span>' + safe + "</span></span>";
        }).join("") +
        "</span>";
    }

    /* #14 Hold-to-Confirm Guard (prevents accidental destructive clicks; release early cancels cleanly) */
    function wireHoldToConfirm(btn, onConfirm, opts) {
      if (!btn || btn._holdWired) return;
      btn._holdWired = true;
      var o = opts || {};
      var dur = o.duration || 650;
      btn.classList.add("hold-confirm-btn");
      var fill = document.createElement("span");
      fill.className = "hold-fill";
      btn.insertBefore(fill, btn.firstChild);

      var timer = null;
      var startAt = 0;
      var completed = false;

      function cancelHold(showHint) {
        if (timer) { clearTimeout(timer); timer = null; }
        btn.classList.remove("is-holding");
        fill.style.transition = "width 140ms cubic-bezier(0.22, 1, 0.36, 1)";
        fill.style.width = "0%";
        if (showHint && !completed && startAt && (Date.now() - startAt) < dur) {
          btn.classList.remove("hold-cancelled");
          void btn.offsetWidth;
          btn.classList.add("hold-cancelled");
          if (o.cancelMessage && typeof showToast === "function") showToast(o.cancelMessage);
        }
        startAt = 0;
      }

      btn.addEventListener("pointerdown", function (ev) {
        if (ev.button !== 0) return;
        ev.stopPropagation();
        completed = false;
        startAt = Date.now();
        btn.classList.add("is-holding");
        fill.style.transition = "width " + dur + "ms linear";
        void fill.offsetWidth;
        fill.style.width = "100%";
        timer = setTimeout(function () {
          completed = true;
          timer = null;
          btn.classList.remove("is-holding");
          fill.style.width = "0%";
          if (onConfirm) onConfirm();
        }, dur);
      });
      btn.addEventListener("pointerup", function () { cancelHold(true); });
      btn.addEventListener("pointerleave", function () { if (startAt && !completed) cancelHold(false); });
      btn.addEventListener("pointercancel", function () { cancelHold(false); });
      // Prevent bare click from triggering destructive action accidentally
      btn.addEventListener("click", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
      });
    }

    return {
      prefersReduced: prefersReduced,
      animateEl: animateEl,
      runDirectionalTransition: runDirectionalTransition,
      staggerEnter: staggerEnter,
      syncSlidingIndicator: syncSlidingIndicator,
      positionAnchoredPopover: positionAnchoredPopover,
      withButtonLoading: withButtonLoading,
      animateExitAndRun: animateExitAndRun,
      computeOdometerDiff: computeOdometerDiff,
      renderOdometer: renderOdometer,
      wireHoldToConfirm: wireHoldToConfirm,
    };
  })();
