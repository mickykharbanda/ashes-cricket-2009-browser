// Read-only inspection in an isolated Chrome profile. The original browser
// runtime and all guest memory remain unchanged. Close this owned browser on exit.
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('/Users/micky/.npm/_npx/31e32ef8478fbf80/node_modules/playwright');
const root = path.resolve(__dirname, '..');
(async () => {
  const output = path.join(root, 'output/playwright/runtime-pages');
  fs.mkdirSync(output, {recursive:true});
  const probes = JSON.parse(fs.readFileSync(path.join(root, 'build/runtime-page-probes.json')));
  const browser = await chromium.launch({channel:'chrome', headless:false,
    args:['--remote-debugging-port=9349'], timeout:60000});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:850}});
    page.on('pageerror', e => console.log('page error:', e.message));
    await page.goto('http://127.0.0.1:8048/boxedwine.html?app=ashes-no-videos&p=Cricket2009.exe&auto=true&storage=memory&extract=1&lazy=1', {waitUntil:'domcontentloaded'});
    for (let second=30;second<=240;second+=30) {
      await page.waitForTimeout(30000);
      const state = await page.evaluate(() => ({title:document.title,
        heap:typeof wasmMemory === 'undefined' ? null : wasmMemory.buffer.byteLength,
        text:document.body.innerText.slice(-500)}));
      console.log(second, JSON.stringify(state));
      if (second%60 === 0) await page.screenshot({path:path.join(output, `startup-${second}.png`), timeout:15000});
      if (second<180 || !state.heap) continue;
      const result = await page.evaluate(probes => {
        const bytes = new Uint8Array(wasmMemory.buffer);
        return probes.map(probe => {
          const pattern=probe.pattern;
          const matches=[];
          for(let found=bytes.indexOf(pattern[0]);found!==-1;found=bytes.indexOf(pattern[0],found+1)) {
            let same=true;
            for(let k=1;k<pattern.length;k++) if(bytes[found+k]!==pattern[k]) {same=false;break;}
            if(same && matches.length<32) {
              const start=found+probe.offset;
              matches.push({hostPage:found,bytes:Array.from(bytes.subarray(start,start+probe.length))});
            }
          }
          return {guestAddress:probe.address,matches};
        });
      }, probes);
      fs.writeFileSync(path.join(output, `pages-${second}.json`), JSON.stringify(result,null,2));
      console.log('Inspected pages:',result.map(r=>[r.guestAddress,r.matches.length]));
      if(second===240) break;
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
