"""hledani reseni z jednoho nemenneho snimku vstupu generovani bez databazovych zmen."""
# - vstupy: hodnota dodana volajicim routerem

# - specialni typy kolekci
from collections.abc import Iterator
# - datumy, casove udaje a delky
from datetime import date
# - typove napovedy a metadata validace
from typing import Any, Literal

# - definice vystupniho typu hledani reseni
CandidateSchedule = dict[tuple[date, Literal["day", "night"]], list[int]]


# === Method: generate_schedules ===
# vytvari platne rozpisy z jednoho nemenneho snimku vstupu planovani.
# vstup snapshot: vstupni udaje generovani od volajici sluzby
# vraci: iterator postupne poskytujici kandidaty rozpisu
def generate_schedules(snapshot: dict[str, Any]) -> Iterator[CandidateSchedule]:
    """postupne vraci ruzna platna prirazeni zamestnancu; zastaveni ridi koordinator.

        pouziva identifikatory zamestnancu a klice slozene z data a typu smeny.
        databazova id rozpisu a smen prideluje az ukladaci vrstva.
        vstupni snimek zustava nezmeneny a vysledky nepochazeji z demo dat."""
    # - provede overenou operaci sluzby
    from services.rules import search
    # - postupne preda skutecne nalezene rozpisy
    yield from search(snapshot)
