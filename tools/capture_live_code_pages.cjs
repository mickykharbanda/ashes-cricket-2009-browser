// Capture mapped-page metadata only. File-backed, unfaulted pages are not RAM
// pointers; never mistake the MMU's file identifier for a guest memory page.
const fs=require('node:fs');
const {chromium}=require('/Users/micky/.npm/_npx/31e32ef8478fbf80/node_modules/playwright');
(async()=>{
 const candidates=JSON.parse(fs.readFileSync('build/live-mmu-tables.json'));
 const chosen=candidates.find(c=>c.tables.filter(t=>[1,2,4].includes((parseInt(t.entry,16)>>>2)&7)).length>=2);
 if(!chosen) throw new Error('No verified RAM MMU candidate');
 const browser=await chromium.connectOverCDP('http://127.0.0.1:9349');
 const page=browser.contexts()[0].pages()[0];
 const result=await page.evaluate(mmu=>{
  const words=new Uint32Array(wasmMemory.buffer), bytes=new Uint8Array(wasmMemory.buffer);
  const pages=[];
  for(let address=0x400000;address<0x20f2000;address+=4096){
   const entry=words[(mmu>>>2)+(address>>>12)],type=(entry>>>2)&7;
   pages.push({address,entry,type});
  }
  function read(address){
   const entry=words[(mmu>>>2)+(address>>>12)],type=(entry>>>2)&7;
   if(![1,2,4].includes(type)) return {address,type,bytes:null};
   const host=((entry>>>12)*4096)+(address&4095);
   return {address,type,bytes:Array.from(bytes.subarray(host,host+32))};
  }
  return {mmu,pages,entryPointer:read(0x20f0a7d),entryCode:read(0x20f0b3e),originalTarget:read(0x9998d1),
   note:'BoxedWine MMU PageType: None=0, RAM=1, Code=2, File=3, CopyOnWrite=4; only Code proves decoder use.'};
 },chosen.mmu);
 fs.writeFileSync('build/live-code-pages.json',JSON.stringify(result,null,2));
 const counts={};for(const p of result.pages)counts[p.type]=(counts[p.type]||0)+1;
 console.log(JSON.stringify({counts,entryPointer:result.entryPointer,entryCode:result.entryCode,originalTarget:result.originalTarget}));
 process.exit(0);
})().catch(e=>{console.error(e);process.exit(1)});
