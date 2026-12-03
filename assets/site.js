document.addEventListener("DOMContentLoaded", function () {
  var m = document.querySelector(".menu"), n = document.querySelector("header nav");
  if (m && n) m.addEventListener("click", function () { n.classList.toggle("open"); });
  document.querySelectorAll(".code .copy").forEach(function (b) {
    b.addEventListener("click", function () {
      var t = b.closest(".code").querySelector("pre").innerText;
      (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () {
        b.textContent = "복사됨"; setTimeout(function () { b.textContent = "복사"; }, 1400);
      }, function () { b.textContent = "선택해 복사"; });
    });
  });
  function renderMath() {
    if (window.renderMathInElement) {
      renderMathInElement(document.querySelector("main"), {
        delimiters: [{ left: "\\[", right: "\\]", display: true }, { left: "\\(", right: "\\)", display: false }],
        throwOnError: false
      });
    } else { setTimeout(renderMath, 60); }
  }
  renderMath();
});
