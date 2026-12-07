# strategy-lab

The backend for Solana Strategy Lab: a survivorship-bias-free backtester and a
24/7 paper-trading loop for Solana DEX pools.

Simulation only. No code path places an order, holds a venue key or imports a
swap SDK.

Install with `pip install -e "backend[dev]"` from the repository root, or run the
whole stack with `docker compose up`. The API is documented at `/docs` while the
service is running.
