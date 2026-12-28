/*
 * Crop an image in the browser before it is uploaded.
 *
 * Works on any [data-crop] block (see templates/utils/image_crop_field.html).
 * When the form is submitted, the chosen file is swapped for the cropped one, so
 * the server receives an ordinary, already-cropped upload.
 */
document.querySelectorAll("[data-crop]").forEach((block) => {
  const wide = block.dataset.crop === "wide";
  const input = block.querySelector("input[type=file]");
  const editor = block.querySelector("[data-crop-editor]");
  const stage = block.querySelector("[data-crop-stage]");
  const image = stage.querySelector("img");
  const zoom = block.querySelector("[data-crop-zoom]");
  const error = block.querySelector("[data-crop-error]");
  const form = input.form;
  const ratio = wide ? 16 / 9 : 1;
  const maxWidth = wide ? 1200 : 512;

  let cropper = null;
  let url = null;
  let smallest = 1; // scale at which the image just fills the frame: 100% on the slider

  function close() {
    if (cropper) cropper.destroy();
    if (url) URL.revokeObjectURL(url);
    cropper = url = null;
    editor.hidden = true;
    error.hidden = true;
  }

  function open(file) {
    close();
    url = URL.createObjectURL(file);
    image.onerror = () => {
      close();
      input.value = "";
      error.hidden = false;
    };
    image.onload = () => {
      image.onload = null; // Cropper reloads the image itself
      editor.hidden = false;
      cropper = new Cropper(image, {
        aspectRatio: ratio,
        viewMode: 3, // the image always fills the frame
        autoCropArea: 1,
        dragMode: "move",
        cropBoxMovable: false,
        cropBoxResizable: false,
        toggleDragModeOnDblclick: false,
        guides: false,
        center: false,
        preview: block.querySelector("[data-crop-preview]"),
        ready() {
          const { width, naturalWidth } = cropper.getImageData();
          smallest = width / naturalWidth;
          zoom.value = 100;
          // Faces are usually near the top of a portrait
          if (!wide) cropper.setCanvasData({ top: 0 });
        },
        zoom(event) {
          const percent = Math.round((event.detail.ratio / smallest) * 100);
          if (percent > zoom.max) event.preventDefault();
          else zoom.value = percent;
        },
      });
    };
    image.src = url;
  }

  input.addEventListener("change", () => (input.files[0] ? open(input.files[0]) : close()));
  zoom.addEventListener("input", () => cropper && cropper.zoomTo((smallest * zoom.value) / 100));

  stage.addEventListener("keydown", (event) => {
    const move = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[event.key];
    if (!move || !cropper) return;
    event.preventDefault();
    cropper.move(...move);
  });

  form.addEventListener("submit", (event) => {
    if (!cropper) return;
    event.preventDefault();
    const original = input.files[0];
    // JPEG has no transparency, so only use it when the original was a JPEG
    const type = original.type === "image/jpeg" ? "image/jpeg" : "image/png";
    const name = original.name.replace(/\.[^.]*$/, "") + (type === "image/jpeg" ? ".jpg" : ".png");
    // Shrink large crops, but never enlarge small ones
    const width = Math.min(maxWidth, Math.round(cropper.getData().width));
    const canvas = cropper.getCroppedCanvas({ width, height: Math.round(width / ratio), imageSmoothingQuality: "high" });
    canvas.toBlob((blob) => {
      if (blob) {
        const files = new DataTransfer();
        files.items.add(new File([blob], name, { type }));
        input.files = files.files;
      }
      form.submit();
    }, type, 0.9);
  });

  // Cancelling the pop-up forgets the chosen file
  block.closest(".modal")?.addEventListener("hidden.bs.modal", () => {
    close();
    input.value = "";
  });
});
