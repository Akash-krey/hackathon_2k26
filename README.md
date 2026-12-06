# NEXUS — Urban Water–Energy Nexus Optimisation Framework

NEXUS is a responsive, interactive city-operations dashboard for water and energy monitoring, demand forecasting, pump-schedule optimisation, infrastructure mapping, sustainability analytics and report generation.

## Run locally

```sh
npm install
npm run dev
```

The app starts in **Simulation** mode and works without hardware or cloud credentials. Its synthetic Metrovale dataset is labelled as demonstration data. Alert acknowledgements persist in browser storage.

## Languages

The interface supports English, Tamil, Kannada, and Hindi. Use the language selector on the sign-in screen or dashboard; your choice is saved in this browser and restored on your next visit.

## Playwright MCP (VS Code)

The workspace MCP server is configured in [`.vscode/mcp.json`](./.vscode/mcp.json). VS Code runs `npx -y @playwright/mcp@latest` when you start the **playwright** server from the MCP controls; Node.js/npm must be available on your PATH. The package was verified to launch. This setup is project-scoped and does not add a dependency to the app.

## Demo sign-in

The welcome screen includes two prototype-only accounts. Select an account there to fill the login form:

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@nexus.demo` | `NexusAdmin2026!` |
| Standard user | `user@nexus.demo` | `NexusUser2026!` |

The demo administrator can reset demonstration data; the standard user cannot. These credentials and role checks run in the browser and are visible in the frontend bundle, so they are not secure and must never be used for production or sensitive data. Use Supabase Auth and server-enforced authorization for real accounts.

## Supabase (optional)

1. Copy `.env.example` to `.env.local`.
2. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` using your project URL and public anon key. Never put a service-role key in the browser.
3. Run [`supabase/schema.sql`](./supabase/schema.sql) in the Supabase SQL editor.
4. Create an email/password user in Supabase Auth and sign in from the welcome screen. You can also use one of the prototype demo accounts. Select **Connected** after adding non-simulated water, energy and renewable readings. Shared seed records are intentionally marked simulated and are not presented as live telemetry.

The schema includes profiles, zones, infrastructure, water and energy readings, reservoir levels, pump performance, forecasts, optimisation runs, alerts, and renewable generation. It enables Row Level Security and seeds fictional zones, assets and 30 days of simulated readings. Connected mode requires both water and energy readings marked `is_simulated = false`; those readings power the overview, water and energy trends. Other demo-only indicators remain labelled as simulated.

## Smart wind forecasting (optional API)

The optimisation page includes a 48-hour wind chart and run-time panel. It starts with clearly labelled demonstration values. To use the XGBoost forecast and persist schedules, run the API and MySQL service alongside Vite:

1. Install and start MySQL, then apply [`backend/schema.sql`](./backend/schema.sql) to create the `nexus.wind_forecast` table.
2. In PowerShell, create and activate a Python environment, then install the API requirements:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend\requirements.txt
   ```

3. Configure the MySQL connection in the same PowerShell window and start the API:

   ```powershell
   $env:MYSQL_HOST = "127.0.0.1"
   $env:MYSQL_PORT = "3306"
   $env:MYSQL_USER = "root"
   $env:MYSQL_PASSWORD = "your-local-password"
   $env:MYSQL_DATABASE = "nexus"
   uvicorn main:app --app-dir backend --reload --port 8000
   ```

4. Start the frontend with `npm run dev`. Vite proxies `POST /forecast-wind` and `GET /recommendations` to the API. Forecast generation downloads one year of hourly Open-Meteo Archive wind data, trains an XGBoost regressor, applies a configurable turbine power curve, and upserts hourly results into MySQL. Recommendations use stored clean scores while enforcing estimated pressure and tank reserve/capacity limits.

Pressure values, turbine output, clean scores, and avoided grid energy are model estimates, not live operational controls or telemetry. Validate turbine, pump and hydraulic parameters before operational use. The API requires MySQL and internet access to Open-Meteo; without it, the dashboard remains available in demo mode.

## Leak detection

Open the dashboard, enter the demo workspace if prompted, then choose **Water management** in the left navigation. The **Leak detection** card runs a normal-day and leak-day hydraulic simulation, displays the pressure-drop map and suspect-node chart, and stores each run in MySQL `leak_alerts` when the database is configured.

The repository does not include an operational WNTR model. To avoid a blocked native dependency, this feature uses a labelled synthetic network with a pure-Python Hazen-Williams pipe-flow and pressure-dependent demand solver; it reports simulated results only. Install `backend/requirements.txt`, run the `backend/schema.sql` script in the XAMPP MySQL database, configure `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`, then start FastAPI on port 8000. The API allows requests from Vite on port 5173 and Tomcat on port 8080. Visual results remain available if MySQL is unavailable, and the card reports that the alert could not be saved. The leak-area slider controls opening area in mm²; it is sent to `GET /leak-visual` in m².

## Wind energy and reservoir simulators

In the dashboard, open **Wind energy optimizer** for the forecast, recommendations, and embedded turbine simulator; open **Water management** for the reservoir simulator. Both supplied HTML pages are separate Vite build entries and are embedded from the same web origin, so the existing `nexus.wind` localStorage link works. The standalone development URLs are `http://127.0.0.1:5173/wind_turbine_simulator.html` and `http://127.0.0.1:5173/reservoir_simulator.html`.

The dashboard mounts only the selected section. For continuous live power sharing while using the reservoir simulator, keep both standalone simulator URLs open in separate tabs.

The wind page's **Load 24-hour forecast** button calls the existing `POST /forecast-wind` API, stores its XGBoost forecast in `wind_forecast`, then enables forecast mode and hourly playback. The reservoir page reads the dashboard's daily water-demand baseline from same-origin localStorage, scales it proportionally to the simulator's 85 L/s reference, and evenly distributes that daily average across 24 simulator hours; it is not an hourly demand model. Manual demand remains available when forecast mode is off.

Both pages can save a combined run through `POST /simulation-snapshot`. Apply `backend/schema.sql` and configure the MySQL environment variables described above to persist snapshots. For Tomcat, deploy the complete `dist` output as one webapp so the dashboard and simulator pages stay same-origin; the repository itself is a React/Vite app, not a JSP webapp.

## Application modules

- Overview: network KPIs, resource trends, alerts and data-driven operational insights.
- Water and energy management: zone filters, infrastructure/pump tables and interactive charts.
- Reservoir flow simulator: interactive inflow, recirculation and demand valves, a manual level control, live volume/flow/power readouts and pause/reset controls. This accelerated browser-only demonstration is a simplified model, not live telemetry or a control interface for physical equipment.
- Demand forecasting: 7/15/30-day rolling-mean and trend baseline with an uncertainty band; this is explicitly not an ML model.
- Optimisation: a weighted search over feasible pump-concurrency schedules with supply, capacity, reservoir, reserve, pressure and optional wind-score validation. The wind-aware forecast and recommendations favour clean-power windows, shift pumping to tank storage when wind is low, and report high-wind pumping share and estimated grid energy avoided. The default objective gives energy a 60% weight, with a one-click energy-priority preset. Energy-efficiency and pressure-related loss reduction values are modelled estimates, not measured savings, and should be calibrated with pump telemetry before operational use.
- Infrastructure map: Leaflet/OpenStreetMap showing Karnataka dams at OpenStreetMap-mapped locations. Asset names and positions are map-sourced; operating metrics, status, and alerts remain simulated. OpenStreetMap data is © OpenStreetMap contributors (ODbL).
- Sustainability: emissions, renewable share, intensity metrics and calculation formulas.
- Reports: filtered CSV and PDF exports.
- NEXUS assistant: an on-device chat helper for current dashboard metrics, alerts, zone losses, forecasts and infrastructure. It uses simple topic matching rather than an external AI service, so no API key or dashboard data sharing is required. Voice input uses the browser's speech-recognition service (which may process audio according to browser-provider policies); spoken replies use browser speech synthesis and are currently in English. Availability depends on browser support and microphone permission.

## Build

```sh
npm run build
```
