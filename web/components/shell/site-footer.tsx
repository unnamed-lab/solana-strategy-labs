export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-3 px-4 py-6 text-[12px] leading-5 text-faint sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
        <p className="max-w-2xl">
          Simulation only. No order is ever placed, no exchange key is held and no wallet is
          asked for a private key. Not a venue, not financial advice.
        </p>
        <p className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <a
            href="https://www.coingecko.com"
            className="rounded-sm text-muted underline decoration-line-strong underline-offset-4 hover:text-ink"
          >
            Data by CoinGecko
          </a>
          <span>Pool prices, not mark prices</span>
        </p>
      </div>
    </footer>
  );
}
