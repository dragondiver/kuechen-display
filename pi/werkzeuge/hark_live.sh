#!/bin/sh
# Haelt den Kuechen-Dienst an, laesst Hark live zuhoeren und startet den Dienst danach wieder,
# auch nach Strg-C oder wenn die ssh-Verbindung abreisst.
wieder() {
    trap - EXIT INT TERM HUP
    sudo systemctl start kuechen-dienst && echo "kuechen-dienst läuft wieder." || echo "ACHTUNG: von Hand starten: sudo systemctl start kuechen-dienst"
}
trap wieder EXIT
trap 'wieder; exit 130' INT TERM HUP
echo "Halte kuechen-dienst an (er hält das Mikrofon fest) …"
sudo systemctl stop kuechen-dienst
# HARK_VENV=PFAD waehlt eine andere Umgebung (zum Beispiel eine andere Hark-Version)
HIER="$(cd "$(dirname "$0")" && pwd)"
VENV="${HARK_VENV:-$HOME/hark5-venv}"
echo "Hark aus $VENV"
"$VENV/bin/python" -W ignore "$HIER/hark_live.py" "$@"
