// Run from the repository root with the isolated e2e sandbox on 8287 and Next on 3287.
const { chromium } = require('../../../web/node_modules/playwright');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '../project/assets/screens');
const cache = path.resolve(__dirname, '../../../.cache/film-lab');
const pool = '58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2';
const baseURL = 'http://localhost:3287';
const button = (p,name) => p.getByRole('button',{name,exact:typeof name === 'string'});
const home = p => p.evaluate(() => window.scrollTo(0,0));
const settle = async p => {
  await p.mouse.move(1,1);
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(380);
};
async function shot(p,name,loc=null) {
  await settle(p);
  const file = `${name}.png`;
  const options = {path:path.join(root,file),animations:'disabled',caret:'hide'};
  if(loc) await loc.screenshot(options); else await p.screenshot(options);
  const data = await p.locator('main').innerText();
  fs.writeFileSync(path.join(cache,`${name}.txt`),data);
  const headings = await p.locator('main h1,main h2,main h3, main [role=group][aria-label*=Candlestick]').evaluateAll(els=>els.filter(el=>el.offsetHeight).map(el=>[el.innerText.slice(0,34), ...['x','y','width','height'].map(k=>Math.round(el.getBoundingClientRect()[k]))]));
  fs.writeFileSync(path.join(cache,`${name}.json`),JSON.stringify(headings));
  process.stdout.write(`${file}\n`);
}
async function lab(p) {
  await p.goto('/lab');
  await button(p,'Skip guide').click();
  const target=p.locator('#market-selection li').filter({hasText:pool});
  await target.waitFor();
  await home(p); await shot(p,'lab');
  await button(target,'Select pool').click();
  await p.locator('#market-selection').evaluate(el=>el.scrollIntoView({block:'start'}));
  await shot(p,'pool');
  await button(p,'Continue to strategy').click();
  await button(p,'Use EMA crossover').click();
  await home(p);await shot(p,'starter');
  await button(p,'Continue to history').click();
  await button(p,/Use this pool.s available range/).click();
  const loaded=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/dataset');
  await button(p,'Validate historical data').click();
  const response=await loaded;
  assert.equal(response.ok(),true);
  const {dataset:d,candles}=await response.json();
  assert.equal(d.pool_id,pool);assert.equal(d.provider,'coingecko');assert.equal(d.timeframe,'1h');
  assert.equal(d.missing_intervals,0);assert.equal(candles.length,d.candle_count);
  assert.ok(candles.every((v,i)=>!v.flags&&(!i||v.ts===candles[i-1].ts+3600)));
  await button(p,'Review backtest').waitFor();
  await home(p);await shot(p,'validated');
  await button(p,'Inspect validated market chart').click();
  const chart=p.getByRole('group',{name:/Candlestick price/});
  await chart.locator('canvas').first().waitFor();
  await chart.evaluate(el=>el.scrollIntoView({block:'center'}));
  await settle(p);await shot(p,'market',chart);
  const rect=await chart.boundingBox();
  await p.mouse.move(rect.x+rect.width*.68,rect.y+rect.height*.42);
  await p.mouse.wheel(0,-320);await p.waitForTimeout(600);
  await shot(p,'candles',chart);
  await button(p,'Close market chart').click();
  await button(p,'Review backtest').click();
  await p.getByRole('heading',{name:'Backtest ready'}).waitFor();
  await home(p);await shot(p,'review');
  await p.getByText('Risk and execution costs',{exact:true}).evaluate(el=>el.scrollIntoView({block:'center'}));
  await shot(p,'costs');
  const info={market:d.pair,pool,interval:d.timeframe,provider:d.provider,from:d.requested_start,to:d.requested_end,candles:d.candle_count,missing:d.missing_intervals,fingerprint:d.fingerprint};
  const store=()=>fs.writeFileSync(path.join(root,'history.json'),JSON.stringify(info,null,2)+'\n');
  store();
  const returned=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/runs' && r.request().method()==='POST',{timeout:100000});
  await button(p,'Run backtest').click();
  const result=await returned;
  info.status=result.status();store();
  if(!result.ok()) {process.stdout.write(`Run unavailable: ${result.status()}\n`);return;}
  const {mode,run}=await result.json();
  assert.equal(mode,'live');assert.equal(run.manifest.validation.datasets[pool].fingerprint,d.fingerprint);
  const strategy=JSON.parse(run.manifest.strategy);
  assert.equal(strategy.entry.all[0].left.period,20);assert.equal(strategy.entry.all[0].right.period,50);
  await p.getByRole('heading',{name:'Backtest results'}).waitFor();
  assert.ok(p.url().includes(run.run_id));
  Object.assign(info,{simulation:run.run_id,strategy:strategy.name,engine:run.manifest.engine_version});store();
  await home(p);await shot(p,'result');
  await p.getByRole('link',{name:'Report for this run'}).click();
  await p.waitForURL('**/reports?run=*');
  await p.getByRole('heading',{name:'Reports',exact:true}).waitFor();
  await p.waitForLoadState('networkidle');await home(p);await shot(p,'report');
}
async function editor(p) {
  await p.goto(`/strategies/new?starter=ema&interval=1h&pool=${pool}&start=1781175600&end=1797015600`);
  const nav=p.getByRole('navigation',{name:'Strategy sections'});
  await nav.waitFor();await p.waitForLoadState('networkidle');
  for (const [ix,name] of ['details','history','entry','exit','risk'].entries()) {
    await nav.getByRole('button').nth(ix).click();
    await home(p);await shot(p,name);
    if(ix===4){await p.evaluate(()=>window.scrollTo(0,document.body.scrollHeight));await shot(p,'risk-bottom');}
  }
}
async function synthetic(p) {
  await p.goto('/synthetic');
  const field = label => p.locator('label').filter({hasText:new RegExp('^'+label)}).locator('input,select').first();
  await field('Generation mode').selectOption('focused');
  await field('Dataset name').fill('Resistance breakout');
  const panel=p.locator('#generation-heading').locator('..');
  await shot(p,'generator',panel);
  async function action(label) {
    const pending=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/synthetic',{timeout:110000});
    await button(p,label).click();const res=await pending;
    assert.equal(res.status(),200);return res.json();
  }
  const generated=await action('Generate dataset');
  await p.getByRole('slider').waitFor();await shot(p,'generated',panel);
  const data=await action('Run full benchmark');
  assert.deepEqual(generated.candles,data.candles);
  const match=data.evaluation.cases.find(c=>c.verdict==='true_positive');
  const event=data.predictions.events.find(e=>e.id===match?.prediction_id);
  assert.ok(event);
  const slider=p.getByRole('slider');
  const board=p.locator('#synthetic-chart-heading').locator('..');
  const start=event.candle_index-23;
  assert.ok(start>0);
  await slider.fill(String(start));await settle(p);
  await button(p,'Play').click();
  await p.waitForFunction(v=>Number(document.querySelector('input[type=range]').value)>v,start);
  await button(p,'Pause').click();
  const chart=p.getByRole('group',{name:/Candlestick price/});
  await chart.locator('canvas').first().waitFor();
  await slider.fill(String(start));await settle(p);
  await shot(p,'replay-start',board);
  const dir=path.join(cache,'replay');fs.mkdirSync(dir,{recursive:true});
  for(let i=0;i<25;i++) {
    if(i) await button(p,'Next candle').click();
    await p.mouse.move(1,1);
    await p.waitForFunction(v=>Number(document.querySelector('input[type=range]').value)===v,start+i);
    await p.waitForTimeout(180);
    await chart.screenshot({path:path.join(dir,`${String(i).padStart(2,'0')}.png`)});
    if(i===23) {
      await p.getByLabel('Detected pattern inspector').getByText(/Resistance trendline/).first().waitFor({state:'attached'});
      await shot(p,'inspection',board);
      await shot(p,'inspector',p.getByLabel('Detected pattern inspector'));
    }
  }
  fs.writeFileSync(path.join(root,'synthetic.json'),JSON.stringify({source:'SYNTH-USD, synthetic test data',seed:42,scenario:await field('Focused scenario').inputValue(),frames:25,firstIndex:start,detectedAt:event.candle_index,repeatMatch:true},null,2)+'\n');
}
(async()=>{
  const b=await chromium.launch({executablePath:chromium.executablePath()});
  fs.mkdirSync(root,{recursive:true});
  const p=await b.newPage({baseURL,viewport:{width:1920,height:1080},deviceScaleFactor:1,locale:'en-GB',timezoneId:'UTC',colorScheme:'dark',reducedMotion:'reduce',serviceWorkers:'block'});
  p.setDefaultTimeout(34000);
  p.on('pageerror',e=>process.stderr.write(`${e.message.slice(0,150)}\n`));
  await p.route('**/*',r=>new URL(r.request().url()).origin===baseURL?r.continue():r.abort());
  try {await ({lab,editor,synthetic})[process.argv[2]](p);} catch(e){
    process.stderr.write((await p.locator('body').innerText()).slice(-650)+'\n');throw e;
  } finally {await b.close();}
})().catch(e=>{process.stderr.write(e.stack.slice(0,1000));process.exitCode=1});
