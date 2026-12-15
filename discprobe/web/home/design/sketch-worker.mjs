// The preview page's picture of a work: 1200 px square takes about 200 ms to compose and paint, so it is made here,
// off the page's thread, by the same code as EditorUI.preview(size, true). One message, one answer:
// { document, pixels: Map(layer id -> RGBA), size } -> { rgba, size, slots: label slots in use } or { error }.
import { compose, grid } from "./editor-ops.mjs";
import { identityPixels } from "./editor-materials.mjs";

self.onmessage = ({ data: { document, pixels, size } }) => {
  try {
    const labels = compose(document, grid(size), { rasterPixels: pixels }), rgba = identityPixels(labels, document.materials, size);
    self.postMessage({ rgba, size, slots: [...new Set(labels)] }, [rgba.buffer]);
  } catch (error) {
    self.postMessage({ error: String(error?.message ?? error) });
  }
};
