const FULL_WIDTH = 3840;

const images = [...document.querySelectorAll(".body figure > img")];

function fullSize(img) {
  return img.dataset.full || img.src
    .replace(/\/image\/fetch\/([^/]*?)w_\d+/, `/image/fetch/$1w_${FULL_WIDTH}`)
    .replace(/resize:fit:\d+/, `resize:fit:${FULL_WIDTH}`);
}

function captionOf(img) {
  const caption = img.closest("figure").querySelector("figcaption");
  return caption ? caption.innerHTML : "";
}

if (images.length) {
  const viewer = document.createElement("dialog");
  viewer.className = "viewer";
  viewer.tabIndex = -1;
  viewer.setAttribute("aria-label", "image viewer");
  viewer.innerHTML = `
    <figure>
      <img alt="" />
      <figcaption></figcaption>
    </figure>
    <p class="count" aria-live="polite"></p>
    <button class="close" type="button" aria-label="close">×</button>
    <button class="step previous" type="button" aria-label="previous image">←</button>
    <button class="step next" type="button" aria-label="next image">→</button>
  `;
  document.body.append(viewer);

  const shown = viewer.querySelector("img");
  const caption = viewer.querySelector("figcaption");
  const count = viewer.querySelector(".count");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let index = 0;
  let opener = null;

  viewer.classList.toggle("single", images.length === 1);

  function show(i) {
    index = (i + images.length) % images.length;
    const img = images[index];
    const preview = img.currentSrc || img.src;
    const full = fullSize(img);
    shown.src = preview;
    shown.alt = img.alt;
    shown.width = img.naturalWidth || img.width;
    shown.height = img.naturalHeight || img.height;
    caption.innerHTML = captionOf(img);
    caption.hidden = !caption.innerHTML;
    count.textContent = `${index + 1} / ${images.length}`;
    if (full !== preview) {
      const loader = new Image();
      loader.onload = () => {
        if (images[index] === img) shown.src = full;
      };
      loader.src = full;
    }
    [images[index - 1], images[index + 1]].forEach((neighbor) => {
      if (neighbor) new Image().src = fullSize(neighbor);
    });
  }

  function grow(from) {
    if (calm.matches) return;
    const start = from.getBoundingClientRect();
    const end = shown.getBoundingClientRect();
    if (!end.width || !start.width) return;
    const scale = start.width / end.width;
    const dx = start.left + start.width / 2 - (end.left + end.width / 2);
    const dy = start.top + start.height / 2 - (end.top + end.height / 2);
    shown.animate(
      [{ transform: `translate(${dx}px, ${dy}px) scale(${scale})` }, { transform: "none" }],
      { duration: 280, easing: "cubic-bezier(0.2, 0, 0, 1)" },
    );
  }

  function open(img) {
    opener = img;
    show(images.indexOf(img));
    viewer.showModal();
    viewer.focus();
    document.documentElement.classList.add("viewing");
    grow(img);
  }

  function close() {
    viewer.close();
  }

  viewer.addEventListener("close", () => {
    document.documentElement.classList.remove("viewing");
    const current = images[index];
    if (opener && current !== opener) current.scrollIntoView({ block: "center" });
    current.focus({ preventScroll: true });
  });

  images.forEach((img) => {
    img.tabIndex = 0;
    img.setAttribute("role", "button");
    img.setAttribute("aria-label", img.alt ? `enlarge: ${img.alt}` : "enlarge image");
    img.addEventListener("click", () => open(img));
    img.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open(img);
      }
    });
  });

  viewer.querySelector(".previous").addEventListener("click", (event) => {
    event.stopPropagation();
    show(index - 1);
  });
  viewer.querySelector(".next").addEventListener("click", (event) => {
    event.stopPropagation();
    show(index + 1);
  });
  viewer.addEventListener("click", (event) => {
    if (!event.target.closest("figcaption a")) close();
  });

  viewer.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") show(index - 1);
    if (event.key === "ArrowRight") show(index + 1);
  });

  let touch = null;
  viewer.addEventListener(
    "touchstart",
    (event) => {
      touch = event.touches.length === 1 ? { x: event.touches[0].clientX, y: event.touches[0].clientY } : null;
    },
    { passive: true },
  );
  viewer.addEventListener("touchend", (event) => {
    if (!touch || window.visualViewport?.scale > 1) return;
    const dx = event.changedTouches[0].clientX - touch.x;
    const dy = event.changedTouches[0].clientY - touch.y;
    touch = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) && images.length > 1) {
      event.preventDefault();
      show(dx < 0 ? index + 1 : index - 1);
    } else if (dy > 80 && dy > Math.abs(dx)) {
      event.preventDefault();
      close();
    }
  });
}
