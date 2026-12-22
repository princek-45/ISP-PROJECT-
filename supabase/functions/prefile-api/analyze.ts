// Reads the text out of the uploaded PDFs, then hands it to the five agents (pipeline.ts).
import { extractText, getDocumentProxy } from "npm:unpdf@3.1.0";
import { analyzePages, slots } from "./pipeline.ts";
import { fillBlankPages } from "./ocr.ts";
export { slots };
export async function analyze(admin:any, docs:any[]){
 const pages:Record<string,string[]>={}, bad:string[]=[];
 // Bound extraction to avoid exhausting the Edge runtime; unsupported content is explicitly blocked.
 let total=0;const key=[Deno.env.get("GEMINI_API_KEY"),Deno.env.get("GEMINI_API_KEY_2")].filter(Boolean).join(",")||undefined;
 for(const d of docs){
  if(d.mime_type!=="application/pdf"||d.byte_size>4_000_000||(total+=d.byte_size)>12_000_000){bad.push(d.file_name);continue;}
  try {
   const {data,error}=await admin.storage.from("prefile-documents").download(d.path);
   if(error||!data)throw Error("Download failed");
   const bytes=new Uint8Array(await data.arrayBuffer()),pdf=await getDocumentProxy(bytes.slice(),{isEvalSupported:false}); // pdf.js takes its own copy; the original goes to OCR
   try{
    if(pdf.numPages>30)throw Error("Too many pages");
    let {text}=await extractText(pdf,{mergePages:false});
    if(!Array.isArray(text))throw Error("No text");
    try{text=await fillBlankPages(text,bytes,key);}catch(e){console.error("OCR skipped",e instanceof Error?e.message:e);} // a scan the reader cannot OCR stays blank and is reported unreadable
    if(!text.some(p=>p.trim()))throw Error("No text");
    pages[d.file_name]=text.map(x=>x.replace(/\r\n?/g,"\n").slice(0,100000));
    if(text.some(x=>!x.trim()||x.length>100000))bad.push(d.file_name+" (partially unreadable)");
   }finally{await (pdf as any).destroy?.();} // unpdf's proxy has no destroy(); calling it threw and marked every readable file unreadable
  }catch{if(!(d.file_name in pages))bad.push(d.file_name);}
 }
 return await analyzePages(pages,docs,bad,key);
}
