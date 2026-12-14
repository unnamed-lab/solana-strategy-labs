import { mkdir, readdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright';

const OUT=path.resolve('../docs/audit');
const REF=path.resolve('../docs/ui-design');
const pairs={runs:'Neon Green Strategy Lab Dashboard.webp',strategies:'Neon Strategy Lab Dashboard.png',universe:'Solana DEX Universe Dashboard.png',reports:'Strategy Lab Performance Dashboard.png',settings:'Strategy Lab Settings Dashboard.png'};
await mkdir(path.join(OUT,'comparisons'),{recursive:true});
const browser=await chromium.launch({channel:'chrome'});
const page=await browser.newPage({viewport:{width:3344,height:981}});
try{
  for(const [route,reference] of Object.entries(pairs)){
    const html=`<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#06110c;color:white;font:16px sans-serif}header{height:40px;display:flex;align-items:center;padding-left:12px}section{display:flex}img{width:1672px;height:941px;object-fit:contain}</style><header>Reference (left): ${reference}. Actual (right): /${route}, 9 Dec 2026, cached application. Different figures are not replaced.</header><section><img src="${pathToFileURL(path.join(REF,reference))}"><img src="${pathToFileURL(path.join(OUT,`screenshots/${route}-1672.png`))}"></section>`;
    const file=path.join(OUT,`comparisons/${route}.html`);await writeFile(file,html);
    await page.goto(pathToFileURL(file).href);await page.locator('img').evaluateAll(nodes=>Promise.all(nodes.map(n=>n.decode())));
    await page.screenshot({path:path.join(OUT,`comparisons/${route}-side-by-side.png`)});
  }
  const inventory=[];
  for(const name of await readdir(REF))if(/\.(png|webp)$/i.test(name)){
    await page.goto(pathToFileURL(path.join(REF,name)).href);
    inventory.push(await page.locator('img').evaluate((n,name)=>({file:name,width:n.naturalWidth,height:n.naturalHeight}),name));
  }
  await writeFile(path.join(OUT,'reference-inventory.json'),JSON.stringify(inventory,null,2));
}finally{await browser.close();}
function luminance(hex){return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);}
const ratios=[];for(const ink of ['#6d8377','#93a89b','#eaf2ec'])for(const surface of ['#04120d','#071a12','#0a2117','#0d2a1d']){
 const [a,b]=[luminance(ink),luminance(surface)].sort((a,b)=>b-a);const ratio=(a+.05)/(b+.05);ratios.push({text:ink,surface,contrast:Number(ratio.toFixed(3)),aaNormalText:ratio>=4.5});
}
await writeFile(path.join(OUT,'token-contrast.json'),JSON.stringify(ratios,null,2));
console.log('Five side-by-side comparisons, full reference inventory and token contrast saved.');
