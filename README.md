# Akasha Online Compiler — Vercel Deployment

Standalone deployment directory for hosting the **Akasha Online Compiler** on [Vercel](https://vercel.com).

---

## Directory Structure

```
akasha-web/
├── api/
│   ├── index.py        # Python Serverless API (/api/run, /api/examples, /api/check)
│   └── akasha/         # Self-contained Akasha Compiler & Runtime package
├── public/             # Static Web Assets (Programiz-Style Compiler UI)
│   ├── index.html
│   ├── style.css
│   └── app.js
├── vercel.json         # Vercel Serverless Routing Config
├── requirements.txt    # Python requirements
└── README.md           # Deployment Guide
```

---

## How to Deploy to Vercel

### Method 1: Using Vercel CLI (Fastest)

1. Open your terminal in this directory:
   ```bash
   cd akasha-web
   ```

2. Run `vercel`:
   ```bash
   npx vercel
   ```

3. Follow the CLI prompts:
   - `Set up and deploy?` → **Y**
   - `Which scope?` → Select your Vercel account
   - `Link to existing project?` → **N**
   - `Project name?` → **akasha-compiler** (or your choice)
   - `In which directory is your code located?` → **./**

4. Deploy to Production:
   ```bash
   npx vercel --prod
   ```

Your compiler will be live at `https://akasha-compiler.vercel.app`!

---

### Method 2: Deploy via GitHub + Vercel Dashboard

1. Push this `akasha-web` directory to a new GitHub repository:
   ```bash
   cd akasha-web
   git init
   git add .
   git commit -m "Initial Akasha Web Compiler"
   git branch -M main
   git remote add origin https://github.com/<your-username>/akasha-web.git
   git push -u origin main
   ```

2. Go to **[vercel.com/new](https://vercel.com/new)**.
3. Import your `akasha-web` repository.
4. Click **Deploy**. Vercel will automatically build and serve the app!

---

## Local Testing Before Deploy

You can test the serverless function locally with Vercel CLI:

```bash
cd akasha-web
npx vercel dev
```

Or run Python's built-in server:

```bash
python -m http.server 8000 --directory public
```
