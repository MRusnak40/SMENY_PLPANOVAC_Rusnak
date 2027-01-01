"""omezene cteni koncu logu backendu a pracovnich procesu vcetne starsich souboru."""

# - prace se systemem a prostredim
import os
# - pomocne funkce regularnich vyrazu
import re
# - overovani typu souboru
import stat
# - datumy, casove udaje a delky
from datetime import datetime
# - objekty cest k souborum
from pathlib import Path

# - povoleny tvar nazvu souboru logu
_NAME = re.compile(r"backend-[0-9]+\.log(?:\.[1-3])?\Z")
# - vzor casoveho udaje v logu
_TIMESTAMP = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})\b")
# - nejvyssi pocet prohledavanych souboru logu
MAX_FILES = 64
# - nejvyssi pocet bajtu z kazdeho souboru
MAX_READ_BYTES = 32768
# - nejvyssi pocet znaku zaznamu logu
MAX_RECORD_CHARS = 8192
# - nejvyssi velikost vraceneho textu logu
MAX_RESPONSE_CHARS = 262144


def clear_logs(directory: Path) -> dict:
    cleared = unavailable = 0
    try:
        paths = list(directory.iterdir())
    except FileNotFoundError:
        return {"cleared": 0, "unavailable": 0}
    for path in paths:
        if not _NAME.fullmatch(path.name):
            continue
        try:
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                continue
            flags = os.O_WRONLY | getattr(os, "O_BINARY", 0)
            flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            descriptor = os.open(path, flags)
            try:
                current = os.fstat(descriptor)
                if (
                    not stat.S_ISREG(current.st_mode)
                    or current.st_nlink != 1
                    or (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino)
                ):
                    unavailable += 1
                    continue
                os.ftruncate(descriptor, 0)
                cleared += 1
            finally:
                os.close(descriptor)
        except FileNotFoundError:
            continue
        except OSError:
            unavailable += 1
    return {"cleared": cleared, "unavailable": unavailable}


# === metoda: _records ===
# nacte omezeny konec souboru a spoji radky jednoho zaznamu logu.
# vstup path: cesta k souboru od volajiciho
# vstup fallback_time: cas souboru od volajici cteci funkce
# vraci: seznam trojic textu, textu a pravdivostni hodnoty
def _records(path: Path, fallback_time: str) -> list[tuple[str, str, bool]]:
    # - spojene bezpecnostni prepinace otevreni souboru
    flags = (
        # - otevre soubor pouze pro cteni
        os.O_RDONLY
        # - getattr(): nacte atribut podle jeho nazvu
        | getattr(os, "O_BINARY", 0)
        # - getattr(): nacte atribut podle jeho nazvu
        | getattr(os, "O_NOFOLLOW", 0)
        # - getattr(): nacte atribut podle jeho nazvu
        | getattr(os, "O_NONBLOCK", 0)
    )
    # - po bloku automaticky zavre soubor
    with os.fdopen(os.open(path, flags), "rb") as stream:
        # - metadata otevreneho souboru
        info = os.fstat(stream.fileno())
        # - overi povoleny format souboru nebo textu
        if not stat.S_ISREG(info.st_mode):
            # - vrati vypocitanou hodnotu
            return []
        # - pocatecni datum nebo pozice v souboru
        start = max(0, info.st_size - MAX_READ_BYTES)
        # - preskoci bajty pred koncem souboru
        if start:
            # - presune cteni na danou pozici
            stream.seek(start - 1)
            # - rozpozna neuplny prvni radek
            if stream.read(1) != b"\n":
                # zahodi pouze neuplny prvni radek a omezi delku cteni.
                # - preskoci tuto neuplnou cast radku
                stream.readline(MAX_READ_BYTES)
        # - bajty nactene ze souboru logu
        data = stream.read(MAX_READ_BYTES)
    # pracovni proces muze posledni radek jeste zapisovat; zobrazi se pri dalsim nacteni.
    # - skryje nedokonceny posledni radek logu
    if not data.endswith(b"\n"):
        # - bajty nactene ze souboru logu
        data = data.rsplit(b"\n", 1)[0] if b"\n" in data else b""
    # - shromazdene zaznamy ke zpracovani
    records: list[tuple[str, str, bool]] = []
    # - projde jednotlive polozky nebo podminky
    # - errors='replace': postup pri neplatnem kodovani textu
    for line in data.decode("utf-8", errors="replace").splitlines():
        # - casovy udaj nalezeny v radku logu
        timestamp = _TIMESTAMP.match(line)
        # - zacne novy zaznam logu
        if timestamp or not records:
            # - prida polozku do seznamu
            records.append(
                # - zacatek seskupenych hodnot n-tice
                (
                    # - pevna hodnota pouzita v teto operaci
                    timestamp[1] if timestamp else fallback_time,
                    # - orizne radek na povolenou delku zaznamu
                    line[:MAX_RECORD_CHARS],
                    # - len(): spocita znaky nebo polozky
                    len(line) > MAX_RECORD_CHARS,
                )
            )
        # - jinak se provede tato nahradni vetev
        else:
            # - rozbali hodnoty do samostatnych promennych
            key, text, clipped = records[-1]
            # - text spojeny z radku zaznamu
            joined = text + "\n" + line
            # - shromazdene zaznamy ke zpracovani
            records[-1] = (
                # - identifikator prave sestavovaneho zaznamu
                key,
                # - orizne spojeny zaznam na povolenou delku
                joined[:MAX_RECORD_CHARS],
                # - len(): spocita znaky nebo polozky
                clipped or len(joined) > MAX_RECORD_CHARS,
            )
    # - vrati pripraveny vysledek
    return records


# === metoda: read_log_tail ===
# spoji nedavne zaznamy logu a omezi velikost odpovedi.
# vstup directory: cesta ke slozce od volajiciho
# vstup limit: nejvyssi pocet od volajiciho
# vraci: slovnik klicu a hodnot
def read_log_tail(directory: Path, limit: int = 200) -> dict:
    # - odpovidajici soubory logu s metadaty
    candidates = []
    # - pocet necitelnych souboru logu
    unavailable = 0
    # - zachyti ocekavane chyby operace
    try:
        # - ziska seznam polozek slozky logu
        paths = directory.iterdir()
        # - projde jednotlive polozky nebo podminky
        for path in paths:
            # - overi povoleny format souboru nebo textu
            if not _NAME.fullmatch(path.name) or path.is_symlink():
                # - pokracuje dalsi polozkou cyklu
                continue
            # - zachyti ocekavane chyby operace
            try:
                # - metadata otevreneho souboru
                info = path.stat()
                # - overi povoleny format souboru nebo textu
                if stat.S_ISREG(info.st_mode):
                    # - prida polozku do seznamu
                    candidates.append((info.st_mtime, info.st_size, path))
            # - zachyti chybejici nebo presunuty soubor
            except FileNotFoundError:
                # - pokracuje dalsi polozkou cyklu
                continue
            # - zachyti chybu pristupu k souborum
            except OSError:
                # - upravi prubezny pocet nebo priznak
                unavailable += 1
    # - zachyti chybejici nebo presunuty soubor
    except FileNotFoundError:
        # - vrati odpoved jako slovnik
        return {"entries": [], "files": 0, "truncated": False, "unavailable": 0}

    # - seradi shromazdene zaznamy primo v seznamu
    # - lambda: kratka nepojmenovana pomocna funkce
    candidates.sort(key=lambda item: (item[0], item[2].name), reverse=True)
    # - priznak vynechane casti vystupu
    # - len(): spocita znaky nebo polozky
    truncated = len(candidates) > MAX_FILES
    # - shromazdene pokusy nebo zaznamy logu
    entries = []
    # - projde jednotlive polozky nebo podminky
    for modified, size, path in candidates[:MAX_FILES]:
        # - upravi prubezny pocet nebo priznak
        truncated |= size > MAX_READ_BYTES
        # - zachyti ocekavane chyby operace
        try:
            # - cas souboru pro text bez data
            fallback = datetime.fromtimestamp(modified).strftime(
                # - textova hodnota zapsana primo v kodu
                "%Y-%m-%d %H:%M:%S,000"
            )
            # - projde jednotlive polozky nebo podminky
            for index, (timestamp, text, clipped) in enumerate(
                # - nacte zaznamy souboru s nahradnim casem
                _records(path, fallback)
            ):
                # - upravi prubezny pocet nebo priznak
                truncated |= clipped
                # - prida polozku do seznamu
                entries.append((timestamp, path.name, index, text))
        # - zachyti chybejici nebo presunuty soubor
        except FileNotFoundError:
            # presun logu mezi vypsanim souboru a otevrenim je bezny.
            # - pokracuje dalsi polozkou cyklu
            continue
        # - zachyti chybu pristupu k souborum
        except OSError:
            # - upravi prubezny pocet nebo priznak
            unavailable += 1
    # - seradi shromazdene zaznamy primo v seznamu
    # - lambda: kratka nepojmenovana pomocna funkce
    entries.sort(key=lambda entry: entry[:3])
    # - upravi prubezny pocet nebo priznak
    # - len(): spocita znaky nebo polozky
    truncated |= len(entries) > limit
    # - nejnovejsi zaznamy do zadaneho poctu
    selected = entries[-limit:]
    # - zbyvajici casovy nebo velikostni limit
    remaining = MAX_RESPONSE_CHARS
    # - vysledek operace pro dalsi kontroly
    result = []
    # - projde jednotlive polozky nebo podminky
    for _, name, _, text in reversed(selected):
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        if len(text) > remaining:
            # - priznak vynechane casti vystupu
            truncated = True
            # - ukonci tento cyklus
            break
        # - prida polozku do seznamu
        result.append({"file": name, "text": text})
        # - upravi prubezny pocet nebo priznak
        # - len(): spocita znaky nebo polozky
        remaining -= len(text)
    # - vrati odpoved jako slovnik
    return {
        # - entries: vraceny seznam zaznamu logu
        "entries": list(reversed(result)),
        # - files: pocet prohlednutych souboru
        # - len(): spocita znaky nebo polozky
        "files": min(len(candidates), MAX_FILES),
        # - truncated: cast dat logu byla vynechana
        "truncated": truncated,
        # - unavailable: pocet necitelnych souboru
        "unavailable": unavailable,
    }
