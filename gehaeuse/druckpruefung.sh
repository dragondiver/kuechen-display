#!/usr/bin/env bash
# Druckprüfung für Gehäuseteile mit text-to-cad (`cad step dfm`), von Hand vor jedem Druck.
# Anleitung: docs/druckpruefung.md
#
# Aufruf: gehaeuse/druckpruefung.sh teil.step [weitere.step ...]
# Exit-Status wie cad: 0 OK, 1 FAILED, 3 NOT CHECKED. Bei mehreren Dateien der schlechteste
# (3 vor 1 vor 0); andere Fehler von cad oder uvx werden unverändert durchgereicht.

set -euo pipefail

# Feste Version. Global installiert aktualisiert sich cad selbst; hier nicht. Ein Wechsel erst,
# nachdem der Diff der neuen Version durchgesehen ist (vor allem Telemetrie und Server).
CAD_VERSION="0.11.22"

# Telemetrie aus. CAD_STATE_DIR hält Einstellungen und Server-Zustand in einem eigenen Ordner,
# damit sich alles mit einem rm -rf entfernen lässt (siehe Anleitung).
export DO_NOT_TRACK=1
export CAD_TELEMETRY=0
export CAD_STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/kuechen-display/cad"
mkdir -p "$CAD_STATE_DIR"

cad() {
	uvx --isolated --no-config --managed-python --python 3.14 "cad@${CAD_VERSION}" "$@"
}

if [ "$#" -eq 0 ]; then
	echo "Aufruf: $0 teil.step [weitere.step ...]" >&2
	exit 2
fi
for datei in "$@"; do
	if [ ! -f "$datei" ]; then
		echo "Datei fehlt: $datei" >&2
		exit 2
	fi
done

# Der abgekoppelte Sender von cad liest nur settings.json, nicht die Umgebung.
cad telemetry off

# Der trap steht vor dem Start, damit auch ein halb gestarteter Server abgeräumt wird.
trap 'cad server stop || true' EXIT
cad server start

ergebnis=0
for datei in "$@"; do
	echo "== $datei"
	status=0
	cad step dfm "$datei" --process printing --technology fdm \
		--build-volume 256x256x256 --nozzle 0.4 --layer-height 0.2 || status=$?
	case "$status" in
	0) ;;
	1) [ "$ergebnis" -eq 3 ] || ergebnis=1 ;;
	3) ergebnis=3 ;;
	*) exit "$status" ;;
	esac
done
exit "$ergebnis"
