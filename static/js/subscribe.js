document.querySelectorAll(".subscribe .field").forEach((field) => {
  const frame = field.querySelector("iframe");
  window.addEventListener("blur", () => {
    setTimeout(() => {
      if (document.activeElement === frame) field.classList.add("active");
    });
  });
});
