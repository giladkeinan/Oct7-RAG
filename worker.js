// מקודד את השאלה עם multilingual-e5-small מחוץ לתהליכון הראשי, כדי שהדף לא ייתקע.
import { pipeline, env } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2";

env.allowLocalModels = false;
let extractor = null;

self.onmessage = async ({ data }) => {
  try {
    if (data.type === "load") {
      extractor = await pipeline("feature-extraction", data.model, {
        dtype: "q8",
        progress_callback: (p) => {
          if (p.status === "progress" && p.file?.endsWith(".onnx")) self.postMessage({ type: "progress", value: p.progress });
        },
      });
      self.postMessage({ type: "ready" });
    } else if (data.type === "embed") {
      const out = await extractor("query: " + data.text, { pooling: "mean", normalize: true });
      self.postMessage({ type: "vector", id: data.id, vector: out.data });
    }
  } catch (e) {
    self.postMessage({ type: "error", id: data.id, message: String(e?.message || e) });
  }
};
