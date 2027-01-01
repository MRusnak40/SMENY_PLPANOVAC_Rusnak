"""omezene cteni mistnich logu, starsi soubory, viceradkove zaznamy a neduveryhodny text."""
# - vstupy: umela data z testu
# - self: testovaci instance vytvorena knihovnou unittest
# - fixtures: sdilena data ze souboru fixtures.py
# - patch: docasna nahrada metody nebo hodnoty
# - kontroly: skutecna a pote ocekavana hodnota

# - prace se systemem a prostredim
import os
# - pomocne funkce cest importu pythonu
import sys
# - docasne testovaci slozky s automatickym uklidem
import tempfile
# - testovaci knihovna pythonu a nahrady
import unittest
# - objekty cest k souborum
from pathlib import Path
# - testovaci knihovna pythonu a nahrady
from unittest.mock import patch

# - umozni zde importovat moduly backendu
# - nacte a overi identifikator z adresy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# - pomocne funkce omezeneho cteni logu
import log_reader


# === trida: LogReaderTests ===
# sdruzuje testy, ktere knihovna unittest vyhleda a spusti.
class LogReaderTests(unittest.TestCase):
    # === metoda: setUp ===
    # pred kazdou testovaci metodou pripravi cerstva testovaci data.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def setUp(self):
        # - vytvori docasnou slozku testu
        self.temp = tempfile.TemporaryDirectory()
        # - zaregistruje automaticky uklid prostredku unittest
        self.addCleanup(self.temp.cleanup)
        # - nacte a overi identifikator z adresy
        self.directory = Path(self.temp.name)

    # === metoda: write ===
    # zapise umely log do souboru v docasne testovaci slozce.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    # vstup name: nazev souboru logu dodany testem
    # vstup text: umely text logu dodany testem
    def write(self, name, text):
        # - vybrany log nebo docasny soubor
        path = self.directory / name
        # - zapise text do testovaciho souboru
        # - encoding='utf-8': kodovani textoveho souboru
        path.write_text(text, encoding="utf-8")
        # - vrati pripraveny vysledek
        return path

    # === metoda: test_missing_directory_is_empty ===
    # overovane chovani: overi prazdny vysledek pri chybejici slozce.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_missing_directory_is_empty(self):
        # - vysledek operace pro dalsi kontroly
        result = log_reader.read_log_tail(self.directory / "missing")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["entries"], [])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["files"], 0)

    # === metoda: test_merges_current_and_rotated_workers_in_timestamp_order ===
    # overovane chovani: overi casove serazene slouceni soucasnych a starsich logu procesu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_merges_current_and_rotated_workers_in_timestamp_order(self):
        # - vytvori nejnovejsi umely zaznam logu
        self.write("backend-1.log", "2027-01-01 10:00:02,000 INFO Main: Third\n")
        # - vytvori starsi viceradkovy zaznam chyby
        self.write(
            # - textova hodnota zapsana primo v kodu
            "backend-1.log.1",
            # - textova hodnota zapsana primo v kodu
            "2027-01-01 10:00:00,000 ERROR Main: First\nTraceback detail\n",
        )
        # - vytvori umely zaznam dalsiho pracovnika
        self.write("backend-2.log", "2027-01-01 10:00:01,000 INFO Worker: Second\n")
        # - vysledek operace pro dalsi kontroly
        result = log_reader.read_log_tail(self.directory)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            [r["file"] for r in result["entries"]],
            # - hodnota porovnavana v tomto overeni testu
            ["backend-1.log.1", "backend-2.log", "backend-1.log"],
        )
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("\nTraceback detail", result["entries"][0]["text"])

    # === metoda: test_unrelated_files_are_not_exposed_and_entry_limit_is_bounded ===
    # overovane chovani: overi skryti nesouvisejicich souboru a omezeni poctu zaznamu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_unrelated_files_are_not_exposed_and_entry_limit_is_bounded(self):
        # - vytvori nesouvisejici soubor, ktery musi zustat skryty
        self.write("private.env", "DO_NOT_EXPOSE\n")
        # - vytvori soubor s nepovolenym nazvem logu
        self.write("backend-private.log", "DO_NOT_EXPOSE\n")
        # - vytvori prilis starou kopii logu
        self.write("backend-1.log.4", "DO_NOT_EXPOSE\n")
        # - vytvori log s nedokoncenym poslednim radkem
        self.write(
            # - textova hodnota zapsana primo v kodu
            "backend-1.log",
            # - textova hodnota zapsana primo v kodu
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Last\n",
        )
        # - vysledek operace pro dalsi kontroly
        result = log_reader.read_log_tail(self.directory, 1)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(result["entries"]), 1)
        # - vyzaduje pravdivou podminku
        self.assertTrue(result["truncated"])
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Last", result["entries"][0]["text"])
        # - odmitne neocekavanou polozku nebo text
        self.assertNotIn("DO_NOT_EXPOSE", str(result))

    # === metoda: test_incomplete_line_waits_for_the_next_poll ===
    # overovane chovani: overi odlozeni neuplneho radku do dalsiho nacteni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_incomplete_line_waits_for_the_next_poll(self):
        # - vybrany log nebo docasny soubor
        path = self.write(
            # - textova hodnota zapsana primo v kodu
            "backend-1.log",
            # - textova hodnota zapsana primo v kodu
            "2027-01-01 10:00:00,000 INFO: First\n2027-01-01 10:00:01,000 INFO: Částečně",
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(log_reader.read_log_tail(self.directory)["entries"]), 1)
        # - po bloku automaticky zavre soubor
        # - encoding='utf-8': kodovani textoveho souboru
        with path.open("a", encoding="utf-8") as stream:
            # - dokonci predtim neuplny posledni radek
            stream.write(" hotovo\n")
        # - vysledek operace pro dalsi kontroly
        result = log_reader.read_log_tail(self.directory)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(result["entries"]), 2)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Částečně hotovo", result["entries"][-1]["text"])

    # === metoda: test_large_file_discards_a_partial_initial_line ===
    # overovane chovani: overi zahozeni neuplneho pocatecniho radku velkeho souboru.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_large_file_discards_a_partial_initial_line(self):
        # - vytvori velky soubor s textem na konci
        self.write(
            # - pevna hodnota pouzita v teto operaci
            "backend-1.log", "old" * 100 + "\n2027-01-01 10:00:00,000 INFO: Živě\n"
        )
        # - docasne nahradi chovani vybrane metody
        with patch.object(log_reader, "MAX_READ_BYTES", 60):
            # - vysledek operace pro dalsi kontroly
            result = log_reader.read_log_tail(self.directory)
        # - vyzaduje pravdivou podminku
        self.assertTrue(result["truncated"])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(result["entries"]), 1)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("Živě", result["entries"][0]["text"])

    # === metoda: test_rotated_file_count_and_payload_are_limited ===
    # overovane chovani: overi omezeni poctu starsich souboru i velikosti vystupu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_rotated_file_count_and_payload_are_limited(self):
        # - projde jednotlive polozky nebo podminky
        for i in range(3):
            # - vybrany log nebo docasny soubor
            path = self.write(
                # - textova hodnota zapsana primo v kodu
                f"backend-{i}.log", f"2027-01-01 10:00:0{i},000 INFO: {'x' * 100}\n"
            )
            # - nastavi odlisne casy uprav testovacich souboru
            os.utime(path, (1000 + i, 1000 + i))
        # - docasne nahradi chovani vybrane metody
        with (
            # - pevna hodnota pouzita v teto operaci
            patch.object(log_reader, "MAX_FILES", 2),
            # - pevna hodnota pouzita v teto operaci
            patch.object(log_reader, "MAX_RESPONSE_CHARS", 160),
        ):
            # - vysledek operace pro dalsi kontroly
            result = log_reader.read_log_tail(self.directory)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["files"], 2)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(result["entries"]), 1)
        # - vyzaduje pravdivou podminku
        self.assertTrue(result["truncated"])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["entries"][0]["file"], "backend-2.log")

    # === metoda: test_unreadable_files_are_reported ===
    # overovane chovani: overi ohlaseni necitelnych souboru.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_unreadable_files_are_reported(self):
        # - vytvori bezny umely zaznam logu
        self.write("backend-1.log", "2027-01-01 10:00:00,000 INFO: Test\n")
        # - docasne nahradi chovani vybrane metody
        # - side_effect: nahradni chovani pro tento test
        with patch.object(log_reader, "_records", side_effect=PermissionError):
            # - vysledek operace pro dalsi kontroly
            result = log_reader.read_log_tail(self.directory)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["unavailable"], 1)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(result["entries"], [])

    # === metoda: test_html_is_returned_as_literal_text_and_long_records_are_capped ===
    # overovane chovani: overi vraceni html jako textu a omezeni delky zaznamu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_html_is_returned_as_literal_text_and_long_records_are_capped(self):
        # - vytvori html jako neduveryhodny text a dlouhy zaznam
        self.write(
            # - textova hodnota zapsana primo v kodu
            "backend-1.log",
            # - textova hodnota zapsana primo v kodu
            "2027-01-01 10:00:00,000 INFO: <script>alert(1)</script>\n"
            # - textova hodnota zapsana primo v kodu
            + "x" * 10000
            # - textova hodnota zapsana primo v kodu
            + "\n",
        )
        # - vybrany databazovy zaznam
        record = log_reader.read_log_tail(self.directory)["entries"][0]
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("<script>", record["text"])
        # - overi ocekavany vysledek testu
        self.assertLessEqual(len(record["text"]), log_reader.MAX_RECORD_CHARS)
