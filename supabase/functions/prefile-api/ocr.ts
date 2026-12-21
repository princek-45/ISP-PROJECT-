// OCR for scanned PDFs: Gemini reads the pages that have no selectable text, word for word (the live site has no Windows OCR).
// OCR can misread; a fact is still kept only if its quote is word for word in this text (verify() in reader.ts), so a misread number fails.
import { geminiPost } from "./reader.ts";
const MAX_OCR_PAGES = 10; // shortcut: bounds the Edge function's time and the reply size; upgrade by reading long scans in batches of pages

const base64 = (b: Uint8Array) => { let s = ""; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(s); };

export async function ocrPdf(bytes: Uint8Array, pages: number, key: string, request?: typeof fetch): Promise<string[]> {
  const system = "You are an OCR engine. Copy the printed text of each page exactly as written: same words, numbers, dates, spelling and order. Do not correct, translate, summarise or add anything. Write [illegible] where text cannot be read.";
  const ask = `The PDF has ${pages} pages. Return a JSON array of exactly ${pages} strings: the text of page 1, then page 2, and so on. Use an empty string for a blank page.`;
  const reply = await geminiPost(key, { systemInstruction: { parts: [{ text: system }] },
    contents: [{ role: "user", parts: [{ inlineData: { mimeType: "application/pdf", data: base64(bytes) } }, { text: ask }] }],
    generationConfig: { temperature: 0, maxOutputTokens: 16384, responseMimeType: "application/json", responseSchema: { type: "ARRAY", items: { type: "STRING" } } } }, request);
  const out = reply?.candidates?.[0]?.content?.parts?.filter((p: any) => !p.thought && typeof p.text === "string").map((p: any) => p.text).join("");
  const text = JSON.parse(out || "null");
  if (!Array.isArray(text) || text.length !== pages || text.some((t) => typeof t !== "string")) throw new Error("OCR gave an unusable answer");
  return text;
}

/** The page texts with OCR filled into the blank pages. Throws if OCR is needed but cannot be done. */
export async function fillBlankPages(text: string[], bytes: Uint8Array, key: string | undefined, request?: typeof fetch): Promise<string[]> {
  if (!text.some((t) => !t.trim())) return text;
  if (!key || text.length > MAX_OCR_PAGES) throw new Error("OCR not possible");
  const ocr = await ocrPdf(bytes, text.length, key, request);
  return text.map((t, i) => t.trim() ? t : ocr[i]);
}
