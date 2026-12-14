/* Behaviour for the home page and the project pages. The pages are complete without this file:
   every tile and stop is a link, and the stop a visitor arrived from is marked by CSS :target.
   This adds: the introduction playing in the page, silent previews under the pointer, the picture
   that travels between the map and a project page, and forwarding for the old page's addresses. */
(function () {
  "use strict";
  var root = document.documentElement;
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  var fine = window.matchMedia("(hover: hover) and (pointer: fine)");
  var saving = !!(navigator.connection && navigator.connection.saveData);
  function moving() { return !calm.matches && !saving; }
  function one(selector, scope) { return (scope || document).querySelector(selector); }
  function all(selector, scope) { return Array.prototype.slice.call((scope || document).querySelectorAll(selector)); }

  /* ---- addresses the earlier home page used ---- */
  function forward() {
    var hash = location.hash;
    var named = hash.match(/^#p=([a-z0-9-]+)/);
    if (named) {
      var anchor = document.getElementById("p-" + named[1]);
      var tile = anchor && anchor.parentNode && one(".tile", anchor.parentNode);
      if (tile) { location.replace(tile.getAttribute("href")); return; }
      if (anchor) { location.replace("#p-" + named[1]); return; }
    }
    if (!document.getElementById("map") || !one(".home")) return;
    var heading = hash.match(/^#h-([a-z0-9-]+)$/);
    var term = hash.match(/^#t-([a-z0-9-]+)$/);
    if (/^#(d|t)=/.test(hash)) location.replace("#map");
    else if (hash === "#intro") location.replace("#p-intro");
    else if (heading && document.getElementById("p-" + heading[1])) location.replace("#p-" + heading[1]);
    else if (term) location.replace("/all.html#term-" + term[1]);
    else if (hash === "#terms") location.replace("/all.html#terms");
    else if (hash === "#more") location.replace("/all.html#about");
  }
  forward();
  window.addEventListener("hashchange", forward);

  /* ---- silent clips ---- */
  function clip(src, repeat) {
    var video = document.createElement("video");
    video.muted = true;
    video.defaultMuted = true;
    video.playsInline = true;
    video.loop = !!repeat;
    video.preload = "auto";
    video.setAttribute("aria-hidden", "true");
    video.tabIndex = -1;
    video.addEventListener("playing", function () { video.classList.add("is-live"); });
    video.src = src;
    return video;
  }
  function drop(video) {
    if (!video) return;
    video.pause();
    video.removeAttribute("src");
    video.load();
    if (video.parentNode) video.parentNode.removeChild(video);
  }
  function start(video) {
    var attempt = video.play();
    if (attempt && attempt.catch) attempt.catch(function () {});
  }

  /* ---- previews: a picture plays its clip while the pointer or the keyboard rests on it.
     Every clip opens on the still it covers and ends on it, so nothing jumps. One clip at a time. ---- */
  var showing = null, showingIn = null, waiting = 0;
  function previewOn(pic, src) {
    if (!moving() || !fine.matches || !src || !pic || showingIn === pic) return;
    clearTimeout(waiting);
    waiting = setTimeout(function () {      /* a short dwell, so sweeping along a row starts nothing */
      drop(showing);
      showing = clip(src, true);
      showingIn = pic;
      pic.appendChild(showing);
      start(showing);
    }, 120);
  }
  function previewOff(pic) {
    clearTimeout(waiting);
    if (showingIn === pic) { drop(showing); showing = null; showingIn = null; }
  }
  var fetched = {};
  function ahead(tile) {
    /* Fetch the project page while the visitor is deciding, so the picture has somewhere to travel to at once. */
    var href = tile.getAttribute("href");
    if (fetched[href] || saving || href.charAt(0) !== "/") return;
    fetched[href] = true;
    var link = document.createElement("link");
    link.rel = "prefetch";
    link.href = href;
    document.head.appendChild(link);
  }
  all(".tile, .lead").forEach(function (tile) {
    var pic = one(".tile__pic", tile);
    var src = tile.getAttribute("data-loop");
    tile.addEventListener("pointerenter", function () { ahead(tile); previewOn(pic, src); });
    tile.addEventListener("pointerleave", function () { previewOff(pic); });
    tile.addEventListener("focus", function () { ahead(tile); previewOn(pic, src); });
    tile.addEventListener("blur", function () { previewOff(pic); });
    tile.addEventListener("touchstart", function () { ahead(tile); }, { passive: true });
    /* The picture travels to the project page's stage (cross-document view transition). */
    tile.addEventListener("click", function () {
      var stage = document.getElementById("screen");
      all(".is-travelling").forEach(function (el) { el.classList.remove("is-travelling"); });
      if (stage) stage.classList.add("no-travel");
      if (pic) pic.classList.add("is-travelling");
    });
  });
  window.addEventListener("pageshow", function () {
    all(".is-travelling").forEach(function (el) { el.classList.remove("is-travelling"); });
    var stage = document.getElementById("screen");
    if (stage) stage.classList.remove("no-travel");
  });

  /* ---- a project page's stage: the same preview, larger. It never starts by itself, because several
     clips count up to the number the sentence beside them states. ---- */
  var screen = document.getElementById("screen");
  if (screen && screen.getAttribute("data-loop-l")) {
    screen.addEventListener("pointerenter", function () { previewOn(screen, screen.getAttribute("data-loop-l")); });
    screen.addEventListener("pointerleave", function () { previewOff(screen); });
  }

  /* ---- the home page's stage: the introduction ---- */
  var player = document.getElementById("player");
  if (player) {
    var stage = one(".player__screen", player);
    var bar = one(".player__bar", player);
    var play = one("[data-play]", player);
    var idle = null, pause = null, film = null, close = null;

    /* The idle scene: plays once where the whole scene is shown, and rests on its last frame, which is the still.
       front-init.js hid the still for these visitors (class "moves"), so the scene builds from nothing once. */
    function idleStart() {
      if (!moving() || film || idle || window.innerWidth <= 1180 || !player.getAttribute("data-idle")) { root.classList.remove("moves"); return; }
      idle = clip(player.getAttribute("data-idle"), false);
      idle.addEventListener("error", function () { root.classList.remove("moves"); });
      stage.appendChild(idle);
      pause = document.createElement("button");
      pause.type = "button";
      pause.className = "ctl";
      function label() { pause.textContent = idle && idle.paused ? "Play" : "Pause"; }
      pause.addEventListener("click", function (event) {
        event.stopPropagation();
        if (idle.paused) start(idle); else idle.pause();
      });
      idle.addEventListener("playing", label);
      idle.addEventListener("pause", label);
      idle.addEventListener("ended", function () { if (pause && pause.parentNode) pause.parentNode.removeChild(pause); pause = null; });
      label();
      stage.appendChild(pause);
      start(idle);
    }
    function idleStop() {
      drop(idle); idle = null;
      if (pause && pause.parentNode) pause.parentNode.removeChild(pause);
      pause = null;
      root.classList.remove("moves");       /* the still is the picture again */
    }
    function shift(change) {
      if (document.startViewTransition && !calm.matches) document.startViewTransition(change); else change();
    }
    function open() {
      if (film) return;
      /* The introduction plays in YouTube's own player, in the place where the scene was. */
      film = document.createElement("iframe");
      film.title = player.getAttribute("data-embed-title") || "Introduction";
      film.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share; fullscreen";
      film.allowFullscreen = true;
      film.referrerPolicy = "strict-origin-when-cross-origin";
      film.src = player.getAttribute("data-embed");
      close = document.createElement("button");
      close.type = "button";
      close.className = "close";
      close.textContent = "Close the video";
      close.addEventListener("click", shut);
      shift(function () {                    /* one change of layout, with nothing shown half way */
        idleStop();
        stage.appendChild(film);
        bar.insertBefore(close, bar.firstChild);
        player.classList.add("is-playing");
        root.classList.add("is-cinema");
        film.focus({ preventScroll: true });
      });
    }
    function shut() {
      if (!film) return;
      var gone = film;
      film = null;
      shift(function () {
        if (gone.parentNode) gone.parentNode.removeChild(gone);
        if (close && close.parentNode) close.parentNode.removeChild(close);
        close = null;
        player.classList.remove("is-playing");
        root.classList.remove("is-cinema");
        play.focus({ preventScroll: true });   /* after the button is shown again, or it cannot take focus */
      });
    }
    play.addEventListener("click", function (event) {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button) return;
      event.preventDefault();
      open();
    });
    stage.addEventListener("click", function () { if (!film) open(); });
    document.addEventListener("keydown", function (event) { if (event.key === "Escape" && film) shut(); });
    /* A visitor who arrives at the map (#map) has not seen the stage: the scene starts when it is in view. */
    if ("IntersectionObserver" in window) {
      var watch = new IntersectionObserver(function (entries) {
        if (entries.some(function (entry) { return entry.isIntersecting; })) { watch.disconnect(); idleStart(); }
      }, { threshold: 0.5 });
      watch.observe(stage);
    } else idleStart();
    document.addEventListener("visibilitychange", function () { if (document.hidden && idle && !idle.ended) idle.pause(); });
  } else root.classList.remove("moves");

  /* ---- one subject across every shelf ---- */
  /* An address that names a row inside a closed fold opens the folds around it. */
  function unfold() {
    var id = decodeURIComponent(location.hash.slice(1)), target = id && document.getElementById(id), opened = false;
    for (var el = target; el; el = el.parentElement) if (el.tagName === "DETAILS" && !el.open) { el.open = true; opened = true; }
    if (opened) target.scrollIntoView();
  }
  unfold();
  window.addEventListener("hashchange", unfold);

  (function sift() {
    var bar = document.getElementById("sift");
    if (!bar) return;
    var buttons = all(".sift__b", bar);
    var rows = all("[data-s]");
    var known = buttons.map(function (b) { return b.getAttribute("data-subject"); });
    function apply(subject, quiet) {
      if (known.indexOf(subject) < 0) subject = "";
      buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-subject") === subject)); });
      rows.forEach(function (row) { row.hidden = !!subject && row.getAttribute("data-s").split(" ").indexOf(subject) < 0; });
      root.classList.toggle("sifted", !!subject);
      /* With a subject chosen, every match is shown: the "show the other N" folds stand open and their controls step aside. */
      all("details.more").forEach(function (d) {
        if (subject) { if (!d.open) { d.open = true; d.setAttribute("data-sifted", ""); } }
        else if (d.hasAttribute("data-sifted")) { d.open = false; d.removeAttribute("data-sifted"); }
      });
      /* Rows stay full: each list recounts the cards it still shows (the same sum as shelves.py fit()). */
      all("ul.fit").forEach(function (list) {
        var caps = (list.getAttribute("data-fit") || "4,4,3,2").split(",").map(Number);
        var shown = all(":scope > li", list).filter(function (li) { return !li.hidden; });
        list.classList.toggle("fit--solo", shown.length === 1);
        "wabc".split("").forEach(function (letter, j) {
          var n = shown.length, count = Math.ceil(n / caps[j]), base = Math.floor(n / count), extra = n % count, i = 0;
          for (var r = 0; r < count; r++) {
            var k = r < count - extra ? base : base + 1;
            for (var x = 0; x < k; x++, i++) {
              var li = shown[i];
              li.className = li.className.replace(new RegExp("(^|\\s)" + letter + "\\d(?=\\s|$)"), "$1" + letter + k);
            }
          }
        });
      });
      all("[data-group]").forEach(function (group) { group.hidden = !!subject && !one("[data-s]:not([hidden])", group); });
      all("[data-shelf]").forEach(function (shelf) {
        var empty = !!subject && !one("[data-s]:not([hidden])", shelf);
        shelf.classList.toggle("is-empty", empty);
        one(".shelf__none", shelf).hidden = !empty;
      });
      if (!quiet && window.history && history.replaceState) {
        var url = new URL(location.href);
        if (subject) url.searchParams.set("subject", subject); else url.searchParams.delete("subject");
        history.replaceState(null, "", url.pathname + url.search + url.hash);
      }
    }
    /* The subject buttons open from one button beside the section links, and closing them shows everything again. */
    var opener = document.getElementById("sift-open");
    function show(open) {
      bar.hidden = !open;
      if (opener) opener.setAttribute("aria-expanded", String(open));
    }
    if (opener) {
      opener.hidden = false;
      opener.addEventListener("click", function () {
        var open = bar.hidden;
        if (!open) apply("");
        show(open);
      });
    } else bar.hidden = false;
    bar.addEventListener("click", function (event) {
      var b = event.target.closest ? event.target.closest(".sift__b") : null;
      if (!b) return;
      var top = bar.getBoundingClientRect().top;
      apply(b.getAttribute("data-subject"));
      /* The row is the thing being pressed, so it stays where it is while the shelves under it change. */
      var first = document.getElementById("map");
      if (first && top <= 70 && first.getBoundingClientRect().top < 0) window.scrollTo(0, window.scrollY + first.getBoundingClientRect().top - 121);
    });
    var asked = new URLSearchParams(location.search).get("subject");
    if (asked) { apply(asked, true); if (root.classList.contains("sifted")) show(true); }
  })();
})();
