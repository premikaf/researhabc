document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll("input[type='file'][data-max-bytes]").forEach((input) => {
  input.addEventListener("change", () => {
    const file = input.files[0];
    const exceedsLimit = file && file.size > Number(input.dataset.maxBytes);
    input.setCustomValidity(exceedsLimit ? "กรุณาเลือกไฟล์ขนาดไม่เกิน 8 MiB" : "");
    if (exceedsLimit) {
      input.reportValidity();
    }
  });
});
