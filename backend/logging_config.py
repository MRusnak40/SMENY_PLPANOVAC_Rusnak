"""trvale logy kazdeho procesu; nezapisuj prihlasovaci udaje, cookie ani tela pozadavku."""

# - zpravy a zapisovace logu pythonu
import logging
# - prace se systemem a prostredim
import os
# - zpravy a zapisovace logu pythonu
from logging.handlers import RotatingFileHandler
# - objekty cest k souborum
from pathlib import Path


# === metoda: log_directory ===
# urci slozku logu z argumentu, promenne prostredi nebo vychozi hodnoty.
# vstup directory: cesta ke slozce od volajiciho
# vraci: objekt cesty v souborovem systemu
def log_directory(directory: str | None = None) -> Path:
    # - vrati vypocitanou hodnotu
    # - nacte a overi identifikator z adresy
    return Path(directory or os.getenv("LOG_DIR", "logs")).resolve()




# ****************************************************************************
# *** povinne [p07.14] | trvale logovani ***
# otazka: kde se zaznamena cinnost procesu i vlaken?
# - kazdy proces dostane vlastni stridany soubor logu.
# - format obsahuje cas, proces, pid a nazev vlakna; compose uklada logy do trvaleho svazku.
# - read_log_tail z log_reader.py je omezeny cteci vstup pro prohlizec logu.
# ****************************************************************************

# === metoda: configure_logging ===
# nastavi stridane soubory logu pro aktualni proces.
# vstup directory: cesta ke slozce od volajiciho
# vraci: zadna navratova hodnota
def configure_logging(directory: str | None = None) -> None:
    # - hlavni logger sdileny mezi moduly
    root = logging.getLogger()
    # - cilovy objekt nebo slozka logu
    target = log_directory(directory)
    # - nazev logu obsahujici cislo procesu
    filename = target / f"backend-{os.getpid()}.log"
    # proces vytvoreny forkem musi pred nastavenim vlastniho logu nahradit zdedeny zapisovac.
    # - projde jednotlive polozky nebo podminky
    for existing in list(root.handlers):
        # - overi zapisovac logu aktualniho procesu
        # - getattr(): nacte atribut podle jeho nazvu
        # - str(): prevede hodnotu na text
        if getattr(existing, "_shift_owned", False) and existing.baseFilename != str(
            # - porovna uplnou cestu k souboru logu
            filename.resolve()
        ):
            # - odpoji puvodni zapisovac logu
            root.removeHandler(existing)
            # - uzavre tento prostredek
            existing.close()
    # - overi zapisovac logu aktualniho procesu
    if any(
        # - str(): prevede hodnotu na text
        isinstance(h, RotatingFileHandler) and h.baseFilename == str(filename.resolve())
        # - cyklus dodava dalsi polozku vytvarene kolekce
        for h in root.handlers
    ):
        # - ukonci funkci bez vracene hodnoty
        return
    # - vytvori potrebnou slozku
    # - parents=true: vytvori i chybejici nadrazene slozky
    # - exist_ok=true: povoli jiz existujici slozku
    target.mkdir(parents=True, exist_ok=True)
    # - zapisovac se stridanim souboru logu
    handler = RotatingFileHandler(
        # - maxbytes=5000000: pocet bajtu pred stridanim logu
        # - backupcount=3: pocet starsich kopii logu
        # - encoding='utf-8': kodovani textoveho souboru
        filename, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    # - oznaci zapisovac jako vlastni aplikaci
    handler._shift_owned = True
    # - urci podobu zaznamu logu
    handler.setFormatter(
        # - vzor vzhledu jednoho zaznamu logu
        logging.Formatter(
            # - textova hodnota zapsana primo v kodu
            "%(asctime)s %(levelname)s %(processName)s[%(process)d] %(threadName)s %(name)s: %(message)s"
        )
    )
    # - pripoji zapisovac souboru logu
    root.addHandler(handler)
    # - nastavi nejnizsi zapisovanou uroven
    root.setLevel(logging.INFO)
