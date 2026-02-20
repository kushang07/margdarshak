#!/bin/bash
set -e

export PATH="/opt/homebrew/bin:/opt/homebrew/Caskroom/google-cloud-sdk/latest/google-cloud-sdk/bin:/usr/bin:/bin:$PATH"

PROJECT_ID="margdarshak-e96e3"
REGION="us-central1"
SERVICE="margdarshak-api"
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo ""
echo "=== Margdarshak — Firebase Deployment ==="
echo ""

# ── 1. Build frontend ──────────────────────────────────────────────────────
echo "[1/3] Building frontend..."
cd "$ROOT/frontend"
npm run build
echo "      ✓ Frontend built → frontend/dist/"

# ── 2. Deploy backend to Cloud Run ────────────────────────────────────────
echo ""
echo "[2/3] Deploying backend to Cloud Run..."
cd "$ROOT/backend"

# Ensure SQLite DB path is writable in Cloud Run (use /tmp)
gcloud run deploy "$SERVICE" \
  --source . \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --platform managed \
  --allow-unauthenticated \
  --set-env-vars "DATABASE_URL=sqlite:////tmp/tally_insights.db" \
  --memory 512Mi \
  --timeout 60 \
  --quiet

BACKEND_URL=$(gcloud run services describe "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --format "value(status.url)")

echo "      ✓ Backend live at: $BACKEND_URL"

# ── 3. Deploy frontend to Firebase Hosting ────────────────────────────────
echo ""
echo "[3/3] Deploying frontend to Firebase Hosting..."
cd "$ROOT"
firebase deploy --only hosting --project "$PROJECT_ID"

echo ""
echo "=== Deploy complete ==="
echo "  App:     https://$PROJECT_ID.web.app"
echo "  Backend: $BACKEND_URL"
echo ""
echo "Next: Set ANTHROPIC_API_KEY on Cloud Run:"
echo "  gcloud run services update $SERVICE \\"
echo "    --project $PROJECT_ID --region $REGION \\"
echo "    --set-env-vars ANTHROPIC_API_KEY=sk-ant-..."
echo ""
