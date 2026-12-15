"use client";

import { useId, useState, type ReactElement } from "react";

import { editDrawing, MAX_DRAWINGS, type ChartDrawing, type DrawingHistory, type DrawingPoint, type DrawingTool } from "@/lib/charts/drawings";
import { formatPrice, formatShortTimestamp } from "@/lib/format";

const CONTROL = "min-h-11 rounded-input border border-line-strong bg-surface-2 px-3 text-xs text-ink focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-50 motion-safe:transition-colors motion-safe:duration-100 hover:bg-surface-3";

interface DrawingStudioProps {
  history: DrawingHistory;
  tool: DrawingTool;
  pending: DrawingPoint | null;
  message: string;
  disabled: boolean;
  onTool: (tool: DrawingTool) => void;
  onChange: (drawings: readonly ChartDrawing[]) => void;
  onUndo: () => void;
  onRedo: () => void;
  onUseCandle: () => void;
}

export function DrawingStudio({ history, tool, pending, message, disabled, onTool, onChange, onUndo, onRedo, onUseCandle }: DrawingStudioProps): ReactElement {
  return <aside aria-label="Price action drawing studio" className="min-w-0 border-t border-line p-3 lg:border-l lg:border-t-0">
    <h3 className="text-sm font-medium text-ink">Price action</h3>
    <p className="mt-1 text-xs leading-5 text-muted">Manual research drawings. Not detected signals or backtest rules.</p>
    <div role="group" aria-label="Drawing tools" className="mt-3 grid grid-cols-3 gap-2">
      {([ ["inspect", "Inspect"], ["horizontal", "Level"], ["trendline", "Trendline"] ] as const).map(([value, label]) =>
        <button key={value} type="button" disabled={disabled && value !== "inspect"} aria-pressed={tool === value}
          onClick={() => onTool(value)} className={`${CONTROL} px-2 ${tool === value ? "border-accent text-accent" : ""}`}>{label}</button>)}
    </div>
    <p role="status" className="mt-3 min-h-10 text-xs leading-5 text-muted">{message || (tool === "inspect" ? "Choose Level or Trendline, then click a candle on the chart." : pending ? "Choose a different candle for the second point. Escape cancels." : "Choose the first point on the chart. Escape cancels.")}</p>
    {tool === "inspect" ? null : <button type="button" disabled={disabled} onClick={onUseCandle} className={`${CONTROL} mt-2 w-full`}>Use inspected candle close</button>}
    <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Drawing history">
      <button type="button" className={CONTROL} disabled={!history.past.length} onClick={onUndo}>Undo</button>
      <button type="button" className={CONTROL} disabled={!history.future.length} onClick={onRedo}>Redo</button>
    </div>
    <div className="mt-4 border-t border-line pt-3">
      <p className="text-xs text-muted">Drawings ({history.present.length}/{MAX_DRAWINGS})</p>
      {history.present.length === 0 ? <p className="mt-2 text-xs leading-5 text-muted">No drawings yet. Add a level to mark a price you want to study.</p> :
        <ul className="mt-2 space-y-3">{history.present.map((drawing) => <li key={drawing.id}>
          <DrawingEditor key={JSON.stringify(drawing)} drawing={drawing} onSave={(updated) => onChange(history.present.map((item) => item.id === updated.id ? updated : item))}
            onToggle={() => onChange(history.present.map((item) => item.id === drawing.id ? { ...item, visible: !item.visible } : item))}
            onDelete={() => onChange(history.present.filter((item) => item.id !== drawing.id))} />
        </li>)}</ul>}
    </div>
    <details className="mt-4 border-t border-line pt-2 text-xs text-muted">
      <summary className="min-h-11 cursor-pointer py-3 text-ink">Detection and playback status</summary>
      <p className="leading-5">154 definitions are documented. Catalogue-wide detection and ML scores are not available. Open a completed run’s Replay for recorded engine decisions. Manual drawings are not replay evidence.</p>
    </details>
    <p className="mt-3 text-xs leading-5 text-muted">Kept in this chart session only. Reloading clears drawings. Switching dataset or timeframe opens a separate workspace. No market data is sent.</p>
  </aside>;
}

function DrawingEditor({ drawing, onSave, onToggle, onDelete }: {
  drawing: ChartDrawing; onSave: (drawing: ChartDrawing) => void; onToggle: () => void; onDelete: () => void;
}): ReactElement {
  const id = useId();
  const [label, setLabel] = useState(drawing.label);
  const [prices, setPrices] = useState(drawing.points.map((point) => String(point.price)));
  const [error, setError] = useState<string | null>(null);
  return <details className="border-b border-line pb-2">
    <summary className="min-h-11 cursor-pointer py-3 text-xs text-ink">{drawing.label} · {drawing.visible ? "Visible" : "Hidden"}</summary>
    <form className="space-y-3" onSubmit={(event) => {
      event.preventDefault();
      try { onSave(editDrawing(drawing, label, drawing.points.map((point, index) => ({ ...point, price: Number(prices[index]) })))); setError(null); }
      catch { setError("Enter a name and a finite price above zero for each anchor."); }
    }}>
      <label className="block space-y-1 text-xs text-muted" htmlFor={`${id}-label`}><span>Drawing name</span>
        <input id={`${id}-label`} type="text" autoComplete="off" maxLength={60} required value={label} onChange={(event) => setLabel(event.target.value)} className={`${CONTROL} w-full`} /></label>
      {drawing.points.map((point, index) => <label key={index} className="block space-y-1 text-xs text-muted" htmlFor={`${id}-${index}`}>
        <span>Anchor {index + 1} price · {formatShortTimestamp(point.time)} UTC</span>
        <input id={`${id}-${index}`} type="number" inputMode="decimal" autoComplete="off" min="0" step="any" required value={prices[index] ?? ""}
          onChange={(event) => setPrices((current) => current.map((price, position) => position === index ? event.target.value : price))} className={`${CONTROL} tnum w-full`} />
        <span className="sr-only">Current price {formatPrice(point.price)}</span>
      </label>)}
      {error ? <p role="alert" className="text-xs text-neg">{error}</p> : null}
      <div className="flex flex-wrap gap-2"><button type="submit" className={CONTROL}>Apply edit</button>
        <button type="button" className={CONTROL} onClick={onToggle}>{drawing.visible ? "Hide" : "Show"}</button>
        <button type="button" className={`${CONTROL} text-neg`} onClick={onDelete}>Delete</button></div>
    </form>
  </details>;
}
