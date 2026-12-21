// Draws a report (the lines from reports.ts) as a PDF that looks like the local one: the yellow tag, the coloured
// verdict box, blue headings, bordered tables and the shaded filing package. The PDF library is passed in so Node can test this.
import type { Line } from "./reports.ts";
type Lib = { PDFDocument: any; StandardFonts: any; rgb: any };
const W = 595, H = 842, M = 44, CW = W - 2 * M;

export async function renderPdf({ PDFDocument, StandardFonts, rgb }: Lib, lines: Line[]): Promise<Uint8Array> {
  const pdf = await PDFDocument.create(), font = await pdf.embedFont(StandardFonts.Helvetica), bold = await pdf.embedFont(StandardFonts.HelveticaBold), mono = await pdf.embedFont(StandardFonts.Courier);
  const ink = rgb(0.106, 0.137, 0.2), blue = rgb(0.141, 0.341, 0.839), grey = rgb(0.4, 0.447, 0.522), line = rgb(0.875, 0.898, 0.941), head = rgb(0.933, 0.945, 0.965), shade = rgb(0.965, 0.973, 0.984);
  const tone = { tag: [rgb(1, 0.945, 0.812), rgb(0.604, 0.384, 0)], bigr: [rgb(0.992, 0.894, 0.882), rgb(0.706, 0.137, 0.094)], bigg: [rgb(0.89, 0.961, 0.914), rgb(0.09, 0.502, 0.239)] } as Record<string, any[]>;
  let page: any, y = 0;
  const clean = (s: unknown) => String(s ?? "").replace(/[^\x20-\x7E]/g, " ").trim();
  const room = (h: number) => { if (!page || y - h < M) { page = pdf.addPage([W, H]); y = H - M; } };
  const wrap = (s: string, f: any, sz: number, width: number) => {
    const out: string[] = []; let cur = "";
    for (const w of s.split(" ")) { const t = cur ? cur + " " + w : w; if (cur && f.widthOfTextAtSize(t, sz) > width) { out.push(cur); cur = w; } else cur = t; }
    out.push(cur); return out;
  };
  const para = (s: string, f: any, sz: number, color: any, x = M, width = CW) => {
    for (const l of wrap(clean(s), f, sz, width)) { room(sz + 5); page.drawText(l || " ", { x, y: y - sz, font: f, size: sz, color }); y -= sz + 5; }
  };
  const box = (s: string, kind: string, sz: number, h: number, padX: number) => { // a filled box with one line of bold text
    const [bg, fg] = tone[kind], t = clean(s), w = kind === "tag" ? bold.widthOfTextAtSize(t, sz) + 2 * padX : CW;
    room(h + 8); page.drawRectangle({ x: M, y: y - h, width: w, height: h, color: bg });
    page.drawText(t, { x: M + padX, y: y - h / 2 - sz / 3, font: bold, size: sz, color: fg }); y -= h + 8;
  };
  const table = (t: { head: string[]; rows: string[][]; w: number[] }) => {
    const sz = 9.5, pad = 6, xs = t.w.map((_, i) => M + t.w.slice(0, i).reduce((a, b) => a + b, 0) * CW);
    const draw = (cells: string[], f: any, isHead: boolean) => {
      const cols = cells.map((c, i) => wrap(clean(c), f, isHead ? 8.5 : sz, t.w[i] * CW - 2 * pad)), n = Math.max(...cols.map((c) => c.length)), h = n * (sz + 3) + 2 * pad - 3;
      room(h);
      cols.forEach((ls, i) => {
        page.drawRectangle({ x: xs[i], y: y - h, width: t.w[i] * CW, height: h, color: isHead ? head : undefined, borderColor: line, borderWidth: 0.7 });
        ls.forEach((l, k) => page.drawText(isHead ? l.toUpperCase() : l, { x: xs[i] + pad, y: y - pad - sz + 2 - k * (sz + 3), font: f, size: isHead ? 8.5 : sz, color: ink }));
      });
      y -= h;
    };
    draw(t.head, bold, true); for (const r of t.rows) draw(r, font, false); y -= 8; // shortcut: the header is not repeated on a new page; upgrade if a table ever runs past one page
  };
  for (const [n, [kind, v]] of lines.entries()) {
    if (kind === "table") { table(v as any); continue; }
    const s = v as string;
    if (kind === "tag") box(s, "tag", 9, 18, 10);
    else if (kind === "bigr" || kind === "bigg") box(s, kind, 17, 38, 14);
    else if (kind === "h1") { y -= 6; para(s, bold, 22, ink); y -= 2; }
    else if (kind === "h2") { y -= 12; para(s, bold, 13, blue); y -= 2; }
    else if (kind === "b") para(s, bold, 10.5, ink);
    else if (kind === "small") para(s, font, 9, grey);
    else if (kind === "li") { room(16); page.drawCircle({ x: M + 5, y: y - 7, size: 1.8, color: ink }); para(s, font, 10.5, ink, M + 16, CW - 16); }
    else if (kind === "pre") for (const l of wrap(clean(s) || " ", mono, 8.5, CW - 16)) { room(13); page.drawRectangle({ x: M, y: y - 13, width: CW, height: 13, color: shade }); page.drawText(l, { x: M + 8, y: y - 10, font: mono, size: 8.5, color: ink }); y -= 13; }
    else para(s, font, 10.5, ink);
    if (kind === "pre" && lines[n + 1]?.[0] !== "pre") y -= 8;
  }
  return await pdf.save();
}
