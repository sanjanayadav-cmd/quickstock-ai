# Deployment Guide — Neon + Render + Vercel + UptimeRobot

Follow these exact clicks to deploy **QuickStock AI** to live public URLs on free tiers in ~15 minutes.

---

## Step 1: Create Free PostgreSQL on Neon

1. Sign in at [neon.tech](https://neon.tech) → click **New Project**.
2. Name: `quickstock-ai` → Region: choose closest to India (`Singapore ap-southeast-1`) → **Create Project**.
3. Copy the **Connection string** (starts with `postgresql://...`). Keep it safe for Step 2.

*(Note: Tables and Demo/Admin users + 6 sample orders auto-seed on the backend's very first boot!)*

---

## Step 2: Deploy FastAPI Backend on Render

1. Sign in at [render.com](https://render.com) → click **New +** → **Web Service**.
2. Connect GitHub → select **`sanjanayadav-cmd/quickstock-ai`**.
3. Fill in:
   - **Name:** `quickstock-ai-api`
   - **Root Directory:** `backend`
   - **Runtime:** `Docker` (uses `backend/Dockerfile`, Python 3.11)
   - **Instance Type:** `Free`
   - **Health Check Path:** `/keep-alive`
4. Add **Environment Variables**:

| Key | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `DATABASE_URL` | Paste your Neon `postgresql://...` URL |
| `JWT_SECRET_KEY` | Any long random string (e.g., `openssl rand -hex 32`) |
| `ALLOWED_ORIGINS` | `https://YOUR-VERCEL-APP.vercel.app` *(update right after Step 3!)* |
| `LLM_PROVIDER` | `groq` *(or `gemini`)* |
| `LLM_API_KEY` | Optional free key from [console.groq.com](https://console.groq.com) or Google AI Studio *(works even if blank via deterministic fallback!)* |
| `LLM_MODEL` | `llama-3.3-70b-versatile` *(or `gemini-2.0-flash`)* |
| `LLM_DAILY_CALL_CAP` | `200` |
| `ENABLE_WHATSAPP_CHANNEL` | `false` |
| `ENABLE_TELEGRAM_CHANNEL` | `false` |

5. Click **Create Web Service**.
6. Wait ~3–4 minutes for build → copy your live URL (e.g., `https://quickstock-ai-api.onrender.com`).
7. Verify by opening `https://quickstock-ai-api.onrender.com/health` in your browser. Expect `"status": "ok"`.

---

## Step 3: Deploy Next.js Frontend on Vercel

1. Sign in at [vercel.com](https://vercel.com) → **Add New…** → **Project**.
2. Import **`sanjanayadav-cmd/quickstock-ai`**.
3. Configure:
   - **Framework Preset:** `Next.js`
   - **Root Directory:** `frontend` *(important!)*
   - **Install Command:** `npm ci --legacy-peer-deps`
   - **Build Command:** `npm run build`
4. Add **Environment Variables**:

| Key | Value |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | `https://quickstock-ai-api.onrender.com` *(no trailing slash)* |
| `NEXT_PUBLIC_SITE_URL` | `https://quickstock-ai.vercel.app` *(your Vercel domain)* |

5. Click **Deploy**!
6. Copy your live Vercel URL, go back to **Render → Environment**, update `ALLOWED_ORIGINS` to your exact Vercel URL, and click **Save Changes** (auto-restarts backend with locked CORS).

---

## Step 4: Optional Custom Domain

- On **Vercel**: Project Settings → **Domains** → add `quickstock.yourdomain.com` → add the shown `CNAME` DNS record.
- On **Render**: add that exact domain to `ALLOWED_ORIGINS` (comma-separated if keeping both URLs).

---

## Step 5: Prevent Free-Tier Cold Starts with UptimeRobot

1. Sign up free at [uptimerobot.com](https://uptimerobot.com).
2. Click **+ Add New Monitor**:
   - **Monitor Type:** `HTTP(s)`
   - **Friendly Name:** `QuickStock Keep-Alive`
   - **URL:** `https://quickstock-ai-api.onrender.com/keep-alive`
   - **Monitoring Interval:** `5 minutes` *(or `10 minutes`)*
3. Save! Render stays warm during active hours (and if it ever sleeps, the UI's friendly `"Waking up the server..."` banner guides visitors smoothly).

---

## Phone Smoke-Test Checklist (Run on Live URL!)

- [ ] Open the Vercel URL on your phone over mobile data — lands in **< 3 seconds** with zero layout overflow.
- [ ] Dark/light toggle works cleanly; `SYNTHETIC` badge is visible on Landing & Footer.
- [ ] Share the URL to WhatsApp/LinkedIn preview tester — custom **Open Graph card** appears with real metrics.
- [ ] Tap **Try Live Demo** → enters `/dashboard` cleanly with seeded live orders, P10–P90 band chart, and 10-store India map.
- [ ] Tap **Simulate Orders** → new orders appear and counters update.
- [ ] Open `/explain` → SHAP horizontal bar chart + plain-English summary load.
- [ ] Open `/what-if` → drag rain & festival sliders → scenario chart updates live.
- [ ] Open `/gut-vs-ai` → ₹30.7L (`47.4%`) real savings + interactive 1,000× Monte Carlo slider work.
- [ ] Tap floating **Copilot** button (or `/copilot`) → Morning Briefing loads → tap *"Why will milk run out tomorrow?"* → SHAP card + `Based on:` line appear.
- [ ] Switch Copilot language to **हिंदी** or **తెలుగు** → tap mic orb (or type) → grounded reply renders.
- [ ] Open `/stats` → shows real incremented `demo_logins` and `copilot_questions` counts.
- [ ] Visit `/random-missing-page` → stylish custom 404 appears.
