export const MAX_DOCUMENT_BYTES = 25 * 1024 * 1024;
export const MAX_PDF_PAGES = 30;
const MAX_TEXT_CHARACTERS = 50_000;
const MIN_NATIVE_TEXT_LENGTH = 80;

let pdfjsPromise;

async function getPdfjs() {
  if (!pdfjsPromise) {
    pdfjsPromise = Promise.all([
      import("pdfjs-dist"),
      import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
    ]).then(([pdfjs, workerUrl]) => {
      pdfjs.GlobalWorkerOptions.workerSrc = workerUrl.default;
      return pdfjs;
    });
  }
  return pdfjsPromise;
}

function isPdf(file) {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

function appendPageText(current, next) {
  const combined = current ? `${current}\n\n${next}` : next;
  if (combined.length > MAX_TEXT_CHARACTERS) {
    throw new Error(`Extracted text exceeds the ${MAX_TEXT_CHARACTERS.toLocaleString()} character limit.`);
  }
  return combined;
}

export async function extractDocumentText(file, onProgress = () => {}) {
  if (file.size > MAX_DOCUMENT_BYTES) {
    throw new Error("Choose a document no larger than 25 MB.");
  }

  let worker;
  const recognize = async (canvas) => {
    if (!worker) {
      const { createWorker } = await import("tesseract.js");
      worker = await createWorker("eng+hin", 1, {
        logger: (event) => {
          if (event.status === "recognizing text") {
            onProgress(`Recognizing text (${Math.round(event.progress * 100)}%)…`);
          }
        },
      });
    }
    const result = await worker.recognize(canvas);
    return result.data.text.trim();
  };

  try {
    if (isPdf(file)) {
      const pdfjs = await getPdfjs();
      const pdf = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
      try {
        if (pdf.numPages > MAX_PDF_PAGES) {
          throw new Error(`This PDF has ${pdf.numPages} pages. The limit is ${MAX_PDF_PAGES}.`);
        }

        let documentText = "";
        for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
          onProgress(`Reading PDF page ${pageNumber} of ${pdf.numPages}…`);
          const page = await pdf.getPage(pageNumber);
          try {
            const textContent = await page.getTextContent();
            const nativeText = textContent.items
              .map((item) => `${item.str || ""}${item.hasEOL ? "\n" : " "}`)
              .join("")
              .trim();
            let pageText = nativeText;

            if (nativeText.length < MIN_NATIVE_TEXT_LENGTH) {
              const baseViewport = page.getViewport({ scale: 1 });
              const largestDimension = Math.max(baseViewport.width, baseViewport.height);
              const scale = Math.min(2, Math.max(0.5, 2400 / largestDimension));
              const viewport = page.getViewport({ scale });
              const canvas = document.createElement("canvas");
              canvas.width = Math.ceil(viewport.width);
              canvas.height = Math.ceil(viewport.height);
              try {
                await page.render({
                  canvasContext: canvas.getContext("2d"),
                  viewport,
                }).promise;
                const ocrText = await recognize(canvas);
                if (ocrText.length > nativeText.length) pageText = ocrText;
              } catch (error) {
                if (!nativeText) throw error;
              } finally {
                canvas.width = 0;
                canvas.height = 0;
              }
            }

            if (pageText) documentText = appendPageText(documentText, pageText);
          } finally {
            page.cleanup();
          }
        }
        return documentText;
      } finally {
        await pdf.destroy();
      }
    }

    const extension = file.name.toLowerCase().split(".").pop();
    if (!["png", "jpg", "jpeg", "webp", "bmp"].includes(extension)) {
      throw new Error("Choose a PDF, PNG, JPG, WEBP, or BMP file.");
    }
    onProgress("Recognizing image text…");
    const bitmap = await createImageBitmap(file);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    bitmap.close();
    try {
      const text = await recognize(canvas);
      if (!text) throw new Error("No readable text was found. Try a sharper, brighter photo.");
      return text;
    } finally {
      canvas.width = 0;
      canvas.height = 0;
    }
  } finally {
    if (worker) await worker.terminate();
  }
}
