# Milestone 5 Enterprise Fact Constellation

The bonus adds `dag_refresh_enterprise` and two dashboards in the **Pharma BI** Grafana folder. The workflow loads the historical seed once, simulates all seven sources on two threads, ingests the batch files and IoT micro-batches, and updates the existing DuckDB facts. The readiness sensor checks that all three marts contain their required facts. After validation, the workflow refreshes the existing summaries and publishes the enterprise inventory dataset to PostgreSQL.

## Run on a machine with Docker

Use a checkout of the project that includes the seven files under `data/seed`. Run these commands from the repository root. On Linux, prepare the writable bind mounts and run Airflow as the checkout owner.

```sh
mkdir -p logs warehouse data/landing data/processed data/failed
export AIRFLOW_UID="$(id -u)"
docker compose up -d --build
docker compose ps
docker compose exec -T airflow airflow dags list-import-errors
```

On Windows with a working Docker Desktop, run the three `docker compose` commands from the repository root. Airflow defaults to port 8080 and Grafana to port 3001. In Codex Cloud, check the active listeners and choose a free Airflow port, for example `export AIRFLOW_HOST_PORT=8086` before running Compose. The existing local demo credentials for both web interfaces are `admin` / `admin`.

1. In Airflow, open `dag_refresh_enterprise` and review its Graph view. It starts paused. Unpause it for a run every 15 minutes.
2. Use **Trigger DAG** for the first demo run and wait for every task to succeed. The first run also loads the historical seed and can take longer.
3. In Grafana, open **360-Degree Inventory Intelligence** and **Data Engineering Observability**. Both refresh every 30 seconds. Record the inventory publication count and the latest reporting month.
4. Trigger a second run after the first succeeds, or wait for the next scheduled success. Compare the publication count, reporting month, IoT micro-batches, and inventory rows by refresh. If a scheduled run has already started, let it finish before triggering another.

To verify that two publications reached PostgreSQL, run this command from the repository root.

```sh
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT run_id, published_at, inventory_rows FROM enterprise_refresh_log ORDER BY published_at DESC LIMIT 2"'
```

For a long-running simulation, keep the enterprise DAG enabled and the legacy generator/refresh DAGs paused. They use the same landing directory, generator state, and DuckDB file. The run limit protects against overlapping enterprise refreshes. Each cycle advances the synthetic data clock by one month so two runs have visibly different reporting periods. The cycle cadence uses wall-clock time. Expand the inventory dashboard time picker if the synthetic clock advances outside its range.

## Dashboard assumptions

- **360-Degree Inventory Intelligence** aggregates by calendar month and durable medicine ID. It uses the release date for manufacturing, receipt date for inbound supply, and event date for telemetry. Retail sales and hospital requests are separate measures. Their sum would overstate demand if the same packs appear in both channels.
- On the inventory dashboard, filter by therapeutic class, medicine, and storage requirement. The medicine list follows the selected therapeutic classes. The latest-stock KPIs use the most recent observed month for the selected medicines inside the time range.
- Stock is based on the latest observed snapshot per lot and warehouse within the month. Missing stock data stays blank. Near-expiry value covers the stock observed with 0–30 days left. The lot risk chart identifies medicines with stockout risk or excess inventory, and the detail table adds unfulfilled demand and cold-chain breaches.
- Each telemetry reading is assigned to a medicine only when its shipment contains one identifiable medicine. This keeps readings from being counted once per shipment line. Unlinked and ambiguous telemetry still appears in the existing Phase 3 and streaming dashboards.
- **Data Engineering Observability** shows batch loads, telemetry throughput and latency, task failures and retries, slow tasks, DuckDB storage, the constellation query duration, and publication history. A finished attempt taking more than 10 minutes is shown as slow. Airflow also tracks a 10-minute SLA for scheduled work. The DAG retries transient steps twice with backoff. Source generation requires review after a partial failure because it advances local files and simulation state.
- On the observability dashboard, Batch source filters batch panels, IoT asset type filters streaming panels, and Airflow task filters task panels. Warehouse size and publication freshness cover the whole pipeline.
