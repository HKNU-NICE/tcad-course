/* 강의 슬라이드 뷰어 — 슬라이드 이미지 + 나레이션(교수 음성 mp3; 대본이 실린 판에서는 mp3가 없을 때 브라우저 한국어 음성) */
(function () {
  var D = window.DECK; if (!D) return;
  var $ = function (s) { return document.querySelector(s); };
  var img = $("#sv-img"), cnt = $("#sv-count"), rng = $("#sv-range"), ttl = $("#sv-title"),
      script = $("#sv-script"), play = $("#sv-play"), auto = $("#sv-auto"), rate = $("#sv-rate"), src = $("#sv-src");
  var key = "tcad-slide-w" + D.week, i = 0, playing = false, audio = new Audio();
  try { var v = Number(localStorage.getItem(key)); if (v >= 0 && v < D.slides.length) i = v; } catch (e) {}
  rng.max = D.slides.length;

  function show() {
    var s = D.slides[i];
    img.src = D.base + s.img; img.alt = (s.title || "슬라이드") + " (" + (i + 1) + "장)";
    cnt.textContent = (i + 1) + " / " + D.slides.length; rng.value = i + 1;
    ttl.textContent = s.title || "";
    if (script) script.textContent = s.notes || "(이 장은 나레이션이 없다)";
    src.textContent = s.audio ? "교수 음성" : (s.notes ? "브라우저 음성" : "");
    try { localStorage.setItem(key, String(i)); } catch (e) {}
    if (i + 1 < D.slides.length) new Image().src = D.base + D.slides[i + 1].img;
  }
  function go(n) { stop(); i = Math.max(0, Math.min(D.slides.length - 1, n)); show(); }
  function done() {
    if (!playing) return;
    playing = false; play.textContent = "▶ 나레이션";
    if (auto.checked && i + 1 < D.slides.length) { i++; show(); setTimeout(start, 400); }
  }
  function start() {
    var s = D.slides[i]; if (!s.notes && !s.audio) { done(); return; }
    playing = true; play.textContent = "■ 정지";
    if (s.audio) {
      audio.src = D.base + s.audio; audio.playbackRate = Number(rate.value);
      audio.onended = done; audio.onerror = function () { speak(s); };
      audio.play().catch(function () { speak(s); });
    } else speak(s);
  }
  function speak(s) {
    if (!window.speechSynthesis) { src.textContent = "이 브라우저는 음성 합성을 지원하지 않는다"; playing = false; play.textContent = "▶ 나레이션"; return; }
    var u = new SpeechSynthesisUtterance(s.speak || s.notes);
    var ko = speechSynthesis.getVoices().filter(function (v) { return /^ko/i.test(v.lang); });
    if (ko.length) u.voice = ko[0];
    u.lang = "ko-KR"; u.rate = Number(rate.value); u.onend = done; u.onerror = done;
    speechSynthesis.cancel(); speechSynthesis.speak(u); src.textContent = "브라우저 음성";
  }
  function stop() {
    playing = false; play.textContent = "▶ 나레이션";
    audio.pause(); if (window.speechSynthesis) speechSynthesis.cancel();
  }
  play.addEventListener("click", function () { playing ? stop() : start(); });
  $("#sv-prev").addEventListener("click", function () { go(i - 1); });
  $("#sv-next").addEventListener("click", function () { go(i + 1); });
  img.addEventListener("click", function () { go(i + 1); });
  rng.addEventListener("input", function () { go(Number(rng.value) - 1); });
  rate.addEventListener("change", function () { audio.playbackRate = Number(rate.value); });
  var tog = $("#sv-toggle"); if (tog && script) tog.addEventListener("click", function () { script.hidden = !script.hidden; });
  $("#sv-full").addEventListener("click", function () {
    var el = $(".sv-stage"); if (el.requestFullscreen) el.requestFullscreen();
  });
  document.addEventListener("keydown", function (e) {
    if (/INPUT|SELECT|TEXTAREA/.test((e.target || {}).tagName || "")) return;
    if (e.key === "ArrowRight" || e.key === "PageDown") { go(i + 1); e.preventDefault(); }
    if (e.key === "ArrowLeft" || e.key === "PageUp") { go(i - 1); e.preventDefault(); }
    if (e.key === " ") { playing ? stop() : start(); e.preventDefault(); }
  });
  show();
})();
