"""konfiguracni schemata podle zadani ve slozce description; vyhodnoceni patri do services/."""
# - typy: str znamena text; int cele cislo
# - typy: bool znamena true/false; float desetinne cislo
# - none: zadna hodnota nebyla dodana
# - list[t]: seznam obsahujici hodnoty typu t
# - t | none: typ pripoustejici chybejici hodnotu
# - field: pravidla vstupu a vychozi hodnoty
# - literal: prijme pouze uvedene hodnoty
# - validatory: pydantic je spousti automaticky

# - datumy, casove udaje a delky
from datetime import date
# - typove napovedy a metadata validace
from typing import Annotated, Literal

# - pomocne funkce validace a schemat
from pydantic import BaseModel, ConfigDict, Field, model_validator
# - pomocne funkce validace a schemat
from pydantic.alias_generators import to_camel


# === Class: RuleInput ===
# urcuje typy poli, ktera pydantic nacte a overi.
class RuleInput(BaseModel):
    # - nastaveni nacitani a nazvu poli pydantic
    model_config = ConfigDict(
        # - alias_generator: vytvori nazvy poli pro vnejsi rozhrani
        # - populate_by_name=true: prijme take interni nazvy poli pythonu
        # - extra='forbid': zpusob zpracovani neznamych vstupnich poli
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


# === Class: DatedRule ===
# urcuje typy poli, ktera pydantic nacte a overi.
class DatedRule(RuleInput):
    # - prvni datum intervalu vcetne
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - alias='from': vnejsi nazev v json nebo hlavicce
    from_date: date | None = Field(default=None, alias="from")
    # - posledni datum intervalu vcetne
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - alias='to': vnejsi nazev v json nebo hlavicce
    to_date: date | None = Field(default=None, alias="to")

    # === Method: valid_dates ===
    # vyzaduje obe data zaroven a overi jejich poradi.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_dates(self):
        # - overi platnost intervalu dat
        if (self.from_date is None) != (self.to_date is None):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Supply both dates or leave both empty.")
        # - overi platnost intervalu dat
        if self.from_date and self.from_date > self.to_date:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Start date cannot be after end date.")
        # - vrati overenou instanci modelu
        return self


# === Class: LimitRuleInput ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LimitRuleInput(DatedRule):
    # - limity za tyden nebo obdobi
    scope: Literal["week", "period"]
    # - nejmensi pocet dennich smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    min_day: int | None = Field(default=None, ge=0, le=366)
    # - nejvetsi pocet dennich smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    max_day: int | None = Field(default=None, ge=0, le=366)
    # - nejmensi pocet nocnich smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    min_night: int | None = Field(default=None, ge=0, le=366)
    # - nejvetsi pocet nocnich smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    max_night: int | None = Field(default=None, ge=0, le=366)
    # - nejmensi celkovy pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=732: nejvetsi povolena hodnota vcetne
    min_total: int | None = Field(default=None, ge=0, le=732)
    # - nejvetsi celkovy pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=732: nejvetsi povolena hodnota vcetne
    max_total: int | None = Field(default=None, ge=0, le=732)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=8784: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    max_hours: float | None = Field(default=None, ge=0, le=8784, allow_inf_nan=False)
    # - nejvetsi pocet dennich smen za sebou
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    max_consecutive_days: int | None = Field(default=None, ge=1, le=366)
    # - nejvetsi pocet nocnich smen za sebou
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=366: nejvetsi povolena hodnota vcetne
    max_consecutive_nights: int | None = Field(default=None, ge=1, le=366)
    # - zapne pravidlo minimalniho odpocinku
    rest_enabled: bool | None = None
    # - minimalni odpocinek v hodinach
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=72: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    rest_hours: float | None = Field(default=None, ge=0, le=72, allow_inf_nan=False)
    # - zakaze dve smeny v jednom dni
    no_double: bool | None = None
    # - zakaze denni smenu po nocni
    no_day_after_night: bool | None = None

    # === Method: valid_limits ===
    # overi vzajemny soulad minim, maxim a souvisejicich limitu.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_limits(self):
        # - projde jednotlive uvedene moznosti
        for kind in ("day", "night", "total"):
            # - rozbali hodnoty do samostatnych promennych
            # - getattr(): nacte atribut podle jeho nazvu
            low, high = getattr(self, f"min_{kind}"), getattr(self, f"max_{kind}")
            # - overi chybejici hodnotu
            if low is not None and high is not None and low > high:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError("Minimum cannot exceed maximum.")
            # - urci maximum podle typu smen a rozsahu
            bound = (
                # - pevna hodnota pouzita v teto operaci
                (14 if kind == "total" else 7)
                # - textova hodnota zapsana primo v kodu
                if self.scope == "week"
                # - pevna hodnota pouzita v teto operaci
                else (732 if kind == "total" else 366)
            )
            # - overi chybejici hodnotu
            if any(value is not None and value > bound for value in (low, high)):
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError("Limit exceeds the selected scope.")
        # - overi chybejici hodnotu
        if self.scope == "week" and self.max_hours is not None and self.max_hours > 168:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("A week has at most 168 hours.")
        # - overi pozadovanou delku odpocinku
        if self.rest_enabled is True and (
            # - pevna hodnota pouzita v teto operaci
            self.rest_hours is None or self.rest_hours < 12
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Enabled rest needs at least 12 hours.")
        # - vrati overenou instanci modelu
        return self


# === Class: CoverageProfileInput ===
# urcuje typy poli, ktera pydantic nacte a overi.
class CoverageProfileInput(RuleInput):
    # - pracovni den nebo vikend
    day_kind: Literal["weekdays", "weekends"]
    # - denni, nocni nebo oba typy
    shift_type: Literal["day", "night"]
    # - pozadovany celkovy pocet pracovniku
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    total: int = Field(ge=0, le=100)
    # - pozadovany pocet lekaru
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    doctors: int = Field(ge=0, le=100)
    # - pozadovany pocet sester
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    nurses: int = Field(ge=0, le=100)
    # - nazev pozadovane kvalifikace
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=150: nejvetsi delka textu nebo seznamu
    qualification: str | None = Field(default=None, max_length=150)
    # - pozadovany pocet kvalifikovanych lekaru
    # - nastaveni overovani pole pomoci pydantic
    # - default=0: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    qualification_count: int = Field(default=0, ge=0, le=100)

    # === Method: feasible_counts ===
    # overi, ze pocty profesi a kvalifikaci neprevysuji cele obsazeni.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def feasible_counts(self):
        # - nazev pozadovane kvalifikace
        self.qualification = (self.qualification or "").strip() or None
        # - pocty profesi nesmi prevysit celek
        if (
            # - total: celkovy pozadovany pocet pracovniku
            self.doctors + self.nurses > self.total
            # - total: celkovy pozadovany pocet pracovniku
            or self.qualification_count > self.total
            # - total: celkovy pozadovany pocet pracovniku
            or self.qualification_count + self.nurses > self.total
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Staffing minima cannot exceed the total staffing count.")
        # - nenulovy pocet vyzaduje kvalifikaci
        if self.qualification_count and not self.qualification:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        # - vrati overenou instanci modelu
        return self


# === Class: CooperationRuleInput ===
# urcuje typy poli, ktera pydantic nacte a overi.
class CooperationRuleInput(DatedRule):
    # - zakazana nebo pozadovana spoluprace
    relation_type: Literal["blocked", "required"]
    # false docasne vypne odpovidajici trvalou vazbu v tomto intervalu.
    # - zapnuti nebo docasne vypnuti pravidla
    enabled: bool = True
    # - identifikatory propojenych zamestnancu
    # - nastaveni overovani pole pomoci pydantic
    # - pattern='^[1-9][0-9]{0,9}$': pozadovany format textu
    colleague_ids: list[Annotated[str, Field(pattern=r"^[1-9][0-9]{0,9}$")]] = Field(
        # - min_length=1: nejmensi delka textu nebo seznamu
        # - max_length=1000: nejvetsi delka textu nebo seznamu
        min_length=1, max_length=1000
    )
    # - denni, nocni nebo oba typy
    shift_type: Literal["day", "night", "both"] = "both"
    # - cisla dnu, pondeli je prvni
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=6: nejvetsi povolena hodnota vcetne
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        # - default_factory: vytvori novou vychozi hodnotu
        # - min_length=1: nejmensi delka textu nebo seznamu
        # - max_length=7: nejvetsi delka textu nebo seznamu
        # - lambda: kratka nepojmenovana pomocna funkce
        default_factory=lambda: list(range(7)), min_length=1, max_length=7
    )

    # === Method: distinct_values ===
    # overi jedinecnost kolegu, dny tydne a casove omezene vypnuti vazeb.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def distinct_values(self):
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if len(set(self.colleague_ids)) != len(self.colleague_ids) or any(
            # - int(): prevede hodnotu na cele cislo
            int(v) > 2147483647 for v in self.colleague_ids
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Use distinct valid employee IDs.")
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if len(set(self.weekdays)) != len(self.weekdays):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Weekdays must not repeat.")
        # - overi platnost intervalu dat
        if not self.enabled and not self.from_date:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("A suspended relation needs a bounded date interval.")
        # - vrati overenou instanci modelu
        return self
