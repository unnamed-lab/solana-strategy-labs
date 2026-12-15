import { Pip } from "@/components/brand/pip";

export default function RootLoading(): React.JSX.Element {
  return (
    <div
      className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-bg px-4 text-center"
      style={{
        backgroundImage:
          "radial-gradient(720px 420px at 50% 38%, rgba(169,239,74,.09), transparent 65%), radial-gradient(560px 360px at 12% 95%, rgba(18,201,139,.08), transparent 65%)",
      }}
    >
      <Pip pose="wave" size={208} bob />
      <p role="status" className="mt-6 text-base text-muted">
        Loading the Lab…
      </p>
      <div aria-hidden="true" className="mt-5 h-1 w-44 overflow-hidden rounded-full bg-surface-2">
        <div className="pip-loading-bar h-full w-1/3 rounded-full bg-accent" />
      </div>
      <p className="mt-5 text-xs text-muted">Simulation only · No live orders</p>
    </div>
  );
}
