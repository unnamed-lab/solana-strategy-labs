# Judge access

Staging site: <https://strategy-labs.vercel.app>
API health check: <https://strategy-lab-api-3emg.onrender.com/api/health>

## Judge access code

```
SL-JUDGE-PHW8-CM6Z-J6SU-FC3B
```

## How to use it

1. Open <https://strategy-labs.vercel.app/access>.
2. Paste the code into the **Judge access code** field and submit. The
   wallet panel in the sidebar has the same field on other pages.
3. Judge access stays active in this browser for 7 days.
4. Open the **Lab**, choose **Open cached experiment**, inspect the pool,
   dates, costs and risk limits, then run the backtest. Results, trades,
   risk events and the train/validation/out-of-sample split stay visible
   beside each other, with every assumption listed in the ticket.

Judge allowance on this staging deployment: 12 new backtests per UTC day.

## Good to know

- Simulation only. No live orders, no funds, and no wallet needed when you
  use the access code. Wallet sign-in remains available on the Access page.
- History is preloaded (1,478 pools including dead ones, 38,094 candles
  with provenance). Runs you create start empty: no other judge's private
  work is shared with you.
- If the code is refused, copy it exactly, including hyphens, and ask the
  owner to rotate it. Rotating means replacing this file and the
  `JUDGE_ACCESS_CODE` value in the backend service environment.
