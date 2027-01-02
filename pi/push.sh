#!/usr/bin/env bash
# Vom Mac: bringt pi/ auf das Küchen-Display, startet den Küchen-Dienst neu und lädt den Kiosk.
#
#   pi/push.sh                  spiegeln, einrichten, neu starten
#   pi/push.sh --nur-zeigen     nur zeigen, was sich auf dem Pi ändern würde
#   pi/push.sh --ziel HOST      anderer Pi
#   KIOSK_ZUSATZ='?debug=1' pi/push.sh    Kiosk mit Debug-Zeile starten
#
# ZIEL=HOST und NUR_ZEIGEN=1 als Variablen davor gehen auch.
# Gespiegelt wird der lokale Checkout, nicht origin/main. Anleitung: docs/deploy.md
set -euo pipefail

# Arguments win over the environment variables of the same name. An unknown argument stops the
# script before it touches the Pi, so a typo never turns into a real deploy.
while [ $# -gt 0 ]; do
  case "$1" in
    --ziel)
      case "${2:-}" in '' | -*) echo "Fehler: --ziel braucht einen Hostnamen." >&2; exit 2 ;; esac
      ZIEL=$2; shift 2 ;;
    --nur-zeigen) NUR_ZEIGEN=1; shift ;;
    *) echo "Fehler: unbekanntes Argument $1 (erlaubt: --ziel HOST, --nur-zeigen)." >&2; exit 2 ;;
  esac
done

ZIEL=${ZIEL:-kuechen-display.local}
PFAD=${PFAD:-kuechen-display}
NUR_ZEIGEN=${NUR_ZEIGEN:-}
KIOSK_ZUSATZ=${KIOSK_ZUSATZ:-}
TEST_PYTHON=${TEST_PYTHON:-3.13}  # wie python-version in .github/workflows/test.yml

cd "$(dirname "$0")/.."

echo "→ Stand: $(git rev-parse --abbrev-ref HEAD) $(git rev-parse --short HEAD)"
if [ -n "$(git status --porcelain -- pi docs/entwuerfe/wetter/flach docs/entwuerfe/figur)" ]; then
  echo "  Achtung: uncommittete Änderungen gehen mit auf den Pi."
fi
if git rev-parse -q --verify origin/main >/dev/null && [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then
  echo "  Achtung: der Checkout ist nicht origin/main (zuletzt geholter Stand)."
fi

echo "→ Tests (wie die CI: Python $TEST_PYTHON, Pakete aus pi/requirements-test.txt)"
# Nicht das python3 vom PATH: das ist auf dem Mac oft ein Homebrew-Python mit kaputten Plugins
# (pytest bricht mit lauter errors ab, #158). uv baut die Umgebung aus denselben Paketen wie die CI.
UV=$(command -v uv || true)
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV=$HOME/.local/bin/uv
if [ -z "$UV" ]; then
  echo "Fehler: uv fehlt, ohne uv gibt es keine Tests vor dem Deploy." >&2
  echo "  Installieren: brew install uv  (oder https://docs.astral.sh/uv/)" >&2
  exit 1
fi
"$UV" run --quiet --no-project --python "$TEST_PYTHON" --with-requirements pi/requirements-test.txt \
  python -m pytest -q pi werkzeuge/weckwort | tail -1
# pipefail: ein roter Test beendet das Skript hier, bevor etwas auf den Pi geht.

# Nach Inhalt vergleichen (--checksum), nicht nach Zeitstempel: ein frischer Checkout hat
# lauter neue Zeitstempel, und die Liste soll nur echte Änderungen zeigen.
rs=(rsync -rlp --checksum --itemize-changes --exclude __pycache__ --exclude '.*_cache' --exclude .benchmarks)
[ -n "$NUR_ZEIGEN" ] && rs+=(--dry-run)

echo "→ spiegeln nach $ZIEL:$PFAD${NUR_ZEIGEN:+ (nur zeigen)}"
# Die Zielordner legt rsync nicht von selbst an (erster Deploy).
[ -n "$NUR_ZEIGEN" ] || ssh "$ZIEL" "mkdir -p $PFAD/kiosk/wetter $PFAD/kiosk/figur $PFAD/kiosk/camille $PFAD/kiosk-rueckweg $PFAD/schlafen $PFAD/ton"
{
  # dienst/ und gesten/ mit --delete: eine umbenannte Datei soll auf dem Pi nicht liegen bleiben.
  "${rs[@]}" --delete --exclude 'test_*.py' pi/dienst/ "$ZIEL:$PFAD/dienst/"
  "${rs[@]}" --delete --exclude 'test_*.py' pi/gesten/ "$ZIEL:$PFAD/gesten/"
  "${rs[@]}" --delete --exclude 'test_*.py' pi/schlafen/ "$ZIEL:$PFAD/schlafen/"
  "${rs[@]}" --delete pi/werkzeuge/ "$ZIEL:$PFAD/werkzeuge/"
  "${rs[@]}" --delete pi/kiosk-rueckweg/ "$ZIEL:$PFAD/kiosk-rueckweg/"
  # Gruß nach „Hey Elektra“ (#111): nur die WAV-Dateien; ohne gruss-*.wav gibt es keinen Gruß.
  "${rs[@]}" --delete --include '*.wav' --exclude '*' pi/ton/ "$ZIEL:$PFAD/ton/"
  # kiosk/ ohne --delete: wetter/, figur/ und camille/ kommen aus docs/entwuerfe und liegen nicht in pi/kiosk.
  "${rs[@]}" --exclude 'test_*.py' pi/kiosk/ "$ZIEL:$PFAD/kiosk/"
  "${rs[@]}" --include '*.png' --exclude '*' docs/entwuerfe/wetter/flach/ "$ZIEL:$PFAD/kiosk/wetter/"
  "${rs[@]}" --include '*-klein.png' --exclude '*' docs/entwuerfe/figur/ "$ZIEL:$PFAD/kiosk/figur/"
  "${rs[@]}" --include '*.webp' --exclude '*' docs/entwuerfe/camille/ "$ZIEL:$PFAD/kiosk/camille/"
  "${rs[@]}" pi/install-kiosk.sh pi/kiosk-start.sh "$ZIEL:$PFAD/"
} | sed 's/^/  /'

if [ -n "$NUR_ZEIGEN" ]; then
  echo "Nichts geändert. Zeilen mit < würden übertragen, *deleting würde gelöscht."
  exit 0
fi

echo "→ einrichten und Küchen-Dienst neu starten"
ssh -t "$ZIEL" "bash $PFAD/install-kiosk.sh"

echo "→ Kiosk neu laden"
# pkill -x trifft nur den Browser; -f würde diese ssh-Zeile mit beenden.
# -o nimmt nur den ältesten Prozess, den Hauptprozess: der fährt sauber herunter und schreibt
# frische Cookies auf die Platte. Bis zu 10 s warten, danach hart beenden. Läuft kein Chromium,
# ist das kein Fehler (pkill meldet 1, aber nicht als letzter Befehl der Zeile).
# shellcheck disable=SC2016  # soll auf dem Pi expandiert werden, nicht hier
STOPP='pkill -o -x chromium; i=0; while pgrep -x chromium >/dev/null && [ $i -lt 20 ]; do sleep 0.5; i=$((i+1)); done; if pgrep -x chromium >/dev/null; then pkill -x chromium; sleep 2; pkill -9 -x chromium; fi'
ssh "$ZIEL" "$STOPP; setsid -f sh $PFAD/kiosk-start.sh '$KIOSK_ZUSATZ' </dev/null >/tmp/kiosk.log 2>&1"

echo "→ Zustand"
sleep 4
ssh "$ZIEL" 'systemctl is-active kuechen-dienst; journalctl -u kuechen-dienst -n 4 --no-pager | cut -c1-160; pgrep -x chromium >/dev/null && echo "Chromium läuft" || echo "Chromium läuft NICHT, siehe /tmp/kiosk.log"'
