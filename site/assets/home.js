(function () {
  "use strict";

  // The published site includes standalone demos. Preview builds can still open the guide.
  for (const img of document.querySelectorAll(".example img[data-fallback]")) {
    img.addEventListener("error", () => {
      if (img.dataset.fallback && img.src !== img.dataset.fallback) {
        img.src = img.dataset.fallback;
      }
    }, { once: true });
  }
  fetch("./data/demos.json")
    .then(response => response.json())
    .then(({ demos }) => {
      for (const link of document.querySelectorAll(".example")) {
        const id = link.hash.slice(1);
        const demo = demos.find(item => item.id === id);
        if (demo && demo.url) link.href = "./" + demo.url;
        const img = link.querySelector("img");
        if (demo && demo.preview_svg && img) img.src = "./" + demo.preview_svg;
      }
    })
    .catch(() => { /* Keep the static guide links. */ });

  const canvas = document.getElementById("cells");
  const probe = document.querySelector(".probe");
  const tooltip = probe.querySelector(".reading");
  const width = 600, height = 374;
  const points = [];

  // Illustrative, seeded clusters. No patient data or bundle is loaded for this example.
  let seed = 73;
  function random() {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }

  // Each lobe describes a point count, centre, spread and rotation in the plot.
  function cluster(name, color, lobes) {
    for (const [count, cx, cy, sx, sy, angle] of lobes) {
      for (let i = 0; i < count; i++) {
        const theta = random() * 2 * Math.PI;
        const radius = Math.sqrt(-2 * Math.log(.02 + random() * .98));
        const u = radius * Math.cos(theta) * sx;
        const v = radius * Math.sin(theta) * sy;
        const x = cx + u * Math.cos(angle) - v * Math.sin(angle);
        const y = cy + u * Math.sin(angle) + v * Math.cos(angle);
        points.push({
          x: x + 6 * Math.sin(y / 18) + 4 * Math.cos(x / 11),
          y: y + 8 * Math.sin(x / 26) + 3 * Math.sin(y / 9),
          size: 1.45 + random() * .95,
          color, name
        });
      }
    }
  }
  cluster("CD4⁺ T cell", "#3574f3", [
    [660, 123, 143, 33, 24, -.7], [620, 182, 163, 38, 21, .4],
    [250, 82, 191, 20, 11, -.8], [180, 245, 195, 26, 10, -.1]
  ]);
  cluster("B cell", "#8b66e9", [
    [490, 247, 65, 35, 16, .22], [185, 303, 86, 20, 12, .78]
  ]);
  cluster("Monocyte", "#f49042", [
    [460, 516, 229, 23, 29, .46], [220, 464, 270, 26, 12, -.3]
  ]);
  cluster("CD8⁺ T cell", "#0bb5a6", [
    [680, 354, 202, 33, 25, -.55], [310, 318, 245, 31, 13, -.38],
    [225, 400, 217, 12, 23, -.42]
  ]);
  cluster("NK cell", "#ec6288", [
    [420, 209, 297, 35, 17, .24], [180, 169, 266, 26, 10, .53]
  ]);
  cluster("Dendritic cell", "#4aa9e9", [
    [240, 372, 311, 22, 12, -.18]
  ]);

  function draw() {
    const scale = canvas.clientWidth * devicePixelRatio / width;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    ctx.globalAlpha = .74;
    for (const point of points) {
      ctx.beginPath();
      ctx.arc(point.x, point.y, point.size, 0, 2 * Math.PI);
      ctx.fillStyle = point.color;
      ctx.fill();
    }
  }

  function nearest(x, y) {
    let distance = Infinity, index = 0;
    points.forEach((point, i) => {
      const d = (point.x - x) ** 2 + (point.y - y) ** 2;
      if (d < distance) {
        distance = d;
        index = i;
      }
    });
    return index;
  }

  let selected = nearest(329, 179);
  function inspect(index) {
    selected = Math.max(0, Math.min(points.length - 1, index));
    const point = points[selected];
    const id = "C" + String(selected + 1).padStart(4, "0");
    const x = ((point.x - width / 2) / 24).toFixed(2);
    const y = ((height / 2 - point.y) / 24).toFixed(2);
    document.getElementById("cell-type").textContent = point.name;
    document.getElementById("cell-id").textContent = id;
    document.getElementById("cell-x").textContent = x;
    document.getElementById("cell-y").textContent = y;
    probe.style.setProperty("--color", point.color);
    probe.style.left = (point.x / width * 100) + "%";
    probe.style.top = (point.y / height * 100) + "%";
    const spaceRight = (1 - point.x / width) * canvas.clientWidth;
    probe.classList.toggle("flip-x", spaceRight < tooltip.offsetWidth + 11);
    const spaceAbove = point.y / height * canvas.clientHeight;
    probe.classList.toggle("flip-y", spaceAbove < Math.min(tooltip.offsetHeight + 9, canvas.clientHeight * .45));
    canvas.setAttribute("aria-valuenow", selected + 1);
    canvas.setAttribute("aria-valuetext", point.name + ", " + id + ", UMAP 1 " + x + ", UMAP 2 " + y);
  }

  function localize() {
    const en = document.documentElement.lang === "en";
    document.title = en ? "gloss-tools · Interactive scientific figures" : "gloss-tools · 可交互、可追溯的科研图表";
    canvas.setAttribute("aria-label", en ? "Simulated cells. Use arrow keys to select a cell." : "模拟细胞散点图，使用方向键切换细胞");
  }
  localize();
  document.addEventListener("portal-language", localize);
  canvas.setAttribute("aria-valuemax", points.length);
  canvas.addEventListener("click", event => {
    const rect = canvas.getBoundingClientRect();
    inspect(nearest((event.clientX - rect.left) / rect.width * width, (event.clientY - rect.top) / rect.height * height));
  });
  canvas.addEventListener("keydown", event => {
    const keys = {
      ArrowLeft: selected - 1, ArrowRight: selected + 1,
      ArrowDown: selected - 1, ArrowUp: selected + 1,
      PageDown: selected - 100, PageUp: selected + 100,
      Home: 0, End: points.length - 1
    };
    if (Object.hasOwn(keys, event.key)) {
      event.preventDefault();
      inspect(keys[event.key]);
    }
  });
  new ResizeObserver(() => {
    draw();
    inspect(selected);
  }).observe(canvas);
})();
