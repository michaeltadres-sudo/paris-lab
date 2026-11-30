#!/usr/bin/env bash
# PARIS Lab - ERPNext Playground.
# Stock ERPNext 16.60.0 (no PARIS app, no custom code), demo data only, for exploring what ERPNext does by itself.
# Runs on every Codespace start: the first start builds everything (about 20-30 minutes), later starts take 2-4 minutes.
# Nothing here talks to PARIS ERP, erp-foundation-eval, Supabase, production or any paid service.
set -uo pipefail
cd "$(dirname "$0")/.."
export TZ=Africa/Cairo
COMPOSE="docker compose -p playground -f frappe_docker/pwd.yml"
LOGIN=PLAYGROUND_LOGIN.txt
READY_TAG="playground-16.60.0@1"
# Same frappe_docker commit that pins every ERPNext run of the project (scripts/demo_up.sh in erp-foundation-eval).
FD_COMMIT=cf568a829790ef658d232daa75457dadf4e1ecc9
say() { echo "[$(date +%H:%M:%S)] $*"; }
ping_ok() { curl -s -m 5 http://localhost:8080/api/method/ping | grep -q pong; }
wait_erp() { for i in $(seq 1 "$1"); do ping_ok && return 0; sleep 10; done; return 1; }
fail() { say "STOP: $*"; printf 'التشغيل توقف: %s\nالتفاصيل في playground.log\n' "$*" > "$LOGIN"; exit 1; }

exec 9>/tmp/playground_setup.lock
flock -n 9 || { say "Another start is already running."; exit 0; }
for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done
docker info >/dev/null 2>&1 || fail "Docker is not available"

if [ -f .playground_ready ] && [ "$(cat .playground_ready)" = "$READY_TAG" ]; then
  say "Playground already built: starting it"
  $COMPOSE start 2>&1 | tail -1
  wait_erp 60 && { say "READY"; exit 0; }
  fail "ERPNext did not answer after start"
fi

echo "جاري التجهيز لأول مرة (20-30 دقيقة). تابع playground.log" > "$LOGIN"
say "STEP 1 ERPNext 16.60.0 (pinned)"
if [ ! -d frappe_docker ]; then
  git init -q frappe_docker && git -C frappe_docker remote add origin https://github.com/frappe/frappe_docker
  git -C frappe_docker fetch -q --depth 1 origin "$FD_COMMIT" && git -C frappe_docker checkout -q FETCH_HEAD || fail "could not fetch frappe_docker"
fi
git -C frappe_docker checkout -q pwd.yml
sed -i -E 's#frappe/erpnext:v[0-9.]+#frappe/erpnext:v16.60.0#g' frappe_docker/pwd.yml
grep -q 'frappe/erpnext:v16.60.0' frappe_docker/pwd.yml || fail "image is not pinned to 16.60.0"
docker pull -q frappe/erpnext:v16.60.0 > /dev/null || fail "could not download ERPNext 16.60.0 (often: not enough disk)"
$COMPOSE up -d > up.log 2>&1 || { tail -3 up.log; fail "could not start ERPNext"; }
wait_erp 150 || fail "ERPNext did not start"
for i in $(seq 1 120); do st=$(docker inspect -f '{{.State.Status}}' playground-create-site-1 2>/dev/null || true); [ "$st" = exited ] && break; sleep 10; done
say "version: $($COMPOSE exec -T backend bench version 2>/dev/null | tr '\n' ' ')"
$COMPOSE exec -T backend bench version 2>/dev/null | grep -q 'erpnext 16.60.0' || fail "ERPNext version is not 16.60.0"

say "STEP 2 setup wizard (demo company, Egypt, EGP)"
SETUP_PW=$(openssl rand -hex 16)
ARGS="{'args': {'currency': 'EGP', 'full_name': 'Lab Admin', 'company_name': 'Lab Demo Retail', 'timezone': 'Africa/Cairo', 'company_abbr': 'LDR', 'country': 'Egypt', 'fy_start_date': '2026-01-01', 'fy_end_date': '2026-12-31', 'language': 'English', 'company_tagline': 'Demo', 'email': 'lab.admin@example.com', 'password': '$SETUP_PW', 'chart_of_accounts': 'Standard'}}"
$COMPOSE exec -T backend bench --site frontend execute frappe.desk.page.setup_wizard.setup_wizard.setup_complete --kwargs "$ARGS" > setup.log 2>&1 \
  || { sed "s/$SETUP_PW/***/g" setup.log | tail -5; fail "setup wizard failed"; }

say "STEP 3 demo data, users and roles"
command -v python3 >/dev/null || { sudo apt-get update -qq >/dev/null; sudo apt-get install -y -qq python3 >/dev/null; }
python3 -c "import requests" 2>/dev/null || pip install -q --break-system-packages requests >/dev/null 2>&1 \
  || { sudo apt-get update -qq >/dev/null; sudo apt-get install -y -qq python3-requests >/dev/null; }
export LAB_USER_PW="lab$(shuf -i 100000-999999 -n 1)"   # lowercase + digits only: easy on a phone keyboard
python3 playground/seed.py > seed.log 2>&1; tail -3 seed.log
grep -q '^SEED RESULT' seed.log || fail "demo data did not load"

say "STEP 4 replace the default Administrator password"
ADMIN_PW="admin$(shuf -i 100000-999999 -n 1)"
$COMPOSE exec -T backend bench --site frontend set-admin-password "$ADMIN_PW" > /dev/null 2>&1 || fail "could not set the Administrator password"
USER_PW=$(grep -oE '^USER_PASSWORD=.*' seed.log | cut -d= -f2)
{
  echo "ERPNext Playground — ERPNext الأصلي 16.60.0 — بيانات تجريبية فقط"
  echo
  echo "================ للدخول بسرعة ================"
  echo "Email:    lab.owner@example.com"
  echo "Password: $USER_PW"
  echo "=============================================="
  echo
  echo "افتح: تبويب PORTS ثم أيقونة الكرة الأرضية بجانب 8080"
  echo "كلمة السر لكل المستخدمين التجريبيين: $USER_PW"
  echo
  grep -E '^USER ' seed.log | sed -E 's/^USER //'
  echo
  echo "مدير النظام الكامل: Administrator   كلمة السر: $ADMIN_PW"
  echo
  echo "$(grep '^SEED RESULT' seed.log)"
} > "$LOGIN"
echo "$READY_TAG" > .playground_ready
say "READY. Logins in $LOGIN"
