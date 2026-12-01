"""Variabili disponibili per i comandi pianificati."""

from datetime import timedelta

VARIABILI_DISPONIBILI = (
    "anno_mese_precedente", "anno_precedente", "data_oggi", "anno", "mese"
)


def valori_pianificazione(now):
    precedente = (now.replace(day=1) - timedelta(days=1)).date()
    return {
        "anno_mese_precedente": precedente.strftime("%Y-%m"),
        "anno_precedente": precedente.strftime("%Y"),
        "data_oggi": now.strftime("%Y-%m-%d"),
        "anno": now.strftime("%Y"),
        "mese": now.strftime("%m"),
    }
