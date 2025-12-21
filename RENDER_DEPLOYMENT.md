# Render Deployment Guide (with Supabase)

## Why Supabase?
Render's PostgreSQL doesn't support pgvector extension easily. **Supabase** provides PostgreSQL with pgvector pre-installed for free.

---

## Step 1: Create Supabase Database (5 minutes)

### 1. Sign up for Supabase
- Go to https://supabase.com
- Create free account
- Click "New Project"

### 2. Create Project
- **Name**: `rptool-ai`
- **Database Password**: Generate strong password (save it!)
- **Region**: Choose closest to your Render region
- Click "Create new project"
- Wait 2-3 minutes for setup

### 3. Enable pgvector (Already Done!)
Supabase has pgvector pre-installed. Nothing to do here.

### 4. Get Connection String
- Go to Project Settings (gear icon)
- Click "Database"
- Scroll to "Connection string"
- Copy the **"URI"** (not "Connection pooling")
- Replace `[YOUR-PASSWORD]` with your database password

**Example:**
```
postgresql://postgres.abc123:your-password@aws-0-us-east-1.pooler.supabase.com:5432/postgres
```

**Save this - you'll need it for Render.**

---

## Step 2: Deploy to Render

### Via Dashboard (Recommended)

1. **Create New Web Service**
   - Go to https://render.com
   - Click "New +" → "Web Service"
   - Connect your GitHub repository
   - Select the branch with your code

2. **Configure Service**
   - **Name**: `rptool-ai-module`
   - **Environment**: `Docker`
   - **Dockerfile Path**: `./Dockerfile`
   - **Region**: Same as Supabase (or closest)
   - **Instance Type**: Free (or Starter for production)

3. **Add Environment Variables**
   Click "Advanced" → "Add Environment Variable"

   | Key | Value |
   |-----|-------|
   | `OPENAI_API_KEY` | `sk-proj-...` (from OpenAI) |
   | `AI_SERVICE_SECRET` | Generate: `openssl rand -hex 32` |
   | `DATABASE_URL` | Paste Supabase connection string |

4. **Deploy**
   - Click "Create Web Service"
   - Wait 5-10 minutes for build
   - Watch logs for "Vector DB Initialized"

### Via render.yaml (Blueprint)

1. **Push code to GitHub**
   ```bash
   git add .
   git commit -m "Add Render deployment config"
   git push
   ```

2. **Create Blueprint in Render**
   - Dashboard → "Blueprints" → "New Blueprint Instance"
   - Connect your repo
   - Render reads `render.yaml`

3. **Set Environment Variables**
   Render will prompt for:
   - `OPENAI_API_KEY`
   - `AI_SERVICE_SECRET`
   - `DATABASE_URL` (paste Supabase connection string)

4. **Deploy**
   - Click "Apply"
   - Wait for deployment

---

## Step 3: Verify Deployment

### Get Your Render URL
After deployment completes, Render gives you a URL like:
```
https://rptool-ai-module.onrender.com
```

### Test Health Check
```bash
curl https://rptool-ai-module.onrender.com/
```

**Expected:**
```json
{"message": "RPTool AI Module is running..."}
```

### Test Ingestion
```bash
curl -X POST https://rptool-ai-module.onrender.com/ingest/solver \
  -H "X-API-KEY: your-AI_SERVICE_SECRET" \
  -H "Content-Type: application/json" \
  -d '{
    "scenario": "Test Deploy",
    "run_date": "2025-01-01T00:00:00Z",
    "weeks": [
      {
        "week_number": 1,
        "date": "2025-01-01",
        "total_production": {"gas": 100.0},
        "constraints_hit": [],
        "well_activations": []
      }
    ]
  }'
```

**Expected:**
```json
{"status": "accepted", "message": "Solver data queued for indexing."}
```

### Test Chat
```bash
curl -X POST https://rptool-ai-module.onrender.com/chat \
  -H "X-API-KEY: your-AI_SERVICE_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the production in Week 1?"}'
```

**Expected:** AI should mention "100 MMSCFD" from your test data.

---

## Environment Variables Summary

### Required (Add in Render)

| Variable | Where to Get | Example |
|----------|--------------|---------|
| **OPENAI_API_KEY** | https://platform.openai.com/api-keys | `sk-proj-abc123...` |
| **AI_SERVICE_SECRET** | Generate: `openssl rand -hex 32` | `a1b2c3d4e5f6...` |
| **DATABASE_URL** | Supabase → Settings → Database → URI | `postgresql://postgres...` |

### How to Generate AI_SERVICE_SECRET
```bash
# On Mac/Linux
openssl rand -hex 32

# On Windows (PowerShell)
[Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Maximum 256 }))
```

---

## Post-Deployment Checklist

### 1. Verify Logs
- Render Dashboard → Your Service → Logs
- Look for:
  ```
  Connecting to Vector DB: postgresql://...
  Vector DB Initialized.
  ContextManager: Using PGVector (Persistent).
  ```

### 2. Share with Django Team
```
AI Module URL: https://rptool-ai-module.onrender.com
API Secret: <your-AI_SERVICE_SECRET>
```

### 3. Update Django Settings
```python
# settings.py
AI_MODULE_URL = "https://rptool-ai-module.onrender.com"
AI_SERVICE_SECRET = os.getenv("AI_SERVICE_SECRET")
```

### 4. Test from Django
```python
import requests

response = requests.post(
    f"{AI_MODULE_URL}/chat",
    headers={"X-API-KEY": AI_SERVICE_SECRET},
    json={"question": "test"}
)
print(response.json())
```

---

## Troubleshooting

### "Connection refused" to database
**Cause:** DATABASE_URL incorrect or Supabase project paused
**Fix:** 
- Verify DATABASE_URL in Render environment variables
- Check Supabase project is active (free tier pauses after 7 days inactivity)

### "No module named 'pgvector'"
**Cause:** Missing dependency
**Fix:** Already in `requirements.txt`, rebuild on Render

### Service crashes on startup
**Cause:** Missing environment variables
**Fix:** Check all 3 required variables are set in Render

### OpenAI errors
**Cause:** Invalid or missing OPENAI_API_KEY
**Fix:** Verify key at https://platform.openai.com/api-keys

---

## Costs

### Free Tier (Development)
- **Render Web Service**: Free (sleeps after 15 min inactivity)
- **Supabase Database**: Free (500MB storage, 2GB bandwidth)
- **OpenAI API**: Pay per use (~$0.50-$5/month for moderate usage)

### Paid (Production)
- **Render Web Service**: $7/month (Starter - no sleep)
- **Supabase Database**: Free (upgrade to $25/month for more resources)
- **OpenAI API**: ~$10-50/month depending on usage

**Total: ~$7-17/month for production**

---

## Monitoring

### Render Logs
```bash
# Real-time logs
Render Dashboard → Service → Logs

# Look for errors
Search for "ERROR" or "Exception"
```

### Supabase Metrics
```bash
Supabase Dashboard → Database → Usage
- Monitor storage usage
- Check connection count
```

### OpenAI Usage
```bash
https://platform.openai.com/usage
- Track API costs
- Set usage limits
```

---

## Scaling

### Increase Render Resources
- Dashboard → Service → Settings
- Change "Instance Type" to Standard ($25/month)
- More CPU/RAM for faster responses

### Add Replicas
- Settings → "Number of Instances" → 2+
- Render load balances automatically
- All instances share same Supabase database

### Upgrade Supabase
- Free tier: 500MB storage
- Pro tier ($25/month): 8GB storage, better performance

---

## Security Best Practices

### 1. Rotate Secrets Regularly
```bash
# Generate new AI_SERVICE_SECRET
openssl rand -hex 32

# Update in:
# - Render environment variables
# - Django settings
```

### 2. Use HTTPS Only
Render provides free SSL. Always use `https://` URLs.

### 3. Restrict Database Access
Supabase → Settings → Database → Connection Pooling
- Enable "Connection Pooling"
- Use pooler URL for better security

### 4. Monitor API Usage
Set OpenAI usage limits to prevent unexpected bills:
- https://platform.openai.com/account/limits

---

**Your AI Module is now live with persistent vector storage!**

**Next:** Share the Render URL and API secret with your Django backend team.
