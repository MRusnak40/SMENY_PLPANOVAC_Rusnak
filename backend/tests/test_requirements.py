"""spustitelne kontroly vstupu a konfigurace podle casti 2, 4, 6, 9 a 13 zadani."""
# - vstupy: umela data z testu
# - self: testovaci instance vytvorena knihovnou unittest
# - fixtures: sdilena data ze souboru fixtures.py
# - patch: docasna nahrada metody nebo hodnoty
# - kontroly: skutecna a pote ocekavana hodnota

# - pomocne funkce cest importu pythonu
import sys
# - prace se systemem a prostredim
import os
# - testovaci knihovna pythonu a nahrady
import unittest
# - zpravy a zapisovace logu pythonu
import logging
# - docasne testovaci slozky s automatickym uklidem
import tempfile
# - datumy, casove udaje a delky
from datetime import date
# - objekty cest k souborum
from pathlib import Path
# - testovaci knihovna pythonu a nahrady
from unittest.mock import MagicMock, patch

# - nastavi oddelenou testovaci databazi
os.environ.update(
    # - db_user: testovaci uzivatel databaze
    # - db_password: testovaci heslo databaze
    # - db_host: testovaci adresa databazoveho serveru
    # - db_port: testovaci port databazoveho serveru
    # - db_name: nazev oddelene testovaci databaze
    DB_USER="test", DB_PASSWORD="test", DB_HOST="127.0.0.1", DB_PORT="1", DB_NAME="test"
)
# - umozni zde importovat moduly backendu
# - nacte a overi identifikator z adresy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# - pomocne funkce validace a schemat
from pydantic import ValidationError
# - databazove modely, relace a dotazy
from sqlalchemy import create_engine, event
# - databazove modely, relace a dotazy
from sqlalchemy.exc import IntegrityError
# - pripojeni a relace projektove databaze
from database import Base
# - vytvoreni tabulek a export sql
from init_db import schema_sql
# - sdilena schemata pravidel planovani
from planning_schemas import CooperationRuleInput, CoverageProfileInput, LimitRuleInput
# - schemata vstupu a odpovedi projektu
from schemas import (
    # - schema vsech vstupu noveho zamestnance
    EmployeeCreate,
    # - schema castecne aktualizace zamestnance
    EmployeePatch,
    # - schema voleb spusteni generovani
    GenerationStart,
    # - schema vyberu mesice a obdobi
    PlanningInput,
    # - schema vytvoreni pozadavku zamestnance
    RequestCreate,
    # - schema castecne aktualizace pozadavku
    RequestPatch,
    # - schema konfigurace planovani
    SettingsPayload,
    # - schema zmeny prirazeni smeny
    ShiftUpdate,
    # - schema nove nabidky vymeny
    SwapCreate,
)
# - interaktivni vytvoreni uctu vedouciho
import create_manager
# - doplneni databazoveho schematu migraci
import migrate_db
# - sdilene nastaveni trvalych logu
import logging_config
# - umela data ze souboru tests/fixtures.py
from fixtures import settings
# - tridy projektovych databazovych tabulek
from models import (
    # - model prihlasovaciho uctu
    User,
    # - model osobnich udaju zamestnance
    Employee,
    # - model pojmenovane kvalifikace
    Qualification,
    # - model pozadovaneho obsazeni smeny
    CoverageProfile,
    # - model globalnich nebo osobnich limitu
    LimitRule,
    # - model pokrocileho pravidla spoluprace
    CooperationRule,
    # - model kolegy v pravidle spoluprace
    CooperationMember,
)


# === trida: RequirementsTests ===
# sdruzuje testy, ktere knihovna unittest vyhleda a spusti.
class RequirementsTests(unittest.TestCase):
    # === metoda: test_staffing_has_four_independent_profiles ===
    # overovane chovani: overi ctyri nezavisle profily obsazeni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staffing_has_four_independent_profiles(self):
        # - kombinace profilu obsazeni urcene testem
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        profiles = [
            # - vytvori slovnik klicu a hodnot
            dict(
                # - daykind: pracovni den nebo vikend
                dayKind=d,
                # - shifttype: denni, nocni nebo oba typy
                shiftType=s,
                # - total: pozadovany celkovy pocet pracovniku
                total=2 if d == "weekdays" else 1,
                # - doctors=1: pozadovany pocet lekaru
                doctors=1,
                # - nurses=0: pozadovany pocet sester
                nurses=0,
            )
            # - textova hodnota zapsana primo v kodu
            for d in ("weekdays", "weekends")
            # - textova hodnota zapsana primo v kodu
            for s in ("day", "night")
        ]
        # - overeny vstup nebo rozebrana adresa
        parsed = SettingsPayload.model_validate(
            # - **mapping: slouci existujici hodnoty slovniku
            {**settings(), "coverageProfiles": profiles}
        )
        # - porovna skutecnou a ocekavanou hodnotu
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.assertEqual([p.total for p in parsed.coverage_profiles], [2, 2, 1, 1])
        # - projde jednotlive vstupni pripady testu
        for invalid in (profiles[:3], [profiles[0]] * 4):
            # - ocekava a zachyti tuto vyjimku
            with self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                SettingsPayload.model_validate(
                    # - **mapping: slouci existujici hodnoty slovniku
                    {**settings(), "coverageProfiles": invalid}
                )

    # === metoda: test_staffing_rejects_impossible_profession_and_qualification_counts ===
    # overovane chovani: overi odmitnuti nemoznych poctu profesi a kvalifikaci v obsazeni.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_staffing_rejects_impossible_profession_and_qualification_counts(self):
        # - projde jednotlive vstupni pripady testu
        for changes in (
            # - doctors=2: pozadovany pocet lekaru
            # - nurses=1: pozadovany pocet sester
            dict(doctors=2, nurses=1),
            # - qualificationcount=3: pozadovany pocet kvalifikovanych lekaru
            # - qualification='icu': nazev pozadovane kvalifikace
            dict(qualificationCount=3, qualification="ICU"),
            # - qualificationcount=1: pozadovany pocet kvalifikovanych lekaru
            dict(qualificationCount=1),
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                CoverageProfileInput.model_validate(
                    # - **mapping: slouci existujici hodnoty slovniku
                    {
                        # - daykind: pracovni den nebo vikend
                        "dayKind": "weekends",
                        # - shifttype: denni, nocni nebo oba typy
                        "shiftType": "night",
                        # - total: pozadovany celkovy pocet pracovniku
                        "total": 2,
                        # - doctors: pozadovany pocet lekaru
                        "doctors": 0,
                        # - nurses: pozadovany pocet sester
                        "nurses": 0,
                        # - rozbali vybrane zmeny testovacich dat
                        **changes,
                    }
                )

    # === metoda: test_week_and_period_limits_coexist ===
    # overovane chovani: overi soubezne tydenni limity a limity obdobi.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_week_and_period_limits_coexist(self):
        # - data vstupu nebo odpovedi
        data = SettingsPayload.model_validate(
            # - **mapping: slouci existujici hodnoty slovniku
            {
                # - router ukladani nastaveni
                **settings(),
                # - limitrules: pokrocila pravidla pracovnich limitu
                "limitRules": [
                    # - scope='week': limity za tyden nebo obdobi
                    # - minday=1: nejmensi pocet dennich smen
                    # - maxtotal=4: nejvetsi celkovy pocet smen
                    dict(scope="week", minDay=1, maxTotal=4),
                    # - scope='period': limity za tyden nebo obdobi
                    # - mintotal=10: nejmensi celkovy pocet smen
                    # - maxtotal=20: nejvetsi celkovy pocet smen
                    dict(scope="period", minTotal=10, maxTotal=20),
                ],
            }
        )
        # - porovna skutecnou a ocekavanou hodnotu
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.assertEqual([r.scope for r in data.limit_rules], ["week", "period"])

    # === metoda: test_weekly_limits_and_disabled_rules ===
    # overovane chovani: overi tydenni limity a vypnuta pravidla.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_weekly_limits_and_disabled_rules(self):
        # - vyzaduje chybejici ulozenou hodnotu
        # - scope='week': limity za tyden nebo obdobi
        self.assertIsNone(LimitRuleInput(scope="week").max_total)
        # - projde jednotlive vstupni pripady testu
        for changes in (
            # - maxday=8: nejvetsi pocet dennich smen
            dict(maxDay=8),
            # - maxtotal=15: nejvetsi celkovy pocet smen
            dict(maxTotal=15),
            # - maxhours=169: nejvetsi pocet pracovnich hodin
            dict(maxHours=169),
            # - minday=3: nejmensi pocet dennich smen
            # - maxday=2: nejvetsi pocet dennich smen
            dict(minDay=3, maxDay=2),
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                # - scope='week': limity za tyden nebo obdobi
                # - **: rozbali slovnik na pojmenovane argumenty
                LimitRuleInput.model_validate(dict(scope="week", **changes))

    # === metoda: test_enabled_rest_requires_twelve_hours ===
    # overovane chovani: overi minimalne dvanact hodin zapnuteho odpocinku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_enabled_rest_requires_twelve_hours(self):
        # - projde jednotlive vstupni pripady testu
        for hours in (None, 0, 11.5):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(hours=hours), self.assertRaises(ValidationError):
                # - scope='week': limity za tyden nebo obdobi
                # - rest_enabled=true: zapne pravidlo minimalniho odpocinku
                # - rest_hours: minimalni odpocinek v hodinach
                LimitRuleInput(scope="week", rest_enabled=True, rest_hours=hours)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - scope='week': limity za tyden nebo obdobi
            # - rest_enabled=true: zapne pravidlo minimalniho odpocinku
            # - rest_hours=12: minimalni odpocinek v hodinach
            LimitRuleInput(scope="week", rest_enabled=True, rest_hours=12).rest_hours,
            # - hodnota porovnavana v tomto overeni testu
            12,
        )
        # - vyzaduje nepravdivou podminku
        self.assertFalse(
            # - scope='week': limity za tyden nebo obdobi
            # - rest_enabled=false: zapne pravidlo minimalniho odpocinku
            # - rest_hours=0: minimalni odpocinek v hodinach
            LimitRuleInput(scope="week", rest_enabled=False, rest_hours=0).rest_enabled
        )

    # === metoda: test_dated_limits_reject_partial_or_reversed_intervals ===
    # overovane chovani: overi odmitnuti neuplnych nebo obracenych dat limitu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_dated_limits_reject_partial_or_reversed_intervals(self):
        # - projde jednotlive vstupni pripady testu
        for changes in (
            # - textova hodnota zapsana primo v kodu
            {"from": "2027-01-01"},
            # - textova hodnota zapsana primo v kodu
            {"from": "2027-02-01", "to": "2027-01-01"},
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                # - **mapping: slouci existujici hodnoty slovniku
                LimitRuleInput.model_validate({"scope": "period", **changes})

    # === metoda: test_cooperation_any_of_group_and_bounded_suspension ===
    # overovane chovani: overi skupinu alternativnich kolegu a casove omezene vypnuti vazby.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_cooperation_any_of_group_and_bounded_suspension(self):
        # - vybrany databazovy zaznam
        row = CooperationRuleInput.model_validate(
            # - vytvori slovnik klicu a hodnot
            dict(
                # - relationtype='required': zakazana nebo pozadovana spoluprace
                relationType="required",
                # - colleagueids: identifikatory propojenych zamestnancu
                colleagueIds=["2", "3"],
                # - weekdays: cisla dnu, pondeli je prvni
                weekdays=[0, 4],
                # - shifttype='night': denni, nocni nebo oba typy
                shiftType="night",
            )
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(row.colleague_ids, ["2", "3"])
        # - projde jednotlive vstupni pripady testu
        for invalid in (
            # - enabled=false: zapnuti nebo docasne vypnuti pravidla
            dict(enabled=False),
            # - colleagueids: identifikatory propojenych zamestnancu
            dict(colleagueIds=["2", "2"]),
            # - weekdays: cisla dnu, pondeli je prvni
            dict(weekdays=[7]),
            # - weekdays: cisla dnu, pondeli je prvni
            dict(weekdays=[0, 0]),
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                CooperationRuleInput.model_validate(
                    # - **mapping: slouci existujici hodnoty slovniku
                    {"relationType": "blocked", "colleagueIds": ["2"], **invalid}
                )

    # === metoda: test_individual_rules_are_not_discarded ===
    # overovane chovani: overi zachovani osobnich pravidel.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_individual_rules_are_not_discarded(self):
        # - vybrany databazovy zaznam
        row = EmployeePatch.model_validate(
            # - vytvori slovnik klicu a hodnot
            dict(
                # - limitrules: pokrocila pravidla pracovnich limitu
                limitRules=[
                    # - scope='week': limity za tyden nebo obdobi
                    # - minday=2: nejmensi pocet dennich smen
                    dict(scope="week", minDay=2),
                    # - scope='period': limity za tyden nebo obdobi
                    # - maxtotal=15: nejvetsi celkovy pocet smen
                    dict(scope="period", maxTotal=15),
                ],
                # - cooperationrules: pokrocila pravidla vztahu s kolegy
                cooperationRules=[
                    # - relationtype='required': zakazana nebo pozadovana spoluprace
                    # - colleagueids: identifikatory propojenych zamestnancu
                    dict(relationType="required", colleagueIds=["3", "4"])
                ],
            )
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(row.limit_rules), 2)
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(row.cooperation_rules[0].colleague_ids), 2)

    # === metoda: test_month_and_custom_period_cover_leap_year_and_year_boundary ===
    # overovane chovani: overi mesic a vlastni obdobi v prestupnem roce a pres prelom roku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_month_and_custom_period_cover_leap_year_and_year_boundary(self):
        # - porovna skutecnou a ocekavanou hodnotu
        # - month='2028-02': klic planovaneho mesice
        self.assertEqual(PlanningInput(month="2028-02").to_date, date(2028, 2, 29))
        # - vybrany databazovy zaznam
        row = PlanningInput.model_validate(
            # - textova hodnota zapsana primo v kodu
            {"month": "2027-12", "from": "2027-12-29", "to": "2028-01-05"}
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(row.to_date, date(2028, 1, 5))
        # - projde jednotlive vstupni pripady testu
        for body in (
            # - textova hodnota zapsana primo v kodu
            {"month": "0000-01"},
            # - textova hodnota zapsana primo v kodu
            {"month": "2027-02", "from": "2027-03-01", "to": "2027-03-02"},
            # - textova hodnota zapsana primo v kodu
            {"month": "2027-01", "from": "2027-01-01", "to": "2028-02-01"},
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(body=body), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                PlanningInput.model_validate(body)

    # === metoda: test_generation_modes_require_the_correct_parameter ===
    # overovane chovani: overi spravny povinny parametr rezimu generovani.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_generation_modes_require_the_correct_parameter(self):
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - month='2027-02': klic planovaneho mesice
            # - processes=2: pozadovany pocet pracovnich procesu
            # - mode='limit': rezim zpracovani nebo generovani
            # - limit=1: nejvyssi pozadovany pocet reseni
            GenerationStart(month="2027-02", processes=2, mode="LIMIT", limit=1).limit,
            # - hodnota porovnavana v tomto overeni testu
            1,
        )
        # - projde jednotlive vstupni pripady testu
        for body in (
            # - mode='limit': rezim zpracovani nebo generovani
            dict(mode="LIMIT"),
            # - mode='timeout': rezim zpracovani nebo generovani
            dict(mode="TIMEOUT"),
            # - mode='limit': rezim zpracovani nebo generovani
            # - limit=0: nejvyssi pozadovany pocet reseni
            dict(mode="LIMIT", limit=0),
            # - mode='timeout': rezim zpracovani nebo generovani
            # - timeout=0: casovy limit generovani
            dict(mode="TIMEOUT", timeout=0),
        ):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(body=body), self.assertRaises(ValidationError):
                # - month='2027-02': klic planovaneho mesice
                # - processes=2: pozadovany pocet pracovnich procesu
                # - **: rozbali slovnik na pojmenovane argumenty
                GenerationStart(month="2027-02", processes=2, **body)
        # - vysledek operace pro dalsi kontroly
        result = GenerationStart(
            # - month='2027-02': klic planovaneho mesice
            # - processes=1: pozadovany pocet pracovnich procesu
            # - mode='unlimited': rezim zpracovani nebo generovani
            # - limit=1: nejvyssi pozadovany pocet reseni
            # - timeout=1: casovy limit generovani
            month="2027-02", processes=1, mode="UNLIMITED", limit=1, timeout=1
        )
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(result.limit)
        # - vyzaduje chybejici ulozenou hodnotu
        self.assertIsNone(result.timeout)

    # === metoda: test_recurring_availability_keeps_shift_permission_separate_from_preference ===
    # overovane chovani: overi oddeleni povoleni smeny od preference u opakovane dostupnosti.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_recurring_availability_keeps_shift_permission_separate_from_preference(
        # - self: aktualni objekt; python jej doda pri volani metody
        self,
    ):
        # - vybrany databazovy zaznam
        row = RequestCreate.model_validate(
            # - slovnik s pojmenovanymi hodnotami
            {
                # - textova hodnota zapsana primo v kodu
                "type": "Dostupnost",
                # - from: prvni datum intervalu vcetne
                "from": "2027-02-01",
                # - to: posledni datum intervalu vcetne
                "to": "2027-02-28",
                # - shifttype: denni, nocni nebo oba typy
                "shiftType": "night",
                # - recurring: opakuje pozadavek podle dne tydne
                "recurring": True,
                # - recurringdays: opakovane dny, pondeli je nula
                "recurringDays": [0, 2],
            }
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(row.request_type, "Dostupnost")
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(row.recurring_days, [0, 2])
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(row.shift_type, "night")
        # - projde jednotlive vstupni pripady testu
        for days in ([], [1, 1], [7]):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(days=days), self.assertRaises(ValidationError):
                # - overi vstup pomoci schematu pydantic
                RequestCreate.model_validate(
                    # - **mapping: slouci existujici hodnoty slovniku
                    # - model_dump(): prevede model na slovnik pythonu
                    {**row.model_dump(by_alias=True), "recurringDays": days}
                )

    # === metoda: test_recorded_is_distinct_from_approved ===
    # overovane chovani: overi odlisnost evidovaneho a schvaleneho pozadavku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_recorded_is_distinct_from_approved(self):
        # - data pozadavku nebo rozebrana odpoved
        body = {"type": "Dovolená", "from": "2027-02-01", "to": "2027-02-02"}
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - **mapping: slouci existujici hodnoty slovniku
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            # - hodnota porovnavana v tomto overeni testu
            "recorded",
        )
        # - vyzaduje rozdilne skutecne hodnoty
        self.assertNotEqual(
            # - **mapping: slouci existujici hodnoty slovniku
            RequestCreate.model_validate({**body, "status": "recorded"}).status,
            # - hodnota porovnavana v tomto overeni testu
            "approved",
        )

    # === metoda: test_partial_updates_preserve_omission_and_clear_overrides ===
    # overovane chovani: overi zachovani vynechanych poli a zruseni vyjimek pri castecne aktualizaci.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_partial_updates_preserve_omission_and_clear_overrides(self):
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - model_dump(): prevede model na slovnik pythonu
            EmployeePatch.model_validate(
                # - hodnota porovnavana v tomto overeni testu
                {"minShifts": None, "password": ""}
            # - exclude_unset: vynecha pole neposlana uzivatelem
            ).model_dump(exclude_unset=True),
            # - hodnota porovnavana v tomto overeni testu
            {"min_shifts": None, "password": None},
        )
        # - ocekava a zachyti tuto vyjimku
        with self.assertRaises(ValidationError):
            # - overi vstup pomoci schematu pydantic
            RequestPatch.model_validate({"from": None})

    # === metoda: test_empty_shift_can_be_submitted_for_server_rule_validation ===
    # overovane chovani: overi odeslani prazdne smeny k validaci serverem.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_empty_shift_can_be_submitted_for_server_rule_validation(self):
        # - porovna skutecnou a ocekavanou hodnotu
        # - employee_ids: identifikatory prirazenych zamestnancu
        self.assertEqual(ShiftUpdate(employee_ids=[]).employee_ids, [])
        # - projde jednotlive vstupni pripady testu
        for ids in (["2", "2"], ["2147483648"], ["0"]):
            # - ocekava a zachyti tuto vyjimku
            with self.subTest(ids=ids), self.assertRaises(ValidationError):
                # - employee_ids: identifikatory prirazenych zamestnancu
                ShiftUpdate(employee_ids=ids)

    # === metoda: test_swap_pairs_preserve_order_and_reject_duplicates ===
    # overovane chovani: overi zachovani poradi dvojic vymeny a odmitnuti duplicit.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_swap_pairs_preserve_order_and_reject_duplicates(self):
        # - data pozadavku nebo rozebrana odpoved
        body = dict(
            # - offeredshiftid='1': identifikator nabizene smeny odesilatele
            offeredShiftId="1",
            # - candidates: dvojice prijemcu a cilovych smen
            candidates=[
                # - employeeid='2': identifikator uctu zamestnance
                # - shiftid='3': identifikator souvisejici smeny
                dict(employeeId="2", shiftId="3"),
                # - employeeid='4': identifikator uctu zamestnance
                # - shiftid='5': identifikator souvisejici smeny
                dict(employeeId="4", shiftId="5"),
            ],
        )
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            [p.employee_id for p in SwapCreate.model_validate(body).candidates],
            # - hodnota porovnavana v tomto overeni testu
            ["2", "4"],
        )
        # - ocekava a zachyti tuto vyjimku
        with self.assertRaises(ValidationError):
            # - overi vstup pomoci schematu pydantic
            SwapCreate.model_validate(
                # - **mapping: slouci existujici hodnoty slovniku
                {**body, "candidates": [body["candidates"][0]] * 2}
            )

    # === metoda: test_postgresql_schema_compiles_without_a_database ===
    # overovane chovani: overi sestaveni schematu postgresql bez databaze.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_postgresql_schema_compiles_without_a_database(self):
        # - text sql vytvoreny z modelu
        sql = schema_sql()
        # - porovna skutecnou a ocekavanou hodnotu
        self.assertEqual(len(Base.metadata.tables), 21)
        # - projde jednotlive vstupni pripady testu
        for name in (
            # - textova hodnota zapsana primo v kodu
            "coverage_profiles",
            # - textova hodnota zapsana primo v kodu
            "limit_rules",
            # - textova hodnota zapsana primo v kodu
            "cooperation_rules",
            # - textova hodnota zapsana primo v kodu
            "cooperation_members",
            # - textova hodnota zapsana primo v kodu
            "refresh_tokens",
        ):
            # - vyzaduje ocekavanou polozku nebo text
            self.assertIn(f"CREATE TABLE {name}", sql)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("WHERE is_selected", sql)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("WHERE status = 'published'", sql)
        # - vyzaduje ocekavanou polozku nebo text
        self.assertIn("WHERE used_at IS NULL", sql)
        # - vyzaduje pravdivou podminku
        self.assertTrue(sql.rstrip().endswith("COMMIT;"))

    # === metoda: test_additive_migration_does_not_run_on_current_schema ===
    # overovane chovani: overi, ze doplnujici migrace nic neprovadi na aktualnim schematu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_additive_migration_does_not_run_on_current_schema(self):
        # - pripojeni sqlalchemy nebo testovaci nahrada
        connection = MagicMock()
        # - docasne nahradi chovani vybrane metody
        with patch.object(migrate_db, "inspect") as inspect:
            # - hodnota vracena nahradni metodou
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            inspect.return_value.get_columns.return_value = [
                # - textova hodnota zapsana primo v kodu
                {"name": n} for n in ("month", "from_date", "to_date", "is_selected")
            ]
            # - vyzaduje nepravdivou podminku
            self.assertFalse(migrate_db.upgrade(connection))
            # - vyzaduje zadna volani nahrady
            connection.exec_driver_sql.assert_not_called()
            # - hodnota vracena nahradni metodou
            inspect.return_value.get_columns.return_value = [{"name": "month"}]
            # - vyzaduje pravdivou podminku
            self.assertTrue(migrate_db.upgrade(connection))
            # - sql zachycene testovaci nahradou
            statement = connection.exec_driver_sql.call_args.args[0]
            # - vyzaduje ocekavanou polozku nebo text
            self.assertIn("ADD COLUMN IF NOT EXISTS", statement)
            # - odmitne neocekavanou polozku nebo text
            self.assertNotIn("DROP TABLE", statement)

    # === metoda: test_database_rejects_bad_limits_counts_and_missing_colleagues ===
    # overovane chovani: overi databazove odmitnuti chybnych limitu, poctu a chybejicich kolegu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_database_rejects_bad_limits_counts_and_missing_colleagues(self):
        # - spravce pripojeni k databazi
        engine = create_engine("sqlite://")

        # === metoda: functions ===
        # prida sql funkce a kontroly cizich klicu potrebne pro testy sqlite.
        # vstup connection: otevrene pripojeni dodane sqlalchemy
        # vstup record: zaznam pripojeni dodany sqlalchemy
        # - sqlalchemy zavola obsluhu teto udalosti
        @event.listens_for(engine, "connect")
        def functions(connection, record):
            # - zaregistruje pomocnou sql funkci pro sqlite
            # - lambda: kratka nepojmenovana pomocna funkce
            connection.create_function("btrim", 1, lambda s: s.strip())
            # - provede pripraveny sql prikaz
            connection.execute("PRAGMA foreign_keys = ON")

        # - vybrane definice tabulek sqlalchemy
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        tables = [
            # - definice databazove tabulky uvedeneho modelu
            m.__table__
            # - cyklus dodava dalsi polozku vytvarene kolekce
            for m in (
                # - model prihlasovaciho uctu
                User,
                # - model osobnich udaju zamestnance
                Employee,
                # - model pojmenovane kvalifikace
                Qualification,
                # - model pozadovaneho obsazeni smeny
                CoverageProfile,
                # - model globalnich nebo osobnich limitu
                LimitRule,
                # - model pokrocileho pravidla spoluprace
                CooperationRule,
                # - model kolegy v pravidle spoluprace
                CooperationMember,
            )
        ]
        # - zachyti ocekavane chyby operace
        try:
            # - vytvori chybejici tabulky modelu
            Base.metadata.create_all(engine, tables=tables)
            # - vstup zamerne porusujici pravidlo
            invalid = [
                # - zacatek seskupenych hodnot n-tice
                (
                    # - definice databazove tabulky uvedeneho modelu
                    CoverageProfile.__table__,
                    # - vytvori slovnik klicu a hodnot
                    dict(
                        # - day_kind='weekdays': pracovni den nebo vikend
                        day_kind="weekdays",
                        # - shift_type='day': denni, nocni nebo oba typy
                        shift_type="day",
                        # - total=2: pozadovany celkovy pocet pracovniku
                        total=2,
                        # - doctors=3: pozadovany pocet lekaru
                        doctors=3,
                        # - nurses=0: pozadovany pocet sester
                        nurses=0,
                    ),
                ),
                # - scope='week': limity za tyden nebo obdobi
                # - max_hours=169: nejvetsi pocet pracovnich hodin
                (LimitRule.__table__, dict(scope="week", max_hours=169)),
                # - scope='week': limity za tyden nebo obdobi
                # - min_day=3: nejmensi pocet dennich smen
                # - max_day=2: nejvetsi pocet dennich smen
                (LimitRule.__table__, dict(scope="week", min_day=3, max_day=2)),
                # - zacatek seskupenych hodnot n-tice
                (
                    # - definice databazove tabulky uvedeneho modelu
                    CooperationRule.__table__,
                    # - employee_id=999: identifikator uctu zamestnance
                    # - relation_type='blocked': zakazana nebo pozadovana spoluprace
                    dict(employee_id=999, relation_type="blocked"),
                ),
            ]
            # - projde jednotlive polozky nebo podminky
            for table, row in invalid:
                # - ocekava a zachyti tuto vyjimku
                with (
                    # - table: testovaci nazev tabulky
                    self.subTest(table=table.name),
                    # - hodnota porovnavana v tomto overeni testu
                    self.assertRaises(IntegrityError),
                    # - otevre testovaci databazovou transakci s uklidem
                    engine.begin() as connection,
                ):
                    # - provede pripraveny sql prikaz
                    # - **: rozbali slovnik na pojmenovane argumenty
                    connection.execute(table.insert().values(**row))
        # - uklid se provede i pri chybe nebo preruseni
        finally:
            # - uvolni spojeni databazoveho enginu
            engine.dispose()

    # === metoda: test_manager_creation_accepts_eight_characters_and_hashes_password ===
    # overovane chovani: overi prijeti osmiznakoveho hesla vedouciho a vytvoreni jeho otisku.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_creation_accepts_eight_characters_and_hashes_password(self):
        # - docasne nahradi chovani vybrane metody
        with (
            # - nazev nebo hodnota docasne nahrady v testu
            patch(
                # - side_effect: nahradni chovani pro tento test
                "builtins.input", side_effect=["Test Manager", "manager@example.com"]
            ),
            # - docasne nahradi metodu vybraneho objektu
            patch.object(
                # - side_effect: nahradni chovani pro tento test
                create_manager, "getpass", side_effect=["12345678", "12345678"]
            ),
            # - textova hodnota zapsana primo v kodu
            patch.object(create_manager, "SessionLocal") as session,
            # - docasne nahradi metodu vybraneho objektu
            patch.object(
                # - return_value='encoded-password': hodnota vracena nahradni metodou
                create_manager, "hash_password", return_value="encoded-password"
            ),
            # - nazev nebo hodnota docasne nahrady v testu
            patch("builtins.print"),
        ):
            # - zavola interaktivni tvorbu vedouciho s nahradami vstupu
            create_manager.main()
            # - vybrany databazovy zaznam
            row = session.begin.return_value.__enter__.return_value.add.call_args.args[
                # - pevna hodnota pouzita v teto operaci
                0
            ]
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(row.password_hash, "encoded-password")
            # - porovna skutecnou a ocekavanou hodnotu
            self.assertEqual(row.role, "manager")

    # === metoda: test_persistent_logging_is_idempotent_and_separates_worker_files ===
    # overovane chovani: overi opakovatelnost nastaveni logu a oddelene soubory pracovnich procesu.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_persistent_logging_is_idempotent_and_separates_worker_files(self):
        # - logger pouzity timto testem
        logger = logging.Logger("isolated-test")
        # - automaticky odstrani docasnou testovaci slozku
        with tempfile.TemporaryDirectory() as directory:
            # - zachyti ocekavane chyby operace
            try:
                # - docasne nahradi chovani vybrane metody
                with (
                    # - docasne nahradi metodu vybraneho objektu
                    patch.object(
                        # - return_value: hodnota vracena nahradni metodou
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    # - return_value=10001: hodnota vracena nahradni metodou
                    patch.object(logging_config.os, "getpid", return_value=10001),
                ):
                    # - nastavi zapisovani do docasne slozky
                    logging_config.configure_logging(directory)
                    # - zopakuje nastaveni pro overeni bez duplicit
                    logging_config.configure_logging(directory)
                    # - porovna skutecnou a ocekavanou hodnotu
                    self.assertEqual(len(logger.handlers), 1)
                    # - zapise informacni zpravu do logu
                    logger.info("Parent event")
                # - docasne nahradi chovani vybrane metody
                with (
                    # - docasne nahradi metodu vybraneho objektu
                    patch.object(
                        # - return_value: hodnota vracena nahradni metodou
                        logging_config.logging, "getLogger", return_value=logger
                    ),
                    # - return_value=10002: hodnota vracena nahradni metodou
                    patch.object(logging_config.os, "getpid", return_value=10002),
                ):
                    # - nasimuluje nastaveni logu dalsiho procesu
                    logging_config.configure_logging(directory)
                    # - zapise informacni zpravu do logu
                    logger.info("Worker event")
                # - porovna skutecnou a ocekavanou hodnotu
                self.assertEqual(len(logger.handlers), 1)
                # - text logu rodicovskeho procesu
                # - nacte a overi identifikator z adresy
                parent = (Path(directory) / "backend-10001.log").read_text(
                    # - encoding='utf-8': kodovani textoveho souboru
                    encoding="utf-8"
                )
                # - text logu pracovniho procesu
                # - nacte a overi identifikator z adresy
                worker = (Path(directory) / "backend-10002.log").read_text(
                    # - encoding='utf-8': kodovani textoveho souboru
                    encoding="utf-8"
                )
                # - vyzaduje ocekavanou polozku nebo text
                self.assertIn("Parent event", parent)
                # - odmitne neocekavanou polozku nebo text
                self.assertNotIn("Worker event", parent)
                # - vyzaduje ocekavanou polozku nebo text
                self.assertIn("Worker event", worker)
            # - uklid se provede i pri chybe nebo preruseni
            finally:
                # - projde jednotlive polozky nebo podminky
                for handler in list(logger.handlers):
                    # - uzavre tento prostredek
                    handler.close()
                    # - odpoji puvodni zapisovac logu
                    logger.removeHandler(handler)

    # === metoda: test_manager_creation_rejects_bad_email_and_short_password_before_database ===
    # overovane chovani: overi odmitnuti chybneho emailu a kratkeho hesla vedouciho pred pristupem k databazi.
    # vstup self: testovaci instance vytvorena knihovnou unittest
    def test_manager_creation_rejects_bad_email_and_short_password_before_database(
        # - self: aktualni objekt; python jej doda pri volani metody
        self,
    ):
        # - projde jednotlive vstupni pripady testu
        for email, password in (
            # - textova hodnota zapsana primo v kodu
            ("not-an-email", "12345678"),
            # - textova hodnota zapsana primo v kodu
            ("manager@example.com", "1234567"),
        ):
            # - ocekava a zachyti tuto vyjimku
            with (
                # - email: emailova adresa uctu
                self.subTest(email=email),
                # - side_effect: nahradni chovani pro tento test
                patch("builtins.input", side_effect=["Test Manager", email]),
                # - docasne nahradi metodu vybraneho objektu
                patch.object(
                    # - side_effect: nahradni chovani pro tento test
                    create_manager, "getpass", side_effect=[password, password]
                ),
                # - textova hodnota zapsana primo v kodu
                patch.object(create_manager, "SessionLocal") as session,
                # - hodnota porovnavana v tomto overeni testu
                self.assertRaises(SystemExit),
            ):
                # - zavola tvorbu vedouciho s neplatnym testovacim vstupem
                create_manager.main()
            # - vyzaduje zadna volani nahrady
            session.begin.assert_not_called()


# - provede jen pri primem spusteni souboru
if __name__ == "__main__":
    # - pri primem spusteni spusti testy
    unittest.main()
