import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const OUT = path.resolve('../docs/audit');
const browser = await chromium.launch({ channel: 'chrome' });
const result = { date: new Date().toISOString(), checks: [], screenshots: [] };
async function check(name, fn) { try { result.checks.push({ name, evidence: await fn(), status:'executed' }); } catch(e) { result.checks.push({name,status:'failed or blocked',error:e.message}); } }
async function shot(page,name,state) { await page.screenshot({path:path.join(OUT,`screenshots/${name}.png`),caret:'initial',fullPage:false}); result.screenshots.push({file:`screenshots/${name}.png`,route:new URL(page.url()).pathname,viewport:page.viewportSize(),state}); }
try {
  await check('Market label controls, unsupported history and no-match search',async()=>{
    const page=await browser.newPage({viewport:{width:1672,height:941}});
    await page.goto('http://localhost:3100/lab',{waitUntil:'domcontentloaded'});
    await page.getByTestId('market-close').waitFor();
    const market=page.getByTestId('market-browser');
    await market.locator('label').filter({has:page.locator('input[name="market-interval"][value="1h"]')}).click();
    await page.waitForTimeout(500);
    await shot(page,'market-hourly-final','Live cache, hourly selection, actual available/missing state');
    await market.locator('label').filter({has:page.locator('input[name="market-category"][value="stock"]')}).click();
    await page.getByText('No cached catalogue',{exact:true}).waitFor();
    await shot(page,'market-stock-missing-final','Stock catalogue not configured, no substitute');
    await market.locator('label').filter({has:page.locator('input[name="market-category"][value="forex"]')}).click();
    await page.getByText('No cached catalogue',{exact:true}).waitFor();
    await shot(page,'market-forex-missing-final','Forex catalogue not configured');
    return {stock:'empty',forex:'empty',note:'Visible labels clicked, not visually hidden radio input. Earlier .check failures were harness selectors, not failed user controls.'};
  });
  await check('Pool chart actual quick intervals and candle gestures',async()=>{
    const page=await browser.newPage({viewport:{width:1672,height:941}});
    await page.goto('http://localhost:3101/lab',{waitUntil:'domcontentloaded'});
    await page.locator('summary').filter({hasText:'Solana pool strategy lab'}).click();
    const chart=page.getByRole('group',{name:'Candlestick price chart with volume, indicators and trade markers',exact:true});
    await chart.locator('canvas').first().waitFor();
    await chart.scrollIntoViewIfNeeded();
    const frames=[];
    for(const interval of ['1h','4h','1D','15m']){
      const request=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/candles');
      await page.getByRole('button',{name:interval,exact:true}).click();
      const response=await request;
      const body=await response.json();
      frames.push({requested:interval,status:response.status(),timeframe:body.series?.timeframe ?? body.timeframe,keys:Object.keys(body)});
    }
    await chart.focus(); await page.keyboard.press('ArrowLeft');
    const box=await chart.boundingBox();
    await page.mouse.move(box.x+box.width/2,box.y+100); await page.mouse.wheel(0,-500); await page.mouse.wheel(0,700);
    await page.mouse.down();await page.mouse.move(box.x+box.width/2+120,box.y+100,{steps:6});await page.mouse.up();
    await shot(page,'sandbox-chart-intervals','Synthetic pool, interval switching and gestures; no data authenticity claim');
    return frames;
  });
  await check('Saved strategy create edit reload and cross-context privacy',async()=>{
    const page=await browser.newPage({viewport:{width:1672,height:941}});
    await page.goto('http://localhost:3101/strategies',{waitUntil:'domcontentloaded'});
    await page.getByRole('button',{name:'New strategy',exact:true}).click();
    await page.getByRole('textbox',{name:/Strategy name/}).fill('Synthetic focused audit draft');
    await page.getByRole('button',{name:'Create strategy',exact:true}).click();
    await page.waitForURL(/strategy=/);
    const id=new URL(page.url()).searchParams.get('strategy');
    const editor=page.getByLabel('Strategy JSON',{exact:true});
    await editor.waitFor();
    const document=JSON.parse(await editor.inputValue());document.name='Synthetic focused audit edited';
    await editor.fill(JSON.stringify(document,null,2));
    const responsePromise=page.waitForResponse(r=>r.request().method()==='PATCH'&&new URL(r.url()).pathname===`/api/strategies/${id}`);
    await page.getByRole('button',{name:'Save draft',exact:true}).click();
    const response=await responsePromise;const body=await response.json();
    assert.equal(response.status(),200);
    await page.reload({waitUntil:'domcontentloaded'});await editor.waitFor();
    await page.waitForFunction(()=>document.querySelector('#saved-strategy-document')?.value.includes('Synthetic focused audit edited'));
    await editor.scrollIntoViewIfNeeded();await shot(page,'sandbox-strategy-persisted','Saved synthetic guest draft survives reload');
    const other=await browser.newContext();await other.request.get('http://localhost:3101/api/strategies/session');
    const foreign=await other.request.get(`http://localhost:3101/api/strategies/${id}`);await other.close();
    return {created:true,savedStatus:response.status(),revision:body.strategy?.revision,persisted:true,otherGuestReadStatus:foreign.status()};
  });
}finally{await writeFile(path.join(OUT,'focused-browser.json'),JSON.stringify(result,null,2));await browser.close();}
console.log(JSON.stringify(result,null,2));
