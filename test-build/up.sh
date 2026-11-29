#!/usr/bin/env bash
# PARIS Lab - PARIS Test Build (TEMPLATE, not active).
# Starts ONE integration build of PARIS ERP (ERPNext 16.60.0 + the paris_erp app taken from the protected branch
# paris-build-<n> of erp-foundation-eval) with synthetic TEST data, in its own Codespace and its own database.
#
# Gate (D-038): it refuses to start unless
#   1. test-build/BUILD holds a build number (it ships as "none"),
#   2. the "Integration builds" row of that build in docs/PARIS_CHANGE_LEDGER.md on main says VERIFIED or APPROVED-TEST
#      (a CANDIDATE, NOT READY or FAILED build is refused),
#   3. the protected branch paris-build-<n> exists.
# Having a build is never enough: only the ledger state opens it.
# Shares nothing with the ERPNext Playground: separate Codespace (separate machine, disk and Docker volumes).
set -uo pipefail
cd "$(dirname "$0")/.."
export TZ=Africa/Cairo
SRC=https://github.com/michaeltadres-sudo/erp-foundation-eval
LOGIN=TEST_BUILD_LOGIN.txt
say() { echo "[$(date +%H:%M:%S)] $*"; }
stop() { say "REFUSED: $*"; printf 'النسخة لم تُشغَّل: %s\n' "$*" > "$LOGIN"; exit 1; }

BUILD=$(tr -d ' \n\r' < test-build/BUILD)
[[ "$BUILD" =~ ^[0-9]+$ ]] || stop "لا توجد نسخة مؤهلة بعد (BUILD=$BUILD)"

say "Gate: reading the ledger on main"
rm -rf .src && git init -q .src && git -C .src remote add origin "$SRC"
git -C .src fetch -q --depth 1 origin main && git -C .src checkout -q FETCH_HEAD || stop "cannot read the ledger"
ROW=$(awk '/^## Integration builds/{f=1;next} /^## /{f=0} f' .src/docs/PARIS_CHANGE_LEDGER.md | grep -E "^\| *(Build *)?$BUILD *\|" | head -1)
[ -n "$ROW" ] || stop "Build $BUILD غير موجودة في الـLedger"
echo "$ROW" | grep -qE '\b(NOT READY|FAILED|REJECTED)\b' && stop "Build $BUILD غير مؤهلة حسب الـLedger"
STATE=$(echo "$ROW" | grep -oE '\b(APPROVED-TEST|VERIFIED)\b' | head -1)
[ -n "$STATE" ] || stop "Build $BUILD ليست VERIFIED ولا APPROVED-TEST في الـLedger"
git -C .src fetch -q --depth 1 origin "refs/heads/paris-build-$BUILD" || stop "الفرع المحمي paris-build-$BUILD غير موجود"
git -C .src checkout -q FETCH_HEAD
REF=$(git -C .src rev-parse HEAD)
say "Gate passed: Build $BUILD state=$STATE ref=$REF"

# From here the build's own scripts run, exactly as its CI runs them (pinned frappe_docker, ERPNext 16.60.0,
# app installed at runtime by scripts/app_runtime.sh, synthetic TEST data). Kept inside .src so nothing mixes.
cd .src
bash scripts/demo_up.sh || stop "تشغيل ERPNext للنسخة فشل"
bash scripts/app_runtime.sh apps/paris_erp paris_erp || stop "تثبيت paris_erp للنسخة فشل"
{
  echo "PARIS Test Build $BUILD — الحالة في الـLedger: $STATE — commit $REF"
  echo "بيانات تجريبية فقط. افتح: تبويب PORTS ثم الكرة الأرضية بجانب 8080"
  echo
  cat DEMO_LOGIN.txt
} > "../$LOGIN"
say "READY Build $BUILD"
