"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState, type ReactElement } from "react";

import { PriceChart } from "@/components/lab/price-chart";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/primitives";
import { FormationInspector } from "@/components/synthetic/formation-inspector";
import { OverlayControls } from "@/components/synthetic/overlay-controls";
import { DEFAULT_SYNTHETIC_RELEVANCE, DEFAULT_SYNTHETIC_VISIBILITY, patternName, patternState, reachedFormations, reachedSynthetic, visibleSyntheticOverlays, type SyntheticRelevance, type SyntheticVisibility } from "@/lib/charts/synthetic-replay";
import { SyntheticConfigSchema, SyntheticExperimentSchema, type SyntheticConfig, type SyntheticExperiment } from "@/lib/contract/synthetic";

const CONTROL="min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent";
const DEFAULT:SyntheticConfig={name:"Six-month synthetic market",seed:42,start:"2026-06-01",timeframe:"15m",mode:"comprehensive",scenario:"clean",starting_price:100,noise:0.15,gaps:false};
const SECONDS:Record<string,number>={"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400,"1d":86400};
const MODES=["clean","noisy","unconfirmed","failed","near_miss","ambiguous","insufficient"] as const;
function utc(ts:number|undefined):string{return ts===undefined?"N/A":new Date(ts*1000).toISOString().replace("T"," ").slice(0,16)+" UTC";}
function percent(value:number|null|undefined):string{return value===undefined||value===null?"N/A":`${(value*100).toFixed(2)}%`;}
function exportFile(name:string,value:unknown):void {
  const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:"application/json"}));
  const anchor=document.createElement("a");anchor.href=url;anchor.download=name;anchor.click();URL.revokeObjectURL(url);
}

export function SyntheticLab():ReactElement {
  const [config,setConfig]=useState<SyntheticConfig>(DEFAULT);
  const [data,setData]=useState<SyntheticExperiment|null>(null);
  const [generatedKey,setGeneratedKey]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<string|null>(null);
  const [cursor,setCursor]=useState(0);
  const [playing,setPlaying]=useState(false);
  const [speed,setSpeed]=useState(4);
  const [derived,setDerived]=useState("");
  const [selected,setSelected]=useState("");
  const [visibility,setVisibility]=useState<SyntheticVisibility>(DEFAULT_SYNTHETIC_VISIBILITY);
  const [relevance,setRelevance]=useState<SyntheticRelevance>(DEFAULT_SYNTHETIC_RELEVANCE);
  const [snapshotId,setSnapshotId]=useState("");
  const [formationConfig,setFormationConfig]=useState({confirmation_touches:3,touch_tolerance_atr:0.2,min_duration_bars:8});
  const [scenarioFilter,setScenarioFilter]=useState("all");
  const [familyFilter,setFamilyFilter]=useState("all");
  const [coverageQuery,setCoverageQuery]=useState("");
  const controller=useRef<AbortController|null>(null);
  const atEnd=!!data&&cursor>=data.candles.length-1;
  const configurationKey=JSON.stringify({config,derived,formationConfig});
  const stale=data!==null&&generatedKey!==configurationKey;
  useEffect(()=>()=>controller.current?.abort(),[]);
  useEffect(()=>{
    if(!playing||!data||atEnd)return;
    const timer=window.setInterval(()=>setCursor(value=>Math.min(value+1,data.candles.length-1)),1000/speed);
    return()=>window.clearInterval(timer);
  },[playing,speed,data,atEnd]);
  useEffect(()=>{
    const pauseWhenHidden=():void=>{if(document.hidden)setPlaying(false);};
    document.addEventListener("visibilitychange",pauseWhenHidden);
    return()=>document.removeEventListener("visibilitychange",pauseWhenHidden);
  },[]);
  const reached=useMemo(()=>data?reachedSynthetic(data,cursor):{events:[],overlays:[]},[data,cursor]);
  const formations=useMemo(()=>data?reachedFormations(data,cursor):[],[data,cursor]);
  const formationHistory=formations.filter(item=>item.pattern_id===selected);
  const formation=formationHistory.find(item=>item.id===snapshotId)??formationHistory.at(-1);
  const families=useMemo(()=>[...new Set(formations.map(item=>item.family))].sort(),[formations]);
  const allOverlays=useMemo(()=>data?visibleSyntheticOverlays(data,cursor,visibility,selected,relevance,snapshotId):[],[data,cursor,visibility,selected,relevance,snapshotId]);
  const chartStart=Math.max(0,cursor-239);
  const chartCandles=useMemo(()=>data?.candles.slice(chartStart,cursor+1)??[],[data,chartStart,cursor]);
  const chartOverlays=useMemo(()=>allOverlays.filter(overlay=>overlay.points.some(point=>point.time>=(chartCandles[0]?.ts??Infinity))),[allOverlays,chartCandles]);
  const reachedSelection=reached.events.some(item=>item.pattern_id===selected)||formationHistory.length?selected:"";
  const event=reached.events.filter(item=>item.pattern_id===reachedSelection).at(-1)??reached.events.at(-1);
  const evaluation=data?.evaluation;
  const cases=evaluation?.cases.filter(row=>scenarioFilter==="all"||row.scenario===scenarioFilter)??[];
  const coverage=data?.coverage.patterns.filter(row=>(familyFilter==="all"||row.family===familyFilter)&&`${row.name} ${row.id}`.toLowerCase().includes(coverageQuery.toLowerCase()))??[];

  function cancel():void {controller.current?.abort();controller.current=null;setBusy(false);setPlaying(false);}
  async function generate(detect:boolean,audit:boolean):Promise<void> {
    const validation=SyntheticConfigSchema.safeParse(config);
    if(!validation.success){setError(validation.error.issues.map(issue=>`${issue.path.join(".")}: ${issue.message}`).join(" "));return;}
    controller.current?.abort();const active=new AbortController();controller.current=active;
    setBusy(true);setError(null);setPlaying(false);
    try {
      const response=await fetch("/api/synthetic",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({config,detect,audit,derived_timeframe:derived||null,formation_config:formationConfig}),signal:active.signal});
      const body:unknown=await response.json();
      if(!response.ok)throw new Error(typeof body==="object"&&body!==null&&"error"in body&&typeof body.error==="string"?body.error:"Synthetic processing failed.");
      const result=SyntheticExperimentSchema.parse(body);
      if(active.signal.aborted)return;
      setData(result);setGeneratedKey(configurationKey);setCursor(0);setSelected("");setSnapshotId("");setVisibility(value=>({...value,truth:false}));setRelevance(value=>({...value,family:"all"}));
    }catch(failure){if(!active.signal.aborted)setError(failure instanceof Error?failure.message:"Synthetic processing failed. Retry.");}
    finally{if(controller.current===active){setBusy(false);controller.current=null;}}
  }
  function seek(index:number):void {setPlaying(false);setCursor(Math.max(0,Math.min(index,(data?.candles.length??1)-1)));}
  function jump(direction:1|-1):void {
    const indices=[...new Set([...(data?.predictions?.events??[]),...(data?.formations?.events??[])].map(item=>item.candle_index))].sort((a,b)=>a-b);
    const next=direction===1?indices.find(index=>index>cursor):[...indices].reverse().find(index=>index<cursor);
    if(next!==undefined)seek(next);
  }
  return <div className="min-w-0 space-y-5">
    <PageHeader title="Synthetic Market Lab" subtitle="Demonstration with generated candles. This is not a market backtest." />
    <details className="workflow-panel text-sm leading-6 text-muted"><summary className="font-medium text-ink">Try a guided synthetic example</summary>
      <ol className="list-inside list-decimal space-y-2"><li>Keep the starting settings and choose Generate dataset to create a repeatable sample.</li><li>Step through the generated candles to inspect the open, high, low and close.</li><li>Choose Run detection to compare signals with the generated patterns. These are synthetic observations, not trades or returns.</li></ol>
    </details>
    <nav aria-label="Lab workspaces" className="flex flex-wrap gap-5 text-sm"><Link href="/lab" className="inline-flex min-h-11 items-center text-muted underline">Real pool research</Link><Link href="/synthetic" aria-current="page" className="inline-flex min-h-11 items-center text-accent underline">Synthetic Market Lab</Link></nav>
    <p className="max-w-prose text-sm leading-6 text-muted">SYNTH-USD is generated test data, not an exchange-listed instrument. The production resistance benchmark and experimental geometric formations are separate. The 154-entry library is not 154 working classifiers.</p>
    <section aria-labelledby="generation-heading" className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5">
      <h2 id="generation-heading" className="text-lg font-medium text-ink">Generate controlled history</h2>
      <fieldset disabled={busy} className="grid min-w-0 gap-4 sm:grid-cols-2 xl:grid-cols-4"><legend className="sr-only">Synthetic generation configuration</legend>
        <label className="space-y-2 text-sm text-muted">Dataset name<input type="text" autoComplete="off" maxLength={80} className={CONTROL} value={config.name} onChange={e=>setConfig({...config,name:e.target.value})}/></label>
        <label className="space-y-2 text-sm text-muted">Random seed<input type="number" autoComplete="off" min="0" max="4294967295" step="1" className={`${CONTROL} tnum`} value={config.seed} onChange={e=>setConfig({...config,seed:Number(e.target.value)})}/></label>
        <label className="space-y-2 text-sm text-muted">Start date (UTC)<input type="date" autoComplete="off" className={CONTROL} value={config.start} onChange={e=>setConfig({...config,start:e.target.value})}/></label>
        <label className="space-y-2 text-sm text-muted">Base timeframe<select className={CONTROL} value={config.timeframe} onChange={e=>{setConfig({...config,timeframe:e.target.value as SyntheticConfig["timeframe"]});setDerived("");}}>{Object.keys(SECONDS).map(frame=><option key={frame}>{frame}</option>)}</select></label>
        <label className="space-y-2 text-sm text-muted">Generation mode<select className={CONTROL} value={config.mode} onChange={e=>setConfig({...config,mode:e.target.value as SyntheticConfig["mode"]})}><option value="comprehensive">Six calendar months</option><option value="focused">Focused scenario</option></select></label>
        <label className="space-y-2 text-sm text-muted">Focused scenario<select className={CONTROL} disabled={config.mode!=="focused"} value={config.scenario} onChange={e=>setConfig({...config,scenario:e.target.value as SyntheticConfig["scenario"]})}>{MODES.map(mode=><option key={mode}>{mode}</option>)}</select></label>
        <label className="space-y-2 text-sm text-muted">Starting price<input type="number" autoComplete="off" min="0.0001" max="1000000" step="any" className={`${CONTROL} tnum`} value={config.starting_price} onChange={e=>setConfig({...config,starting_price:Number(e.target.value)})}/></label>
        <label className="space-y-2 text-sm text-muted">Background noise (0 to 1)<input type="number" autoComplete="off" min="0" max="1" step="0.05" className={CONTROL} value={config.noise} onChange={e=>setConfig({...config,noise:Number(e.target.value)})}/></label>
        <label className="space-y-2 text-sm text-muted">Derived timeframe<select className={CONTROL} value={derived} onChange={e=>setDerived(e.target.value)}><option value="">Native base candles</option>{Object.entries(SECONDS).filter(([,seconds])=>seconds>SECONDS[config.timeframe]!).map(([frame])=><option key={frame}>{frame}</option>)}</select></label>
        <label className="flex min-h-11 items-center gap-3 text-sm text-muted"><input type="checkbox" checked={config.gaps} onChange={e=>setConfig({...config,gaps:e.target.checked})}/>Explicit missing intervals</label>
      </fieldset>
      <details><summary className="min-h-11 cursor-pointer py-3 text-sm text-muted focus-visible:outline-2 focus-visible:outline-accent">Geometric detection thresholds</summary>
        <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-3"><legend className="sr-only">Experimental formation parameters</legend>
          <label className="space-y-2 text-sm text-muted">Confirmed touches per boundary<input name="confirmation_touches" type="number" autoComplete="off" className={CONTROL} min={3} max={6} value={formationConfig.confirmation_touches} onChange={e=>setFormationConfig({...formationConfig,confirmation_touches:Number(e.target.value)})}/></label>
          <label className="space-y-2 text-sm text-muted">Touch tolerance (ATR)<input name="touch_tolerance_atr" type="number" autoComplete="off" className={CONTROL} min={0.01} max={0.25} step={0.01} value={formationConfig.touch_tolerance_atr} onChange={e=>setFormationConfig({...formationConfig,touch_tolerance_atr:Number(e.target.value)})}/></label>
          <label className="space-y-2 text-sm text-muted">Minimum formation duration (bars)<input name="min_duration_bars" type="number" autoComplete="off" className={CONTROL} min={4} max={100} value={formationConfig.min_duration_bars} onChange={e=>setFormationConfig({...formationConfig,min_duration_bars:Number(e.target.value)})}/></label>
        </fieldset><p className="mt-3 max-w-prose text-xs leading-5 text-muted">Changing these thresholds requires Run detection. ATR scales price tolerances to reached volatility; duration is measured in the selected timeframe. These engineering defaults are not calibrated trade probabilities. Effective settings are included in exported evidence.</p>
      </details>
      <p className="max-w-prose text-xs leading-5 text-muted">Continuous 24/7 UTC candle opens. Six months means calendar months, not 180 days. Maximum 40,000 candles. Finer full-history requests that exceed the limit are refused. Derived bars aggregate this same path; they have no inherited ground-truth labels.</p>
      <div aria-busy={busy} className="flex flex-wrap gap-3"><Button disabled={busy} variant="secondary" onClick={()=>void generate(false,false)}>Generate dataset</Button><Button disabled={busy} onClick={()=>void generate(true,false)}>Run detection</Button><Button disabled={busy} variant="secondary" onClick={()=>void generate(true,true)}>Run full benchmark</Button>{busy?<Button variant="secondary" onClick={cancel}>Cancel processing</Button>:null}<Button disabled={busy} variant="quiet" onClick={()=>{cancel();setData(null);setCursor(0);setConfig(DEFAULT);setDerived("");setError(null);setSelected("");setSnapshotId("");setFormationConfig({confirmation_touches:3,touch_tolerance_atr:0.2,min_duration_bars:8});setVisibility(DEFAULT_SYNTHETIC_VISIBILITY);setRelevance(DEFAULT_SYNTHETIC_RELEVANCE);}}>Reset lab</Button></div>
      {stale?<p role="status" className="text-sm text-warn">Configuration changed. The chart, benchmark and exports still belong to the previous dataset. Generate again to apply these changes.</p>:null}
      {busy?<div role="status" className="space-y-2"><p className="text-sm text-muted">Generating and evaluating locally. No provider or AI requests. Cancelling discards this response.</p><div className="h-12 animate-pulse rounded-panel bg-surface-2 motion-reduce:animate-none"/></div>:null}
      {error?<p role="alert" className="break-words text-sm text-neg">{error}</p>:null}
      {data?<p role="status" className="tnum text-sm text-ink">{String(data.manifest.name??config.name)} · SYNTH-USD · {data.candles.length.toLocaleString("en-GB")} candles · seed {String(data.manifest.seed??config.seed)} · {utc(data.candles[0]?.ts)} to {utc((data.candles.at(-1)?.ts??0)+(SECONDS[String(data.manifest.display_timeframe)]??900))} (exclusive)</p>:<p className="text-sm text-muted">No generated dataset. Generate history or run a benchmark to begin.</p>}
    </section>
    {data?<>
      <section aria-labelledby="synthetic-chart-heading" className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5">
        <h2 id="synthetic-chart-heading" className="text-lg font-medium text-ink">Historical detector workspace</h2>
        <div className="grid min-w-0 gap-5 xl:grid-cols-[minmax(0,1fr)_300px]"><div className="min-w-0 space-y-4">
          <PriceChart candles={chartCandles} followReachedTail frameKey={String(data.manifest.display_candle_hash)} bucketSeconds={SECONDS[String(data.manifest.display_timeframe)]??900} trades={[]} liquidations={[]} showEvents={false} precision={4} label="SYNTH-USD · synthetic" timeframeLabel={String(data.manifest.display_timeframe)} groups={[]} loadingOlder={false} hasMore={false} olderError={null} onLoadOlder={()=>{}} initialBars={160} hideManualTools researchOverlays={chartOverlays}/>
          <p className="text-xs leading-5 text-muted">Last 240 reached candles. Solid boundaries use confirmed production swing anchors. Provisional formations are dashed and hidden by default. Historical snapshots remain immutable. Charts by TradingView Lightweight Charts.</p>
          <div role="group" aria-label="Synthetic playback" className="flex flex-wrap items-center gap-2"><Button variant="secondary" onClick={()=>setPlaying(value=>!value)} disabled={atEnd}>{playing&&!atEnd?"Pause":"Play"}</Button><Button variant="quiet" onClick={()=>seek(cursor-1)} disabled={cursor===0}>Previous candle</Button><Button variant="quiet" onClick={()=>seek(cursor+1)} disabled={atEnd}>Next candle</Button><Button variant="quiet" onClick={()=>jump(-1)}>Previous pattern event</Button><Button variant="quiet" onClick={()=>jump(1)}>Next pattern event</Button><label className="text-sm text-muted">Playback speed<select className={CONTROL} value={speed} onChange={e=>setSpeed(Number(e.target.value))}>{[1,4,10,30].map(value=><option key={value} value={value}>{value} candles/s</option>)}</select></label></div>
          <label className="block space-y-2 text-sm text-muted">Synthetic timeline · candle {cursor+1} / {data.candles.length} · {utc(data.candles[cursor]?.ts)}<input className="min-h-11 w-full accent-accent focus-visible:outline-2 focus-visible:outline-accent" type="range" min="0" max={data.candles.length-1} value={cursor} onChange={e=>seek(Number(e.target.value))}/></label>
          <OverlayControls visibility={visibility} relevance={relevance} families={families} onVisibility={setVisibility} onRelevance={setRelevance}/>
          <details><summary className="min-h-11 cursor-pointer py-3 text-sm text-muted">Reached candle data table</summary><div role="region" aria-label="Reached candle values" tabIndex={0} className="max-h-64 overflow-auto focus-visible:outline-2 focus-visible:outline-accent"><table className="w-full text-left text-xs text-muted"><thead><tr>{['UTC','Open','High','Low','Close','Volume'].map(title=><th scope="col" className="p-2" key={title}>{title}</th>)}</tr></thead><tbody>{chartCandles.map(bar=><tr key={bar.ts}>{[utc(bar.ts),bar.o.toFixed(4),bar.h.toFixed(4),bar.l.toFixed(4),bar.c.toFixed(4),bar.v.toFixed(0)].map((value,index)=><td key={index} className="tnum whitespace-nowrap p-2">{value}</td>)}</tr>)}</tbody></table></div></details>
        </div><aside className="min-w-0 space-y-3 border-t border-line pt-4 xl:border-l xl:border-t-0 xl:pl-5 xl:pt-0" aria-label="Detected pattern inspector">
          <h3 className="text-base font-medium text-ink">Pattern inspector</h3>
          <label className="block space-y-2 text-sm text-muted">Reached pattern<select className={CONTROL} value={reachedSelection} onChange={e=>{setSelected(e.target.value);setSnapshotId("");}}><option value="">Latest resistance benchmark event</option>{[...new Map(formations.map(item=>[item.pattern_id,item])).values()].reverse().map(item=><option key={item.pattern_id} value={item.pattern_id}>{patternName(item.kind)} · {patternState(item.state)} · candle {item.candle_index+1}</option>)}{[...new Map(reached.events.map(item=>[item.pattern_id,item])).values()].reverse().map(item=><option key={item.pattern_id} value={item.pattern_id}>Resistance · {item.state} · candle {item.candle_index+1}</option>)}</select></label>
          {formation?<><label className="block space-y-2 text-sm text-muted">Historical pattern snapshot<select className={CONTROL} value={snapshotId} onChange={e=>setSnapshotId(e.target.value)}><option value="">Latest reached snapshot</option>{formationHistory.map(item=><option value={item.id} key={item.id}>{patternState(item.state)} · candle {item.candle_index+1}</option>)}</select></label><FormationInspector event={formation} history={formationHistory}/></>:event?<><p className="text-sm text-ink">Resistance trendline · {event.state}</p><dl className="space-y-2 text-xs leading-5 text-muted"><dt>Detection / structural confirmation</dt><dd>{utc(event.detected_at_ts)}</dd><dt>Event available at close</dt><dd>{utc(event.known_at_ts)}</dd><dt>Boundary anchors</dt><dd>{utc(event.boundary.first.timestamp)} · {event.boundary.first.price.toFixed(4)}<br/>{utc(event.boundary.second.timestamp)} · {event.boundary.second.price.toFixed(4)}</dd><dt>Evidence</dt><dd>{event.reason}</dd><dt>Classification / fit score</dt><dd>N/A. Two defining anchors do not independently establish fit.</dd><dt>Strategy eligibility / outcome</dt><dd>Not evaluated here. A breakout is not a trade or a win probability.</dd></dl><p className="break-all font-mono text-xs text-muted">{event.pattern_id}</p></>:<p className="text-sm leading-6 text-muted">No detector event is available at this close. Advance the timeline or run detection.</p>}
          <p className="text-xs leading-5 text-muted">All reached snapshots remain inspectable, including patterns hidden by relevance filters. Confirmation times and anchors are never moved by later candles.</p>
        </aside></div>
      </section>
      <section aria-labelledby="benchmark-heading" className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5">
        <h2 id="benchmark-heading" className="text-lg font-medium text-ink">Benchmark results (full dataset)</h2>
        <p className="text-sm leading-6 text-muted">These full-dataset aggregates include later outcomes. They are separate from reached-only playback and never add future chart annotations.</p>
        {evaluation?<><dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">{[["Precision",percent(evaluation.precision)],["Recall",percent(evaluation.recall)],["F1",percent(evaluation.f1)],["False-positive rate",percent(evaluation.false_positive_rate)],["Correct detections",evaluation.true_positive],["False positives",evaluation.false_positive],["Missed / mismatch",evaluation.false_negative],["Correct rejections",evaluation.true_negative]].map(([label,value])=><div key={label}><dt className="text-xs text-muted">{label}</dt><dd className="tnum mt-1 text-xl text-ink">{value}</dd></div>)}</dl>
          <p className="text-sm leading-6 text-muted">{evaluation.positive_cases} positive, {evaluation.negative_cases} negative and {evaluation.ambiguous_cases} ambiguous cases. {evaluation.unscored_predictions} background/ambiguous predictions are unscored, not automatically false positives.</p>
          <p className="text-sm text-muted">Mean boundary error: {percent(evaluation.boundary_error_mean)} ({evaluation.geometry_samples} matches). Mean absolute timing error: {evaluation.timing_error_abs_mean_bars?.toFixed(2)??"N/A"} bars ({evaluation.timing_samples} matches). Premature events: {evaluation.premature_detections}.</p>
          <p className="text-xs leading-5 text-muted">Matching: {evaluation.matching_policy.time_tolerance_bars}-bar timing tolerance and {percent(evaluation.matching_policy.relative_price_tolerance)} price tolerance. {evaluation.confidence_note}</p>
          <label className="block max-w-sm space-y-2 text-sm text-muted">Scenario filter<select className={CONTROL} value={scenarioFilter} onChange={e=>setScenarioFilter(e.target.value)}><option value="all">All scenarios</option>{MODES.map(mode=><option key={mode}>{mode}</option>)}</select></label>
          <div className="max-h-80 overflow-auto"><table className="w-full text-left text-xs text-muted"><thead><tr>{['Scenario','Type','Verdict','Timing error (bars)','Geometry error','Inspect'].map(label=><th className="p-2" key={label}>{label}</th>)}</tr></thead><tbody>{cases.map(row=><tr key={row.scenario_id}><td className="p-2">{row.scenario_id}</td><td className="p-2">{row.polarity} · {row.scenario}</td><td className="p-2">{row.verdict}</td><td className="tnum p-2">{row.timing_error_bars??"N/A"}</td><td className="tnum p-2">{percent(row.geometry?.relative_boundary_error)}</td><td className="p-2"><button type="button" className="min-h-11 px-3 text-accent underline focus-visible:outline-2 focus-visible:outline-accent" onClick={()=>seek(row.actual_breakout_index??row.expected_breakout_index??data.ground_truth.find(item=>item.id===row.scenario_id)?.start_index??0)}>Inspect scenario</button></td></tr>)}</tbody></table></div>
        </>:<p className="text-sm text-muted">No scored benchmark. Run detection on native candles. Derived bars are inspectable but do not inherit base-timeframe labels.</p>}
        <p className="text-sm text-muted">Repaint audit: {data.audit?`${data.audit.violations} differences across ${data.audit.checked_prefixes} tested prefixes. ${data.audit.exhaustive?"Exhaustive prefixes.":"Sampled, not exhaustive."} Production batch refold, not an incremental detector.`:"Not run. Use Run full benchmark."}</p>
      </section>
      <section className="min-w-0 space-y-4 rounded-card border border-line bg-surface p-4 sm:p-5" aria-labelledby="coverage-heading"><h2 id="coverage-heading" className="text-lg font-medium text-ink">Catalogue coverage and limits</h2><p className="text-sm text-muted">{data.coverage.total} specifications · {data.coverage.fully_supported} fully conformant implementations · {data.coverage.partial} partial primitive mappings. Unsupported entries do not count as passed tests.</p><div className="grid gap-4 sm:grid-cols-2"><label className="space-y-2 text-sm text-muted">Pattern family<select className={CONTROL} value={familyFilter} onChange={e=>setFamilyFilter(e.target.value)}><option value="all">All families</option>{[...new Set(data.coverage.patterns.map(row=>row.family))].map(family=><option key={family}>{family}</option>)}</select></label><label className="space-y-2 text-sm text-muted">Search pattern<input type="search" autoComplete="off" className={CONTROL} value={coverageQuery} onChange={e=>setCoverageQuery(e.target.value)}/></label></div><div role="region" aria-label="Pattern coverage table" tabIndex={0} className="max-h-72 overflow-auto focus-visible:outline-2 focus-visible:outline-accent"><table className="w-full text-left text-xs text-muted"><thead><tr><th scope="col" className="p-2">Pattern</th><th scope="col" className="p-2">Runtime</th><th scope="col" className="p-2">Limitation</th></tr></thead><tbody>{coverage.map(row=><tr key={row.id}><td className="p-2">{row.name} · {row.family}</td><td className="p-2">{row.runtime}</td><td className="p-2">{row.reason}</td></tr>)}</tbody></table></div>{coverage.length===0?<p role="status" className="text-sm text-muted">No matching specifications. Clear the search or choose another family.</p>:null}{data.limitations.map(text=><p key={text} className="max-w-prose text-xs leading-5 text-muted">{text}</p>)}</section>
      <section aria-label="Export experiment" className="space-y-3 border-t border-line pt-4"><h2 className="text-lg font-medium text-ink">Export reproducible evidence</h2><div className="flex flex-wrap gap-3">{([["OHLCV",data.candles],["Ground truth",data.ground_truth],["Predictions",data.predictions],["Formations",data.formations??null],["Benchmark",{evaluation:data.evaluation,audit:data.audit}],["Manifest",data.manifest]] as const).map(([name,value])=><Button variant="secondary" key={name} onClick={()=>exportFile(`synthetic-${name.toLowerCase().replaceAll(" ","-")}.json`,value)}>Export {name}</Button>)}</div><details><summary className="min-h-11 cursor-pointer py-3 text-sm text-muted">Generation manifest</summary><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{JSON.stringify(data.manifest,null,2)}</pre></details></section>
    </>:null}
    <p className="text-xs leading-5 text-muted">Synthetic data by the local versioned generator, not CoinGecko. No live orders or market-data requests. <a className="inline-flex min-h-11 items-center text-accent underline" href="https://www.coingecko.com/">CoinGecko</a> supplies the separate real-pool research workspace.</p>
  </div>;
}
