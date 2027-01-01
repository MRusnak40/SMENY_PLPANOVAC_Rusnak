"""overene vstupy api a tvary odpovedi odpovidajici http adapteru reactu."""
# - typy: str znamena text; int cele cislo
# - typy: bool znamena true/false; float desetinne cislo
# - none: zadna hodnota nebyla dodana
# - list[t]: seznam obsahujici hodnoty typu t
# - t | none: typ pripoustejici chybejici hodnotu
# - field: pravidla vstupu a vychozi hodnoty
# - literal: prijme pouze uvedene hodnoty
# - validatory: pydantic je spousti automaticky

# - delka mesice a kalendarni funkce
from calendar import monthrange
# - datumy, casove udaje a delky
from datetime import date
# - typove napovedy a metadata validace
from typing import Annotated, Literal

# - pomocne funkce validace a schemat
from pydantic import (
    # - zaklad typovanych schemat pydantic
    BaseModel,
    # - validace po zakladnim prevodu hodnoty
    AfterValidator,
    # - nastaveni chovani schematu pydantic
    ConfigDict,
    # - overovany typ emailove adresy
    EmailStr,
    # - nastaveni omezeni a vychozich hodnot pole
    Field,
    # - text skryty pri beznem vypisu
    SecretStr,
    # - omezeni formatu nebo delky textu
    StringConstraints,
    # - dekorator kontroly vybranych poli
    field_validator,
    # - dekorator kontroly souvisejicich poli modelu
    model_validator,
)
# - pomocne funkce validace a schemat
from pydantic.alias_generators import to_camel
# - sdilena schemata pravidel planovani
from planning_schemas import (
    # - vstupni schema pravidla spoluprace
    CooperationRuleInput,
    # - vstupni schema obsazeni smeny
    CoverageProfileInput,
    # - spolecne schema hranic platnosti pravidla
    DatedRule,
    # - vstupni schema pracovnich limitu
    LimitRuleInput,
)


# === metoda: valid_identifier ===
# odmitne identifikatory nad celochiselnym limitem databaze.
# vstup value: hodnota pole dodana pydantic
# vraci: textova hodnota
def valid_identifier(value: str) -> str:
    # - odmitne identifikator mimo rozsah databaze
    # - int(): prevede hodnotu na cele cislo
    if int(value) > 2147483647:
        # - odmitne hodnoty porusujici pravidlo
        raise ValueError("ID exceeds the database integer range.")
    # - vrati pripraveny vysledek
    return value


# - textovy identifikator s celochiselnymi mezemi
Identifier = Annotated[
    # - typ textove hodnoty
    str,
    # - overi text proti zadanemu vzoru
    # - pattern='^[1-9][0-9]{0,9}$': pozadovany format textu
    StringConstraints(pattern=r"^[1-9][0-9]{0,9}$"),
    # - po prevodu textu overi rozsah identifikatoru
    AfterValidator(valid_identifier),
]
# - pozadovany textovy format rok-mesic
# - overi text proti zadanemu vzoru
# - pattern='^[0-9]{4}-(0[1-9]|1[0-2])$': pozadovany format textu
Month = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]
# - povolene hodnoty lekar nebo sestra
ProfessionType = Literal["doctor", "nurse"]
# - povolene nazvy pozadavku ve frontendu
RequestType = Literal[
    # - textova hodnota zapsana primo v kodu
    "Dovolená",
    # - textova hodnota zapsana primo v kodu
    "Dostupnost",
    # - textova hodnota zapsana primo v kodu
    "Nedostupnost",
    # - textova hodnota zapsana primo v kodu
    "Preference denní",
    # - textova hodnota zapsana primo v kodu
    "Preference noční",
    # - textova hodnota zapsana primo v kodu
    "Preferovaná spolupráce",
]
# - povolene stavy pozadavku zamestnance
RequestStatus = Literal["draft", "pending", "recorded", "approved", "rejected"]


# === trida: ApiModel ===
# urcuje typy poli, ktera pydantic nacte a overi.
class ApiModel(BaseModel):
    # - nastaveni nacitani a nazvu poli pydantic
    model_config = ConfigDict(
        # - alias_generator: vytvori nazvy poli pro vnejsi rozhrani
        # - populate_by_name=true: prijme take interni nazvy poli pythonu
        # - extra='forbid': zpusob zpracovani neznamych vstupnich poli
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


# === trida: ApiResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class ApiResponse(ApiModel):
    # - nastaveni nacitani a nazvu poli pydantic
    model_config = ConfigDict(
        # - alias_generator: vytvori nazvy poli pro vnejsi rozhrani
        # - populate_by_name=true: prijme take interni nazvy poli pythonu
        # - extra='ignore': zpusob zpracovani neznamych vstupnich poli
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )


# === trida: LoginAccountResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LoginAccountResponse(ApiResponse):
    # - identifikator zaznamu
    id: str
    # - zobrazovane jmeno
    name: str
    # - emailova adresa uctu
    email: str
    # - role urcujici opravneni uctu
    role: Literal["admin", "staff"]
    # - priznak aktivniho uctu
    active: bool
    # - odeslane heslo k uctu
    password: str | None = None


# === trida: LoginAccountsResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LoginAccountsResponse(ApiResponse):
    # - zapnuti nebo docasne vypnuti pravidla
    enabled: bool
    # - seznam uctu pro vyvojovy vyber
    accounts: list[LoginAccountResponse]


# === trida: LoginRequest ===
# urcuje typy poli, ktera pydantic nacte a overi.
class LoginRequest(ApiModel):
    # - emailova adresa uctu
    email: EmailStr
    # - odeslane heslo k uctu
    # - nastaveni overovani pole pomoci pydantic
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=1024: nejvetsi delka textu nebo seznamu
    password: SecretStr = Field(min_length=1, max_length=1024)


# === trida: UserResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class UserResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - zobrazovane jmeno
    name: str
    # - emailova adresa uctu
    email: EmailStr
    # - role urcujici opravneni uctu
    role: Literal["admin", "staff"]
    # - zobrazovany nazev profese
    profession: str
    # - kategorie lekar nebo sestra
    profession_type: ProfessionType | None = None
    # - nazvy kvalifikaci zamestnance
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    qualifications: list[str] = Field(default_factory=list)


# === trida: PublicEmployeeResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class PublicEmployeeResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - zobrazovane jmeno
    name: str
    # - zobrazovany nazev profese
    profession: str = ""
    # - kategorie lekar nebo sestra
    profession_type: ProfessionType | None = None
    # - nazvy kvalifikaci zamestnance
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    qualifications: list[str] = Field(default_factory=list)
    # - priznak aktivniho uctu
    active: bool


# === trida: EmployeeResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class EmployeeResponse(PublicEmployeeResponse):
    profession: str
    profession_type: ProfessionType
    # - emailova adresa uctu
    email: EmailStr
    # - role urcujici opravneni uctu
    role: Literal["staff"] = "staff"
    # - identifikatory zakazanych kolegu
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    blocked_ids: list[Identifier] = Field(default_factory=list)
    # - alternativni pozadovani kolegove
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    required_ids: list[Identifier] = Field(default_factory=list)
    # - nejmensi tydenni pocet smen
    min_shifts: int | None = None
    # - nejvetsi tydenni pocet smen
    max_shifts: int | None = None
    # - nejvetsi pocet pracovnich hodin
    max_hours: float | None = None
    # - pokrocila pravidla pracovnich limitu
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    limit_rules: list[LimitRuleInput] = Field(default_factory=list)
    # - pokrocila pravidla vztahu s kolegy
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    cooperation_rules: list[CooperationRuleInput] = Field(default_factory=list)


# === trida: EmployeeCreate ===
# urcuje typy poli, ktera pydantic nacte a overi.
class EmployeeCreate(ApiModel):
    # - zobrazovane jmeno
    # - nastaveni overovani pole pomoci pydantic
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=150: nejvetsi delka textu nebo seznamu
    name: str = Field(min_length=1, max_length=150)
    # - emailova adresa uctu
    email: EmailStr
    # - odeslane heslo k uctu
    # - nastaveni overovani pole pomoci pydantic
    # - min_length=8: nejmensi delka textu nebo seznamu
    # - max_length=1024: nejvetsi delka textu nebo seznamu
    password: SecretStr = Field(min_length=8, max_length=1024)
    # - role urcujici opravneni uctu
    role: Literal["staff"] = "staff"
    # - zobrazovany nazev profese
    # - nastaveni overovani pole pomoci pydantic
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=100: nejvetsi delka textu nebo seznamu
    profession: str = Field(min_length=1, max_length=100)
    # - kategorie lekar nebo sestra
    profession_type: ProfessionType
    # - nazvy kvalifikaci zamestnance
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    # - max_length=200: nejvetsi delka textu nebo seznamu
    qualifications: list[str] = Field(default_factory=list, max_length=200)
    # - priznak aktivniho uctu
    active: bool = True
    # - identifikatory zakazanych kolegu
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    blocked_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    # - alternativni pozadovani kolegove
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    required_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    # - nejmensi tydenni pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=7: nejvetsi povolena hodnota vcetne
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    # - nejvetsi tydenni pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=7: nejvetsi povolena hodnota vcetne
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=168: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    # - pokrocila pravidla pracovnich limitu
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    # - max_length=200: nejvetsi delka textu nebo seznamu
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)
    # - pokrocila pravidla vztahu s kolegy
    # - nastaveni overovani pole pomoci pydantic
    cooperation_rules: list[CooperationRuleInput] = Field(
        # - default_factory: vytvori novou vychozi hodnotu
        # - max_length=200: nejvetsi delka textu nebo seznamu
        default_factory=list, max_length=200
    )

    # === metoda: strip_nonempty ===
    # odstrani okrajni mezery a odmitne prazdnou povinnou hodnotu.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # vraci: textova hodnota
    # - pydantic overuje tato pojmenovana pole
    @field_validator("name", "profession")
    # - python doda tridu cls misto instance self
    @classmethod
    def strip_nonempty(cls, value: str) -> str:
        # - odmitne prazdny text a samotne mezery
        if not value.strip():
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Value must not be blank.")
        # - vrati vypocitanou hodnotu
        return value.strip()

    # === metoda: clean_qualifications ===
    # odstrani prazdne nazvy, zbytecne mezery a opakovane kvalifikace.
    # vstup cls: aktualni trida dodana pythonem
    # vstup values: hodnota pole dodana pydantic
    # vraci: seznam textovych hodnot
    # - pydantic overuje tato pojmenovana pole
    @field_validator("qualifications")
    # - python doda tridu cls misto instance self
    @classmethod
    def clean_qualifications(cls, values: list[str]) -> list[str]:
        # - jedinecne nazvy kvalifikaci bez okrajnich mezer
        cleaned = list(
            # - fromkeys(): odstrani duplicity a zachova poradi
            dict.fromkeys(value.strip() for value in values if value.strip())
        )
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        if any(len(value) > 150 for value in cleaned):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Qualification names must have at most 150 characters.")
        # - vrati pripraveny vysledek
        return cleaned

    # === metoda: valid_limits ===
    # overi vzajemny soulad minim, maxim a souvisejicich limitu.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_limits(self):
        # - overi soulad minima a maxima
        if (
            # - pevna hodnota pouzita v teto operaci
            self.min_shifts is not None
            # - pevna hodnota pouzita v teto operaci
            and self.max_shifts is not None
            # - min_shifts: osobni minimum smen za tyden
            and self.min_shifts > self.max_shifts
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - odmitne rozporna pravidla vztahu kolegu
        # - set(): vytvori mnozinu bez duplicit
        if set(self.blocked_ids) & set(self.required_ids):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("A colleague cannot be both blocked and required.")
        # - vrati overenou instanci modelu
        return self


# === trida: EmployeePatch ===
# urcuje typy poli, ktera pydantic nacte a overi.
class EmployeePatch(ApiModel):
    # - zobrazovane jmeno
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=150: nejvetsi delka textu nebo seznamu
    name: str | None = Field(default=None, min_length=1, max_length=150)
    # - emailova adresa uctu
    email: EmailStr | None = None
    # - odeslane heslo k uctu
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - min_length=8: nejmensi delka textu nebo seznamu
    # - max_length=1024: nejvetsi delka textu nebo seznamu
    password: SecretStr | None = Field(default=None, min_length=8, max_length=1024)
    # - role urcujici opravneni uctu
    role: Literal["staff"] | None = None
    # - zobrazovany nazev profese
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=100: nejvetsi delka textu nebo seznamu
    profession: str | None = Field(default=None, min_length=1, max_length=100)
    # - kategorie lekar nebo sestra
    profession_type: ProfessionType | None = None
    # - nazvy kvalifikaci zamestnance
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=200: nejvetsi delka textu nebo seznamu
    qualifications: list[str] | None = Field(default=None, max_length=200)
    # - priznak aktivniho uctu
    active: bool | None = None
    # - identifikatory zakazanych kolegu
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    blocked_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    # - alternativni pozadovani kolegove
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    required_ids: list[Identifier] | None = Field(default=None, max_length=1000)
    # - nejmensi tydenni pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=7: nejvetsi povolena hodnota vcetne
    min_shifts: int | None = Field(default=None, ge=0, le=7)
    # - nejvetsi tydenni pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=7: nejvetsi povolena hodnota vcetne
    max_shifts: int | None = Field(default=None, ge=0, le=7)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=168: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    max_hours: float | None = Field(default=None, ge=0, le=168, allow_inf_nan=False)
    # - pokrocila pravidla pracovnich limitu
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=200: nejvetsi delka textu nebo seznamu
    limit_rules: list[LimitRuleInput] | None = Field(default=None, max_length=200)
    # - pokrocila pravidla vztahu s kolegy
    # - nastaveni overovani pole pomoci pydantic
    cooperation_rules: list[CooperationRuleInput] | None = Field(
        # - default=none: hodnota pri vynechani pole
        # - max_length=200: nejvetsi delka textu nebo seznamu
        default=None, max_length=200
    )

    # === metoda: empty_password ===
    # prazdne heslo povazuje za ponechani soucasneho hesla.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    # - mode='before': spusti se pred nactenim pole
    @field_validator("password", mode="before")
    # - python doda tridu cls misto instance self
    @classmethod
    def empty_password(cls, value):
        # - vrati vypocitanou hodnotu
        return None if value == "" else value

    # === metoda: strip_nonempty ===
    # odstrani okrajni mezery a odmitne prazdnou povinnou hodnotu.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    @field_validator("name", "profession")
    # - python doda tridu cls misto instance self
    @classmethod
    def strip_nonempty(cls, value):
        # - vrati vypocitanou hodnotu
        return EmployeeCreate.strip_nonempty(value) if value is not None else value

    # === metoda: clean_qualifications ===
    # odstrani prazdne nazvy, zbytecne mezery a opakovane kvalifikace.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    @field_validator("qualifications")
    # - python doda tridu cls misto instance self
    @classmethod
    def clean_qualifications(cls, value):
        # - vrati vypocitanou hodnotu
        return (
            # - pevna hodnota pouzita v teto operaci
            EmployeeCreate.clean_qualifications(value) if value is not None else value
        )

    # === metoda: valid_changes ===
    # overi dodana pole aktualizace a odmitne rozpory.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_changes(self):
        # - projde jednotlive polozky nebo podminky
        for name in self.model_fields_set - {
            # - textova hodnota zapsana primo v kodu
            "password",
            # - textova hodnota zapsana primo v kodu
            "min_shifts",
            # - textova hodnota zapsana primo v kodu
            "max_shifts",
            # - textova hodnota zapsana primo v kodu
            "max_hours",
        }:
            # - overi chybejici hodnotu
            # - getattr(): nacte atribut podle jeho nazvu
            if getattr(self, name) is None:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError(f"{name} cannot be null.")
        # - overi soulad minima a maxima
        if (
            # - pevna hodnota pouzita v teto operaci
            self.min_shifts is not None
            # - pevna hodnota pouzita v teto operaci
            and self.max_shifts is not None
            # - min_shifts: osobni minimum smen za tyden
            and self.min_shifts > self.max_shifts
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - odmitne rozporna pravidla vztahu kolegu
        # - set(): vytvori mnozinu bez duplicit
        if set(self.blocked_ids or []) & set(self.required_ids or []):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("A colleague cannot be both blocked and required.")
        # - vrati overenou instanci modelu
        return self


# === trida: RequestCreate ===
# urcuje typy poli, ktera pydantic nacte a overi.
class RequestCreate(ApiModel):
    # - identifikator uctu zamestnance
    employee_id: Identifier | None = None
    # - nazev pozadavku z frontendu
    # - nastaveni overovani pole pomoci pydantic
    # - alias='type': vnejsi nazev v json nebo hlavicce
    request_type: RequestType = Field(alias="type")
    # - prvni datum intervalu vcetne
    # - nastaveni overovani pole pomoci pydantic
    # - alias='from': vnejsi nazev v json nebo hlavicce
    from_date: date = Field(alias="from")
    # - posledni datum intervalu vcetne
    # - nastaveni overovani pole pomoci pydantic
    # - alias='to': vnejsi nazev v json nebo hlavicce
    to_date: date = Field(alias="to")
    # - denni, nocni nebo oba typy
    shift_type: Literal["day", "night", "both"] = "both"
    # - aktualni stav zaznamu
    status: RequestStatus = "draft"
    # - identifikator propojeneho zamestnance
    colleague_id: Identifier | None = None
    # - opakuje pozadavek podle dne tydne
    recurring: bool = False
    # - opakovane dny, pondeli je nula
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=6: nejvetsi povolena hodnota vcetne
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        # - default_factory: vytvori novou vychozi hodnotu
        # - max_length=7: nejvetsi delka textu nebo seznamu
        default_factory=list, max_length=7
    )

    # === metoda: empty_colleague ===
    # prevede prazdny identifikator kolegy na none.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    # - mode='before': spusti se pred nactenim pole
    @field_validator("colleague_id", mode="before")
    # - python doda tridu cls misto instance self
    @classmethod
    def empty_colleague(cls, value):
        # - vrati vypocitanou hodnotu
        return None if value == "" else value

    # === metoda: valid_request ===
    # overi data pozadavku, kolegy a nastaveni opakovanych dnu.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_request(self):
        # - overi platnost intervalu dat
        if self.from_date > self.to_date:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Start date cannot be after end date.")
        # - uplatni validaci pozadavku na kolegu
        if self.request_type == "Preferovaná spolupráce":
            # - overi vybraneho kolegu a vlastnictvi
            if self.colleague_id is None or self.colleague_id == self.employee_id:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError("Select another employee as the colleague.")
        # - jinak se provede tato nahradni vetev
        else:
            # - identifikator propojeneho zamestnance
            self.colleague_id = None
        # - overi dny opakovaneho pozadavku
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if len(set(self.recurring_days)) != len(self.recurring_days):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Weekdays must not repeat.")
        # - overi dny opakovaneho pozadavku
        if self.recurring and not self.recurring_days:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Recurring requests need at least one weekday.")
        # - overi dny opakovaneho pozadavku
        if not self.recurring:
            # - opakovane dny, pondeli je nula
            self.recurring_days = []
        # - vrati overenou instanci modelu
        return self


# === trida: RequestPatch ===
# urcuje typy poli, ktera pydantic nacte a overi.
class RequestPatch(ApiModel):
    # - identifikator uctu zamestnance
    employee_id: Identifier | None = None
    # - nazev pozadavku z frontendu
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - alias='type': vnejsi nazev v json nebo hlavicce
    request_type: RequestType | None = Field(default=None, alias="type")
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
    # - denni, nocni nebo oba typy
    shift_type: Literal["day", "night", "both"] | None = None
    # - aktualni stav zaznamu
    status: RequestStatus | None = None
    # - identifikator propojeneho zamestnance
    colleague_id: Identifier | None = None
    # - opakuje pozadavek podle dne tydne
    recurring: bool | None = None
    # - opakovane dny, pondeli je nula
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=6: nejvetsi povolena hodnota vcetne
    recurring_days: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(
        # - default=none: hodnota pri vynechani pole
        # - max_length=7: nejvetsi delka textu nebo seznamu
        default=None, max_length=7
    )

    # === metoda: empty_colleague ===
    # prevede prazdny identifikator kolegy na none.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    # - mode='before': spusti se pred nactenim pole
    @field_validator("colleague_id", mode="before")
    # - python doda tridu cls misto instance self
    @classmethod
    def empty_colleague(cls, value):
        # - vrati vypocitanou hodnotu
        return None if value == "" else value

    # === metoda: valid_changes ===
    # overi dodana pole aktualizace a odmitne rozpory.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_changes(self):
        # - projde jednotlive polozky nebo podminky
        for name in self.model_fields_set - {"colleague_id"}:
            # - overi chybejici hodnotu
            # - getattr(): nacte atribut podle jeho nazvu
            if getattr(self, name) is None:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError(f"{name} cannot be null.")
        # - overi platnost intervalu dat
        if (
            # - pevna hodnota pouzita v teto operaci
            self.from_date is not None
            # - pevna hodnota pouzita v teto operaci
            and self.to_date is not None
            # - to_date: konec intervalu vcetne
            and self.from_date > self.to_date
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Start date cannot be after end date.")
        # - overi dny opakovaneho pozadavku
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if self.recurring_days is not None and len(set(self.recurring_days)) != len(
            # - recurring_days: cisla opakovanych dnu od pondeli
            self.recurring_days
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Weekdays must not repeat.")
        # - overi dny opakovaneho pozadavku
        if self.recurring is True and self.recurring_days == []:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Recurring requests need at least one weekday.")
        # - vrati overenou instanci modelu
        return self


# === trida: RequestDecision ===
# urcuje typy poli, ktera pydantic nacte a overi.
class RequestDecision(ApiModel):
    # - aktualni stav zaznamu
    status: Literal["approved", "rejected"]


# === trida: RequestResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class RequestResponse(RequestCreate, ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - identifikator uctu zamestnance
    employee_id: Identifier


# === trida: SettingsPayload ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SettingsPayload(ApiModel):
    # - pozadovany pocet lidi v denni smene
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    day_total: int = Field(ge=0, le=100)
    # - pozadovany pocet lidi v nocni smene
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    night_total: int = Field(ge=0, le=100)
    # - pozadovany pocet lekaru pres den
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    day_doctors: int = Field(ge=0, le=100)
    # - pozadovany pocet lekaru v noci
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    night_doctors: int = Field(ge=0, le=100)
    # - pozadovany pocet sester pres den
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    day_nurses: int = Field(ge=0, le=100)
    # - pozadovany pocet sester v noci
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    night_nurses: int = Field(ge=0, le=100)
    # - pocet dnu pred zacatkem planovani
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=60: nejvetsi povolena hodnota vcetne
    cutoff_days: int = Field(ge=0, le=60)
    # - spolecna kategorie dne pro obsazeni
    coverage: Literal["weekdays", "weekends"]
    # - limity za tyden nebo obdobi
    limit_scope: Literal["week", "period"]
    # - nejmensi pocet dennich smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    min_day: int = Field(ge=0, le=31)
    # - nejvetsi pocet dennich smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    max_day: int = Field(ge=0, le=31)
    # - nejmensi pocet nocnich smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    min_night: int = Field(ge=0, le=31)
    # - nejvetsi pocet nocnich smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    max_night: int = Field(ge=0, le=31)
    # - nejmensi celkovy pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=62: nejvetsi povolena hodnota vcetne
    min_total: int = Field(ge=0, le=62)
    # - nejvetsi celkovy pocet smen
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=62: nejvetsi povolena hodnota vcetne
    max_total: int = Field(ge=0, le=62)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=744: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    max_hours: float = Field(ge=0, le=744, allow_inf_nan=False)
    # - nejvetsi pocet dennich smen za sebou
    # - nastaveni overovani pole pomoci pydantic
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    max_consecutive_days: int = Field(ge=1, le=31)
    # - nejvetsi pocet nocnich smen za sebou
    # - nastaveni overovani pole pomoci pydantic
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=31: nejvetsi povolena hodnota vcetne
    max_consecutive_nights: int = Field(ge=1, le=31)
    # - zapne pravidlo minimalniho odpocinku
    rest_enabled: bool
    # - minimalni odpocinek v hodinach
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=72: nejvetsi povolena hodnota vcetne
    # - allow_inf_nan=false: odmitne nekonecno a neplatne cislo nan
    rest_hours: float = Field(ge=0, le=72, allow_inf_nan=False)
    # - zakaze dve smeny v jednom dni
    no_double: bool
    # - zakaze denni smenu po nocni
    no_day_after_night: bool
    # - nazev pozadovane kvalifikace
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - max_length=150: nejvetsi delka textu nebo seznamu
    qualification: str | None = Field(default=None, max_length=150)
    # - pozadovany pocet kvalifikovanych lekaru pres den
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    qualification_day: int = Field(ge=0, le=100)
    # - pozadovany pocet kvalifikovanych lekaru v noci
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    qualification_night: int = Field(ge=0, le=100)
    # - ctyri kombinace profilu obsazeni
    # - nastaveni overovani pole pomoci pydantic
    coverage_profiles: list[CoverageProfileInput] = Field(
        # - default_factory: vytvori novou vychozi hodnotu
        # - max_length=4: nejvetsi delka textu nebo seznamu
        default_factory=list, max_length=4
    )
    # - pokrocila pravidla pracovnich limitu
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    # - max_length=200: nejvetsi delka textu nebo seznamu
    limit_rules: list[LimitRuleInput] = Field(default_factory=list, max_length=200)

    # === metoda: valid_settings ===
    # overi profily obsazeni, limity smen, odpocinek a kvalifikace.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def valid_settings(self):
        # - overi vsechny ctyri kombinace obsazeni
        if self.coverage_profiles:
            # - klice vyzadovane pro validaci
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            keys = {(p.day_kind, p.shift_type) for p in self.coverage_profiles}
            # - vyzaduje ctyri ruzne kombinace obsazeni
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            if keys != {
                # - textova hodnota zapsana primo v kodu
                (d, s) for d in ("weekdays", "weekends") for s in ("day", "night")
            }:
                # - odmitne hodnoty porusujici pravidlo
                raise ValueError("Supply all four distinct staffing profiles.")
        # - overi soulad minima a maxima
        if (
            # - rozpozna denni minimum prevysujici maximum
            self.min_day > self.max_day
            # - pripadne staci splneni teto dalsi podminky
            or self.min_night > self.max_night
            # - pripadne staci splneni teto dalsi podminky
            or self.min_total > self.max_total
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Minimum shifts cannot exceed maximum shifts.")
        # - overi pozadovanou delku odpocinku
        if self.rest_enabled and self.rest_hours < 12:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Enabled rest must be at least 12 hours.")
        # - nazev pozadovane kvalifikace
        self.qualification = self.qualification.strip() if self.qualification else None
        # - nenulove obsazeni vyzaduje kvalifikaci
        if not self.qualification and (
            # - zjisti, zda nektera smena vyzaduje kvalifikaci
            self.qualification_day or self.qualification_night
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Choose a qualification for nonzero qualification counts.")
        # - vrati overenou instanci modelu
        return self


# === trida: PlanningInput ===
# urcuje typy poli, ktera pydantic nacte a overi.
class PlanningInput(DatedRule):
    # - klic planovaneho mesice
    month: Month

    # === metoda: planning_range ===
    # doplni chybejici data mesice a overi planovany interval.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def planning_range(self):
        # - pocatecni datum nebo pozice v souboru
        start = date.fromisoformat(self.month + "-01")
        # - overi platnost intervalu dat
        if self.from_date is None:
            # - prvni datum intervalu vcetne
            self.from_date = start
            # - posledni datum intervalu vcetne
            self.to_date = start.replace(day=monthrange(start.year, start.month)[1])
        # - overi platnost intervalu dat
        if self.from_date.strftime("%Y-%m") != self.month:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("The month must match the period start.")
        # - overi platnost intervalu dat
        if (self.to_date - self.from_date).days >= 366:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Planning periods may contain at most 366 days.")
        # - vrati overenou instanci modelu
        return self


# === trida: GenerationStart ===
# urcuje typy poli, ktera pydantic nacte a overi.
class GenerationStart(PlanningInput):
    # - klic planovaneho mesice
    month: Month
    # - pozadovany pocet pracovnich procesu
    # - nastaveni overovani pole pomoci pydantic
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=32: nejvetsi povolena hodnota vcetne
    processes: int | None = Field(default=None, ge=1, le=32)
    # - rezim zpracovani nebo generovani
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    # - nejvyssi pozadovany pocet reseni
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=100: nejvetsi povolena hodnota vcetne
    limit: int | None = Field(default=None, ge=1, le=100)
    # - casovy limit generovani
    # - nastaveni overovani pole pomoci pydantic
    # - default=none: hodnota pri vynechani pole
    # - ge=1: nejmensi povolena hodnota vcetne
    # - le=3600: nejvetsi povolena hodnota vcetne
    timeout: int | None = Field(default=None, ge=1, le=3600)

    # === metoda: real_month ===
    # overi existenci zadaneho roku a mesice.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    @field_validator("month")
    # - python doda tridu cls misto instance self
    @classmethod
    def real_month(cls, value):
        # - overi existenci mesice pridanim prvniho dne
        date.fromisoformat(value + "-01")
        # - vrati pripraveny vysledek
        return value

    # === metoda: mode_configuration ===
    # vyzaduje limit zvoleneho rezimu a vymaze nepouzite volby.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def mode_configuration(self):
        # - overi zvoleny zpusob zastaveni generovani
        if self.mode == "LIMIT" and self.limit is None:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("LIMIT mode requires limit.")
        # - overi zvoleny zpusob zastaveni generovani
        if self.mode == "TIMEOUT" and self.timeout is None:
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("TIMEOUT mode requires timeout.")
        # - overi zvoleny zpusob zastaveni generovani
        if self.mode != "LIMIT":
            # - nejvyssi pozadovany pocet reseni
            self.limit = None
        # - overi zvoleny zpusob zastaveni generovani
        if self.mode != "TIMEOUT":
            # - casovy limit generovani
            self.timeout = None
        # - vrati overenou instanci modelu
        return self


# === trida: GenerationControl ===
# urcuje typy poli, ktera pydantic nacte a overi.
class GenerationControl(ApiModel):
    # - pozadovana ridici akce nebo akce vymeny
    action: Literal["pause", "resume", "stop"]


# === trida: ShiftUpdate ===
# urcuje typy poli, ktera pydantic nacte a overi.
class ShiftUpdate(ApiModel):
    # - identifikatory prirazenych zamestnancu
    # - nastaveni overovani pole pomoci pydantic
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    employee_ids: list[Identifier] = Field(max_length=1000)

    # === metoda: unique_employees ===
    # odmitne opakovany identifikator zamestnance v jedne smene.
    # vstup cls: aktualni trida dodana pythonem
    # vstup value: hodnota pole dodana pydantic
    # - pydantic overuje tato pojmenovana pole
    @field_validator("employee_ids")
    # - python doda tridu cls misto instance self
    @classmethod
    def unique_employees(cls, value):
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if len(value) != len(set(value)):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Employee IDs must not repeat.")
        # - vrati pripraveny vysledek
        return value


# === trida: SwapSelection ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SwapSelection(ApiModel):
    # - identifikator uctu zamestnance
    employee_id: Identifier
    # - identifikator souvisejici smeny
    shift_id: Identifier


# === trida: SwapCreate ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SwapCreate(ApiModel):
    # - identifikator nabizene smeny odesilatele
    offered_shift_id: Identifier
    # - dvojice prijemcu a cilovych smen
    # - nastaveni overovani pole pomoci pydantic
    # - min_length=1: nejmensi delka textu nebo seznamu
    # - max_length=1000: nejvetsi delka textu nebo seznamu
    candidates: list[SwapSelection] = Field(min_length=1, max_length=1000)

    # === metoda: unique_candidates ===
    # odmitne opakovane prijemce a duplicitni vybery vymeny.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def unique_candidates(self):
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        ids = [candidate.employee_id for candidate in self.candidates]
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        # - set(): vytvori mnozinu bez duplicit
        if len(ids) != len(set(ids)):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Each recipient can appear only once.")
        # - odmitne vymenu za stejnou smenu
        if any(
            # - offered_shift_id: identifikator nabizene smeny
            candidate.shift_id == self.offered_shift_id for candidate in self.candidates
        ):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Offered and target shifts must differ.")
        # - vrati overenou instanci modelu
        return self


# === trida: SwapRespond ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SwapRespond(ApiModel):
    # - pozadovana ridici akce nebo akce vymeny
    action: Literal["accept", "reject", "cancel"]


# === trida: ShiftResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class ShiftResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - kalendarni datum smeny
    date: date
    # - povoleny typ denni nebo nocni
    type: Literal["day", "night"]
    # - identifikatory prirazenych zamestnancu
    employee_ids: list[Identifier]


# === trida: ScheduleResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class ScheduleResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - klic planovaneho mesice
    month: Month
    # - zobrazovane jmeno
    name: str
    # - aktualni stav zaznamu
    status: Literal["draft", "published"]
    # - seznam odpovedi s udaji smen
    shifts: list[ShiftResponse]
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


# === trida: SwapResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SwapResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - identifikator odesilatele nabidky vymeny
    sender_id: Identifier
    # - serazene identifikatory prijemcu
    recipient_ids: list[Identifier]
    # - identifikator nabizene smeny odesilatele
    offered_shift_id: Identifier
    # - odpovidajici identifikatory cilovych smen
    target_shift_ids: list[Identifier]
    # - nastaveni overovani pole pomoci pydantic
    # - default_factory: vytvori novou vychozi hodnotu
    declined_ids: list[Identifier] = Field(default_factory=list)
    # - aktualni stav zaznamu
    status: Literal["pending", "accepted", "rejected", "cancelled"]

    # === metoda: aligned_candidates ===
    # overi, ze kazdy prijemce ma prave jednu odpovidajici cilovou smenu.
    # vstup self: instance modelu sestavena pydantic
    # - pydantic overuje souvisejici pole modelu
    # - mode='after': spusti se po nacteni poli
    @model_validator(mode="after")
    def aligned_candidates(self):
        # - overi pocet, velikost nebo jedinecnost
        # - len(): spocita znaky nebo polozky
        if len(self.recipient_ids) != len(self.target_shift_ids):
            # - odmitne hodnoty porusujici pravidlo
            raise ValueError("Recipient and target arrays must stay aligned.")
        # - vrati overenou instanci modelu
        return self


# === trida: WorkerResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class WorkerResponse(ApiResponse):
    # - identifikator zaznamu
    id: str | int
    # - aktualni stav zaznamu
    status: str
    # - pocet ulozenych reseni
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    found: int = Field(ge=0)


# === trida: JobResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class JobResponse(ApiResponse):
    # - identifikator zaznamu
    id: Identifier
    # - klic planovaneho mesice
    month: Month
    # - rezim zpracovani nebo generovani
    mode: Literal["UNLIMITED", "LIMIT", "TIMEOUT"]
    # - pozadovany pocet pracovnich procesu
    processes: int
    # - aktualni stav zaznamu
    status: Literal["running", "paused", "completed", "stopped", "failed"]
    # - pocet ulozenych reseni
    # - nastaveni overovani pole pomoci pydantic
    # - ge=0: nejmensi povolena hodnota vcetne
    found: int = Field(ge=0)
    # - cilovy pocet reseni rezimu limit
    target: int | None
    # - ulozeny casovy limit v sekundach
    timeout: int | None = Field(default=None, ge=1, le=3600)
    # - u starsich vypoctu neni znamo
    process_selection: Literal["auto", "manual"] | None = None
    # - aktualne povolene rezervace hledani
    active_processes: int = Field(default=0, ge=0, le=32)
    # - vstupy se zmenily po spusteni generovani
    stale: bool
    # - volitelny duvod ukonceni vypoctu
    reason: str | None = None
    # - zaznamy prubehu pracovnich procesu
    workers: list[WorkerResponse]


# === trida: PlanningResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class PlanningResponse(ApiResponse):
    # - klic planovaneho mesice
    month: Month
    # - datum uzaverky pozadavku zamestnancu
    cutoff: date
    # - priznak prekrocene uzaverky pozadavku
    closed: bool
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


# === trida: WorkspaceResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class WorkspaceResponse(ApiResponse):
    # - odpovedi s udaji zamestnancu
    employees: list[EmployeeResponse | PublicEmployeeResponse]
    # - odpovedi s udaji rozpisu
    schedules: list[ScheduleResponse]
    # - planovaci pozadavky zamestnancu
    requests: list[RequestResponse]
    # - nabidky vymeny smen
    swaps: list[SwapResponse]
    # - sdilene nastaveni planovani
    settings: SettingsPayload | None
    # - aktualni uloha generovani
    job: JobResponse | None
    # - zvolene obdobi a uzaverka
    planning: PlanningResponse


# === trida: SwapCandidateResponse ===
# urcuje typy poli, ktera pydantic nacte a overi.
class SwapCandidateResponse(ApiResponse):
    # - nacteny nebo sestavovany zamestnanec
    employee: PublicEmployeeResponse
    # - odpoved s udaji jedne smeny
    shift: ShiftResponse
