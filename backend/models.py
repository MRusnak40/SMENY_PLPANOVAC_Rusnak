"""modely postgresql odpovidajici soucasnemu rozhrani frontendu.

prevod do odpovedi api meni ciselne identifikatory na text, full_name na name
a roli manager na admin. sluzby overuji opravneni, pravidla mezi tabulkami
a ulozeni cele vymeny zaroven. samotny import modulu tabulky nevytvari."""
# - typy: str znamena text; int cele cislo
# - typy: bool znamena true/false; float desetinne cislo
# - none: zadna hodnota nebyla dodana
# - list[t]: seznam obsahujici hodnoty typu t
# - t | none: typ pripoustejici chybejici hodnotu
# - mapped[t]: typ databazoveho pole sqlalchemy
# - foreignkey: odkaz na jiny zaznam
# - checkconstraint: pravidlo hodnot vynucene databazi

# - datumy, casove udaje a delky
from datetime import date, datetime
# - presne desetinne hodnoty
from decimal import Decimal
# - typove napovedy a metadata validace
from typing import Any

# - databazove modely, relace a dotazy
from sqlalchemy import (
    # - databazovy typ velkeho celeho cisla
    BigInteger,
    # - databazovy typ pravda nebo nepravda
    Boolean,
    # - kontrola podminky pri zapisu do databaze
    CheckConstraint,
    # - databazovy typ data a casu
    DateTime,
    # - odkaz na klic jine tabulky
    ForeignKey,
    # - index zrychlujici vyhledavani zaznamu
    Index,
    # - databazovy typ celeho cisla
    Integer,
    # - presny databazovy ciselny typ
    Numeric,
    # - databazovy typ textu
    String,
    # - databazovy typ dlouheho textu
    Text,
    # - omezeni zakazujici opakovane kombinace
    UniqueConstraint,
    # - volani funkci databazoveho serveru
    func,
    # - vylozene zapsany sql vyraz
    text,
)
# - databazove modely, relace a dotazy
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
# - databazove modely, relace a dotazy
from sqlalchemy.ext.mutable import MutableList
# - databazove modely, relace a dotazy
from sqlalchemy.orm import Mapped, mapped_column

# - pripojeni a relace projektove databaze
from database import Base


# === trida: User ===
# propojuje objekty pythonu s databazovou tabulkou users.
class User(Base):
    # - nazev databazove tabulky
    __tablename__ = "users"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)

    # - emailova adresa uctu
    # - nastaveni sloupce ulozeneho v databazi
    email: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(254),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - ulozeny otisk hesla
    # - nastaveni sloupce ulozeneho v databazi
    password_hash: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(255),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - cele jmeno uzivatele uctu
    # - nastaveni sloupce ulozeneho v databazi
    full_name: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(150),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - role urcujici opravneni uctu
    # - nastaveni sloupce ulozeneho v databazi
    role: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(20),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - server_default='staff': vychozi hodnota vytvorena databazi
        server_default="staff",
    )

    # - priznak aktivniho uctu
    # - nastaveni sloupce ulozeneho v databazi
    is_active: Mapped[bool] = mapped_column(
        # - databazovy typ pravda nebo nepravda
        Boolean,
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - server_default: vychozi hodnota vytvorena databazi
        server_default=text("true"),
    )

    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - server_default: vychozi hodnota vytvorena databazi
        server_default=func.now(),
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli jen zamestnance nebo vedouciho
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "role IN ('staff', 'manager')",
            # - name='ck_users_role': zobrazovane jmeno
            name="ck_users_role",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_users_email_lower",
            # - index porovnava email bez velikosti pismen
            func.lower(email),
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
        ),
    )


# === trida: Employee ===
# propojuje objekty pythonu s databazovou tabulkou employees.
class Employee(Base):
    # - nazev databazove tabulky
    __tablename__ = "employees"

    # - identifikator propojeneho uctu
    # - nastaveni sloupce ulozeneho v databazi
    user_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na users.id
        ForeignKey("users.id"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )

    # - zobrazovany nazev profese
    # - nastaveni sloupce ulozeneho v databazi
    profession: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(100),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - kategorie lekar nebo sestra
    # - nastaveni sloupce ulozeneho v databazi
    profession_type: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(10),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - nejmensi tydenni pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    min_shifts: Mapped[int | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        nullable=True,
    )

    # - nejvetsi tydenni pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    max_shifts: Mapped[int | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        nullable=True,
    )

    # - nejvetsi pocet pracovnich hodin
    # - nastaveni sloupce ulozeneho v databazi
    max_hours: Mapped[Decimal | None] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        Numeric(6, 2),
        # - nullable=true: povoli databazovou hodnotu null
        nullable=True,
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli jen lekare nebo sestru
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "profession_type IN ('doctor', 'nurse')",
            # - name='ck_employees_profession_type': zobrazovane jmeno
            name="ck_employees_profession_type",
        ),
        # - zakaze zaporne limity zamestnance
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "min_shifts >= 0 AND max_shifts >= 0 AND max_hours >= 0",
            # - name='ck_employees_nonnegative_limits': zobrazovane jmeno
            name="ck_employees_nonnegative_limits",
        ),
        # - minimum smen nesmi prevysit maximum
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "min_shifts <= max_shifts",
            # - name='ck_employees_shift_range': zobrazovane jmeno
            name="ck_employees_shift_range",
        ),
    )


# === trida: Qualification ===
# propojuje objekty pythonu s databazovou tabulkou qualifications.
class Qualification(Base):
    # - nazev databazove tabulky
    __tablename__ = "qualifications"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    id: Mapped[int] = mapped_column(
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )

    # - zobrazovane jmeno
    # - nastaveni sloupce ulozeneho v databazi
    name: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(150),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - unique=true: zakaze opakovane databazove hodnoty
        unique=True,
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje neprazdny nazev kvalifikace bez okrajnich mezer
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "length(btrim(name)) > 0",
            # - name='ck_qualifications_name_not_blank': zobrazovane jmeno
            name="ck_qualifications_name_not_blank",
        ),
    )


# === trida: EmployeeQualification ===
# propojuje objekty pythonu s databazovou tabulkou employee_qualifications.
class EmployeeQualification(Base):
    # - nazev databazove tabulky
    __tablename__ = "employee_qualifications"

    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        ForeignKey("employees.user_id"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )

    # - identifikator prirazene kvalifikace
    # - nastaveni sloupce ulozeneho v databazi
    qualification_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na qualifications.id
        ForeignKey("qualifications.id"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )


# === trida: EmployeeLink ===
# propojuje objekty pythonu s databazovou tabulkou employee_links.
class EmployeeLink(Base):
    """sluzby uplatnuji zakazy oboustranne a pozadovane vazby jako alespon jednoho z kolegu."""

    # - nazev databazove tabulky
    __tablename__ = "employee_links"

    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        ForeignKey("employees.user_id"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )

    # - identifikator propojeneho zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    colleague_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        ForeignKey("employees.user_id"),
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        primary_key=True,
    )

    # - zakazana nebo pozadovana spoluprace
    # - nastaveni sloupce ulozeneho v databazi
    relation_type: Mapped[str] = mapped_column(
        # - pevna hodnota pouzita v teto operaci
        String(8),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - zakaze vazbu zamestnance na sebe
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "employee_id <> colleague_id",
            # - name: zobrazovane jmeno
            name="ck_employee_links_distinct_employees",
        ),
        # - povoli jen zakazanou nebo pozadovanou vazbu
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "relation_type IN ('blocked', 'required')",
            # - name='ck_employee_links_relation_type': zobrazovane jmeno
            name="ck_employee_links_relation_type",
        ),
    )


# === trida: EmployeeRequest ===
# propojuje objekty pythonu s databazovou tabulkou requests.
class EmployeeRequest(Base):
    """jeden model pokryva vsech sest druhu pozadavku z frontendu.

        api upravuje nepouzitelna pole kolegy a dnu a odstranuje opakovane dny.
        cekajici, evidovane a schvalene pozadavky omezuji generovani;
        rozepsane a zamitnute pozadavky se neuplatnuji."""

    # - nazev databazove tabulky
    __tablename__ = "requests"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        ForeignKey("employees.user_id"),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - index=true: vytvori index pro vyhledavani
        index=True,
    )
    # - ulozeny druh pozadavku
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    # - prvni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    from_date: Mapped[date] = mapped_column(nullable=False)
    # - posledni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    to_date: Mapped[date] = mapped_column(nullable=False)
    # - denni, nocni nebo oba typy
    # - nastaveni sloupce ulozeneho v databazi
    shift_type: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='both': vychozi hodnota vytvorena databazi
        String(5), nullable=False, server_default="both"
    )
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='draft': vychozi hodnota vytvorena databazi
        String(8), nullable=False, server_default="draft"
    )
    # - identifikator propojeneho zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    colleague_id: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=true: povoli databazovou hodnotu null
        ForeignKey("employees.user_id"), nullable=True
    )
    # - opakuje pozadavek podle dne tydne
    # - nastaveni sloupce ulozeneho v databazi
    recurring: Mapped[bool] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        Boolean, nullable=False, server_default=text("false")
    )
    # pondeli ma cislo 0 a nedele 6, stejne jako dny opakovani v pozadavku.
    # - opakovane dny, pondeli je nula
    # - nastaveni sloupce ulozeneho v databazi
    recurring_days: Mapped[list[int]] = mapped_column(
        # - databazove pole vice hodnot
        MutableList.as_mutable(ARRAY(Integer)),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - default: hodnota pri vynechani pole
        default=list,
        # - server_default: vychozi hodnota vytvorena databazi
        server_default=text("'{}'::integer[]"),
    )
    # - identifikator posuzujiciho vedouciho
    # - nastaveni sloupce ulozeneho v databazi
    reviewed_by: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na users.id
        # - nullable=true: povoli databazovou hodnotu null
        ForeignKey("users.id"), nullable=True
    )
    # - cas posouzeni vedoucim
    # - nastaveni sloupce ulozeneho v databazi
    reviewed_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )
    # - cas odeslani rozepsaneho pozadavku
    # - nastaveni sloupce ulozeneho v databazi
    submitted_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # - cas posledni zmeny
    # - nastaveni sloupce ulozeneho v databazi
    updated_at: Mapped[datetime] = mapped_column(
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - server_default: vychozi hodnota vytvorena databazi
        server_default=func.now(),
        # - onupdate: hodnota vytvorena pri aktualizaci
        onupdate=func.now(),
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli pouze definovane druhy pozadavku
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "kind IN ('vacation', 'available', 'unavailable', "
            # - sql podminka kontrolovana databazi pri zapisu
            "'prefer_day', 'prefer_night', 'prefer_colleague')",
            # - name='ck_requests_kind': zobrazovane jmeno
            name="ck_requests_kind",
        ),
        # - zacatek intervalu nesmi byt po konci
        # - name='ck_requests_date_range': zobrazovane jmeno
        CheckConstraint("from_date <= to_date", name="ck_requests_date_range"),
        # - povoli denni, nocni nebo oba typy
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "shift_type IN ('day', 'night', 'both')",
            # - name='ck_requests_shift_type': zobrazovane jmeno
            name="ck_requests_shift_type",
        ),
        # - povoli jen definovane stavy pozadavku
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status IN ('draft', 'pending', 'recorded', 'approved', 'rejected')",
            # - name='ck_requests_status': zobrazovane jmeno
            name="ck_requests_status",
        ),
        # - kolegu vyzaduje jen pozadavek spoluprace
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(kind = 'prefer_colleague' AND colleague_id IS NOT NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(kind <> 'prefer_colleague' AND colleague_id IS NULL)",
            # - name='ck_requests_colleague_kind': zobrazovane jmeno
            name="ck_requests_colleague_kind",
        ),
        # - zakaze vyber sebe jako kolegy
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "colleague_id IS NULL OR colleague_id <> employee_id",
            # - name='ck_requests_distinct_colleague': zobrazovane jmeno
            name="ck_requests_distinct_colleague",
        ),
        # - povoli pouze cisla dnu 0 az 6
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "array_position(recurring_days, NULL) IS NULL AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "recurring_days <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::integer[]",
            # - name='ck_requests_weekday_values': zobrazovane jmeno
            name="ck_requests_weekday_values",
        ),
        # - sladi priznak opakovani s vybranymi dny
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(recurring AND cardinality(recurring_days) > 0) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(NOT recurring AND cardinality(recurring_days) = 0)",
            # - name='ck_requests_recurrence': zobrazovane jmeno
            name="ck_requests_recurrence",
        ),
    )


# === trida: Settings ===
# propojuje objekty pythonu s databazovou tabulkou settings.
class Settings(Base):
    """zakladni nastaveni; pokrocile obsazeni a limity se ukladaji v samostatnych modelech."""

    # - nazev databazove tabulky
    __tablename__ = "settings"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    id: Mapped[int] = mapped_column(
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        # - default=1: hodnota pri vynechani pole
        # - server_default='1': vychozi hodnota vytvorena databazi
        primary_key=True, autoincrement=False, default=1, server_default="1"
    )
    # - pozadovany pocet lidi v denni smene
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    day_total: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet lidi v nocni smene
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    night_total: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet lekaru pres den
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    day_doctors: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet lekaru v noci
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    night_doctors: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet sester pres den
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    day_nurses: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet sester v noci
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    night_nurses: Mapped[int] = mapped_column(nullable=False)
    # - pocet dnu pred zacatkem planovani
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    cutoff_days: Mapped[int] = mapped_column(nullable=False)
    # - spolecna kategorie dne pro obsazeni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    coverage: Mapped[str] = mapped_column(String(8), nullable=False)
    # - limity za tyden nebo obdobi
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    limit_scope: Mapped[str] = mapped_column(String(6), nullable=False)
    # - nejmensi pocet dennich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    min_day: Mapped[int] = mapped_column(nullable=False)
    # - nejvetsi pocet dennich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_day: Mapped[int] = mapped_column(nullable=False)
    # - nejmensi pocet nocnich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    min_night: Mapped[int] = mapped_column(nullable=False)
    # - nejvetsi pocet nocnich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_night: Mapped[int] = mapped_column(nullable=False)
    # - nejmensi celkovy pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    min_total: Mapped[int] = mapped_column(nullable=False)
    # - nejvetsi celkovy pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_total: Mapped[int] = mapped_column(nullable=False)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    # - nejvetsi pocet dennich smen za sebou
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_consecutive_days: Mapped[int] = mapped_column(nullable=False)
    # - nejvetsi pocet nocnich smen za sebou
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    max_consecutive_nights: Mapped[int] = mapped_column(nullable=False)
    # - zapne pravidlo minimalniho odpocinku
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    rest_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # - minimalni odpocinek v hodinach
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    rest_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    # - zakaze dve smeny v jednom dni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    no_double: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # - zakaze denni smenu po nocni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    no_day_after_night: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # - identifikator prirazene kvalifikace
    # - nastaveni sloupce ulozeneho v databazi
    qualification_id: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na qualifications.id
        # - nullable=true: povoli databazovou hodnotu null
        ForeignKey("qualifications.id"), nullable=True
    )
    # - pozadovany pocet kvalifikovanych lekaru pres den
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    qualification_day: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet kvalifikovanych lekaru v noci
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    qualification_night: Mapped[int] = mapped_column(nullable=False)
    # - cas posledni zmeny
    # - nastaveni sloupce ulozeneho v databazi
    updated_at: Mapped[datetime] = mapped_column(
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True),
        # - nullable=false: nepovoli databazovou hodnotu null
        nullable=False,
        # - server_default: vychozi hodnota vytvorena databazi
        server_default=func.now(),
        # - onupdate: hodnota vytvorena pri aktualizaci
        onupdate=func.now(),
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli pouze zaznam nastaveni s id 1
        # - name='ck_settings_singleton': zobrazovane jmeno
        CheckConstraint("id = 1", name="ck_settings_singleton"),
        # - povoli jen pracovni dny nebo vikendy
        CheckConstraint(
            # - name='ck_settings_coverage': zobrazovane jmeno
            "coverage IN ('weekdays', 'weekends')", name="ck_settings_coverage"
        ),
        # - povoli jen tyden nebo obdobi
        CheckConstraint(
            # - name='ck_settings_limit_scope': zobrazovane jmeno
            "limit_scope IN ('week', 'period')", name="ck_settings_limit_scope"
        ),
        # - udrzi pocty profesi v celkove kapacite
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "day_total BETWEEN 0 AND 100 AND night_total BETWEEN 0 AND 100 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "day_doctors BETWEEN 0 AND 100 AND night_doctors BETWEEN 0 AND 100 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "day_nurses BETWEEN 0 AND 100 AND night_nurses BETWEEN 0 AND 100",
            # - name='ck_settings_staffing_counts': zobrazovane jmeno
            name="ck_settings_staffing_counts",
        ),
        # - povoli uzaverku 0 az 60 dnu predem
        CheckConstraint(
            # - name='ck_settings_cutoff_days': zobrazovane jmeno
            "cutoff_days BETWEEN 0 AND 60", name="ck_settings_cutoff_days"
        ),
        # - vyzaduje omezene a serazene limity smen
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "min_day BETWEEN 0 AND 31 AND max_day BETWEEN min_day AND 31 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "min_night BETWEEN 0 AND 31 AND max_night BETWEEN min_night AND 31 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "min_total BETWEEN 0 AND 62 AND max_total BETWEEN min_total AND 62",
            # - name='ck_settings_shift_limits': zobrazovane jmeno
            name="ck_settings_shift_limits",
        ),
        # - povoli 0 az 744 pracovnich hodin
        CheckConstraint(
            # - name='ck_settings_max_hours': zobrazovane jmeno
            "max_hours BETWEEN 0 AND 744", name="ck_settings_max_hours"
        ),
        # - povoli 1 az 31 smen za sebou
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "max_consecutive_days BETWEEN 1 AND 31 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "max_consecutive_nights BETWEEN 1 AND 31",
            # - name='ck_settings_consecutive_limits': zobrazovane jmeno
            name="ck_settings_consecutive_limits",
        ),
        # - zapnuty odpocinek musi byt alespon 12 hodin
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "rest_hours BETWEEN 0 AND 72 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "(NOT rest_enabled OR rest_hours >= 12)",
            # - name='ck_settings_rest_hours': zobrazovane jmeno
            name="ck_settings_rest_hours",
        ),
        # - povoli 0 az 100 kvalifikovanych pracovniku
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "qualification_day BETWEEN 0 AND 100 AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "qualification_night BETWEEN 0 AND 100",
            # - name='ck_settings_qualification_counts': zobrazovane jmeno
            name="ck_settings_qualification_counts",
        ),
        # - nenulovy pocet vyzaduje zadanou kvalifikaci
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "qualification_id IS NOT NULL OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(qualification_day = 0 AND qualification_night = 0)",
            # - name='ck_settings_qualification_selection': zobrazovane jmeno
            name="ck_settings_qualification_selection",
        ),
    )


# === trida: PlanningPeriod ===
# propojuje objekty pythonu s databazovou tabulkou planning_periods.
class PlanningPeriod(Base):
    """api odvozuje uzavreni planovani z data uzaverky v casovem pasmu europe/prague.

        zmena poctu dnu pred uzaverkou neprepocitava existujici ulozene uzaverky."""

    # - nazev databazove tabulky
    __tablename__ = "planning_periods"

    # - klic planovaneho mesice
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    month: Mapped[date] = mapped_column(primary_key=True)
    # - datum uzaverky pozadavku zamestnancu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    cutoff_date: Mapped[date] = mapped_column(nullable=False)
    # - prvni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    # - posledni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    # - prave zvolene planovaci obdobi
    # - nastaveni sloupce ulozeneho v databazi
    is_selected: Mapped[bool] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        Boolean, nullable=False, server_default=text("false")
    )
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje souhlasici, serazena a omezena data
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(from_date IS NULL AND to_date IS NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date "
            # - sql podminka kontrolovana databazi pri zapisu
            "AND to_date - from_date < 366 AND date_trunc('month', from_date)::date = month)",
            # - name='ck_planning_periods_custom_range': zobrazovane jmeno
            name="ck_planning_periods_custom_range",
        ),
        # - mesic uklada jako jeho prvni den
        CheckConstraint(
            # - name='ck_planning_periods_month_start': zobrazovane jmeno
            "EXTRACT(DAY FROM month) = 1", name="ck_planning_periods_month_start"
        ),
        # - uzaverka musi byt pred zacatkem planovani
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "cutoff_date <= COALESCE(from_date, month)",
            # - name='ck_planning_periods_cutoff_date': zobrazovane jmeno
            name="ck_planning_periods_cutoff_date",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_planning_periods_selected",
            # - textova hodnota zapsana primo v kodu
            "is_selected",
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
            # - postgresql_where: podminka pro castecny index postgresql
            postgresql_where=text("is_selected"),
        ),
    )


# === trida: GenerationJob ===
# propojuje objekty pythonu s databazovou tabulkou generation_jobs.
class GenerationJob(Base):
    """uloha uchovava puvodni vstupy; pri jejich zmene ji sluzby oznaci jako zastaralou.

        pocet nalezenych reseni je souctem pocitadel procesu. cil je limit reseni
        v rezimu limit, jinak null. odvozene hodnoty nepotrebuji dalsi sloupec."""

    # - nazev databazove tabulky
    __tablename__ = "generation_jobs"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - propojeny planovany mesic
    # - nastaveni sloupce ulozeneho v databazi
    period_month: Mapped[date] = mapped_column(
        # - foreignkey: odkaz na planning_periods.month
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("planning_periods.month"), nullable=False, index=True
    )
    # - identifikator autora vypoctu
    # - nastaveni sloupce ulozeneho v databazi
    # - foreignkey: odkaz na users.id
    # - nullable=false: nepovoli databazovou hodnotu null
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    # - rezim zpracovani nebo generovani
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    # - pozadovany pocet pracovnich procesu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    processes: Mapped[int] = mapped_column(nullable=False)
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    solution_limit: Mapped[int | None] = mapped_column(nullable=True)
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    timeout_seconds: Mapped[int | None] = mapped_column(nullable=True)
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='running': vychozi hodnota vytvorena databazi
        String(10), nullable=False, server_default="running"
    )
    # - vstupy se zmenily po spusteni generovani
    # - nastaveni sloupce ulozeneho v databazi
    stale: Mapped[bool] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        Boolean, nullable=False, server_default=text("false")
    )
    # - ulozena vstupni data generovani
    # - nastaveni sloupce ulozeneho v databazi
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        JSONB(none_as_null=True), nullable=False
    )
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # - ulozeny cas behu v milisekundach
    # - nastaveni sloupce ulozeneho v databazi
    elapsed_ms: Mapped[int] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='0': vychozi hodnota vytvorena databazi
        BigInteger, nullable=False, server_default="0"
    )
    # - cas posledniho obnoveni behu
    # - nastaveni sloupce ulozeneho v databazi
    resumed_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )
    # - cas spusteni generovani
    # - nastaveni sloupce ulozeneho v databazi
    started_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # - cas dokonceni generovani
    # - nastaveni sloupce ulozeneho v databazi
    finished_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli rezim bez limitu, s poctem nebo s casem
        CheckConstraint(
            # - name='ck_generation_jobs_mode': zobrazovane jmeno
            "mode IN ('UNLIMITED', 'LIMIT', 'TIMEOUT')", name="ck_generation_jobs_mode"
        ),
        # - povoli 1 az 32 pracovnich procesu
        CheckConstraint(
            # - name='ck_generation_jobs_processes': zobrazovane jmeno
            "processes BETWEEN 1 AND 32", name="ck_generation_jobs_processes"
        ),
        # - vyzaduje volby odpovidajici rezimu generovani
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(mode = 'UNLIMITED' AND solution_limit IS NULL AND timeout_seconds IS NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(mode = 'LIMIT' AND solution_limit IS NOT NULL AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "solution_limit BETWEEN 1 AND 100 AND timeout_seconds IS NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(mode = 'TIMEOUT' AND timeout_seconds IS NOT NULL AND "
            # - sql podminka kontrolovana databazi pri zapisu
            "timeout_seconds BETWEEN 1 AND 3600 AND solution_limit IS NULL)",
            # - name: zobrazovane jmeno
            name="ck_generation_jobs_mode_configuration",
        ),
        # - povoli jen definovane stavy generovani
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status IN ('running', 'paused', 'completed', 'stopped', 'failed')",
            # - name='ck_generation_jobs_status': zobrazovane jmeno
            name="ck_generation_jobs_status",
        ),
        # - vyzaduje snimek vstupu jako objekt json
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "jsonb_typeof(input_snapshot) = 'object'",
            # - name='ck_generation_jobs_snapshot_object': zobrazovane jmeno
            name="ck_generation_jobs_snapshot_object",
        ),
        # - zakaze zaporny uplynuly cas behu
        # - name='ck_generation_jobs_elapsed': zobrazovane jmeno
        CheckConstraint("elapsed_ms >= 0", name="ck_generation_jobs_elapsed"),
        # - dokonceni nesmi predchazet spusteni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "finished_at IS NULL OR finished_at >= started_at",
            # - name='ck_generation_jobs_finish_time': zobrazovane jmeno
            name="ck_generation_jobs_finish_time",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_generation_jobs_active",
            # - textova hodnota zapsana primo v kodu
            text("(true)"),
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
            # - postgresql_where: podminka pro castecny index postgresql
            postgresql_where=text("status IN ('running', 'paused')"),
        ),
    )


# === trida: GenerationWorker ===
# propojuje objekty pythonu s databazovou tabulkou generation_workers.
class GenerationWorker(Base):
    # - nazev databazove tabulky
    __tablename__ = "generation_workers"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator nadrazeneho vypoctu
    # - nastaveni sloupce ulozeneho v databazi
    job_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na generation_jobs.id
        # - nullable=false: nepovoli databazovou hodnotu null
        ForeignKey("generation_jobs.id"), nullable=False
    )
    # - poradove cislo procesu ve vypoctu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    worker_no: Mapped[int] = mapped_column(nullable=False)
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='queued': vychozi hodnota vytvorena databazi
        String(12), nullable=False, server_default="queued"
    )
    # - pocet ulozenych reseni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    # - server_default='0': vychozi hodnota vytvorena databazi
    found: Mapped[int] = mapped_column(nullable=False, server_default="0")

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje jedinecnost kombinace sloupcu
        # - name='uq_generation_workers_job_number': zobrazovane jmeno
        UniqueConstraint("job_id", "worker_no", name="uq_generation_workers_job_number"),
        # - povoli jen cisla procesu 1 az 32
        CheckConstraint(
            # - name='ck_generation_workers_number': zobrazovane jmeno
            "worker_no BETWEEN 1 AND 32", name="ck_generation_workers_number"
        ),
        # - povoli jen definovane stavy procesu
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status IN ('queued', 'running', 'paused', 'completed', 'stopped', 'failed')",
            # - name='ck_generation_workers_status': zobrazovane jmeno
            name="ck_generation_workers_status",
        ),
        # - zakaze zaporny pocet ulozenych reseni
        # - name='ck_generation_workers_found': zobrazovane jmeno
        CheckConstraint("found >= 0", name="ck_generation_workers_found"),
    )


# === trida: Schedule ===
# propojuje objekty pythonu s databazovou tabulkou schedules.
class Schedule(Base):
    # - nazev databazove tabulky
    __tablename__ = "schedules"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - propojeny planovany mesic
    # - nastaveni sloupce ulozeneho v databazi
    period_month: Mapped[date] = mapped_column(
        # - foreignkey: odkaz na planning_periods.month
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("planning_periods.month"), nullable=False, index=True
    )
    # - identifikator nadrazeneho vypoctu
    # - nastaveni sloupce ulozeneho v databazi
    job_id: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na generation_jobs.id
        # - nullable=true: povoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("generation_jobs.id"), nullable=True, index=True
    )
    # - zobrazovane jmeno
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='draft': vychozi hodnota vytvorena databazi
        String(9), nullable=False, server_default="draft"
    )
    # - identifikator autora vypoctu
    # - nastaveni sloupce ulozeneho v databazi
    # - foreignkey: odkaz na users.id
    # - nullable=false: nepovoli databazovou hodnotu null
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    # - identifikator zverejnujiciho vedouciho
    # - nastaveni sloupce ulozeneho v databazi
    published_by: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na users.id
        # - nullable=true: povoli databazovou hodnotu null
        ForeignKey("users.id"), nullable=True
    )
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # - cas zverejneni rozpisu
    # - nastaveni sloupce ulozeneho v databazi
    published_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje neprazdny nazev rozpisu bez okrajnich mezer
        # - name='ck_schedules_name_not_blank': zobrazovane jmeno
        CheckConstraint("length(btrim(name)) > 0", name="ck_schedules_name_not_blank"),
        # - povoli jen navrh nebo zverejneny rozpis
        # - name='ck_schedules_status': zobrazovane jmeno
        CheckConstraint("status IN ('draft', 'published')", name="ck_schedules_status"),
        # - zverejneny rozpis vyzaduje udaje zverejneni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(status = 'draft' AND published_by IS NULL AND published_at IS NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(status = 'published' AND published_by IS NOT NULL AND published_at IS NOT NULL)",
            # - name='ck_schedules_publication_metadata': zobrazovane jmeno
            name="ck_schedules_publication_metadata",
        ),
        # - zverejneni nesmi predchazet vytvoreni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "published_at IS NULL OR published_at >= created_at",
            # - name='ck_schedules_publication_time': zobrazovane jmeno
            name="ck_schedules_publication_time",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_schedules_published_period",
            # - textova hodnota zapsana primo v kodu
            "period_month",
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
            # - postgresql_where: podminka pro castecny index postgresql
            postgresql_where=text("status = 'published'"),
        ),
    )


# === trida: Shift ===
# propojuje objekty pythonu s databazovou tabulkou shifts.
class Shift(Base):
    """casy smeny se odvozuji z data a typu podle aktualnich hodin frontendu."""

    # - nazev databazove tabulky
    __tablename__ = "shifts"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator nadrazeneho rozpisu
    # - nastaveni sloupce ulozeneho v databazi
    schedule_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na schedules.id
        # - nullable=false: nepovoli databazovou hodnotu null
        ForeignKey("schedules.id"), nullable=False
    )
    # - kalendarni datum smeny
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    shift_date: Mapped[date] = mapped_column(nullable=False)
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    type: Mapped[str] = mapped_column(String(5), nullable=False)

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje jedinecnost kombinace sloupcu
        UniqueConstraint(
            # - name='uq_shifts_schedule_date_type': zobrazovane jmeno
            "schedule_id", "shift_date", "type", name="uq_shifts_schedule_date_type"
        ),
        # - povoli jen denni nebo nocni smenu
        # - name='ck_shifts_type': zobrazovane jmeno
        CheckConstraint("type IN ('day', 'night')", name="ck_shifts_type"),
    )


# === trida: Assignment ===
# propojuje objekty pythonu s databazovou tabulkou assignments.
class Assignment(Base):
    # - nazev databazove tabulky
    __tablename__ = "assignments"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator souvisejici smeny
    # - nastaveni sloupce ulozeneho v databazi
    # - foreignkey: odkaz na shifts.id
    # - nullable=false: nepovoli databazovou hodnotu null
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"), nullable=False)
    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    # - identifikator prirazujiciho uctu
    # - nastaveni sloupce ulozeneho v databazi
    # - foreignkey: odkaz na users.id
    # - nullable=false: nepovoli databazovou hodnotu null
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje jedinecnost kombinace sloupcu
        # - name='uq_assignments_shift_employee': zobrazovane jmeno
        UniqueConstraint("shift_id", "employee_id", name="uq_assignments_shift_employee"),
    )


# === trida: Swap ===
# propojuje objekty pythonu s databazovou tabulkou swaps.
class Swap(Base):
    """vlastnictvi nabidky je oddelene od prirazeni zmenenych prijetim vymeny."""

    # - nazev databazove tabulky
    __tablename__ = "swaps"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator odesilatele nabidky vymeny
    # - nastaveni sloupce ulozeneho v databazi
    sender_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    # - identifikator nabizene smeny odesilatele
    # - nastaveni sloupce ulozeneho v databazi
    offered_shift_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na shifts.id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("shifts.id"), nullable=False, index=True
    )
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='pending': vychozi hodnota vytvorena databazi
        String(9), nullable=False, server_default="pending"
    )
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # - cas uzavreni vymeny
    # - nastaveni sloupce ulozeneho v databazi
    resolved_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli jen definovane stavy vymeny
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status IN ('pending', 'accepted', 'rejected', 'cancelled')",
            # - name='ck_swaps_status': zobrazovane jmeno
            name="ck_swaps_status",
        ),
        # - uzavrena vymena vyzaduje cas dokonceni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(status = 'pending' AND resolved_at IS NULL) OR "
            # - sql podminka kontrolovana databazi pri zapisu
            "(status <> 'pending' AND resolved_at IS NOT NULL)",
            # - name='ck_swaps_resolution_metadata': zobrazovane jmeno
            name="ck_swaps_resolution_metadata",
        ),
        # - dokonceni nesmi predchazet vytvoreni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "resolved_at IS NULL OR resolved_at >= created_at",
            # - name='ck_swaps_resolution_time': zobrazovane jmeno
            name="ck_swaps_resolution_time",
        ),
    )


# === trida: SwapCandidate ===
# propojuje objekty pythonu s databazovou tabulkou swap_candidates.
class SwapCandidate(Base):
    """kazdy prijemce zustava propojeny se svou cilovou smenou i pri odmitnuti.

        prevod do odpovedi sestavuje oba seznamy identifikatoru ve stejnem poradi.
        historie prijatych vymen pro vedeni obsahuje jen viteznou dvojici;
        historie zamestnance uchovava vsechny kandidaty."""

    # - nazev databazove tabulky
    __tablename__ = "swap_candidates"

    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator nadrazene nabidky vymeny
    # - nastaveni sloupce ulozeneho v databazi
    # - foreignkey: odkaz na swaps.id
    # - nullable=false: nepovoli databazovou hodnotu null
    swap_id: Mapped[int] = mapped_column(ForeignKey("swaps.id"), nullable=False)
    # - poradi prijemce v nabidce
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    position: Mapped[int] = mapped_column(nullable=False)
    # - identifikator prijemce nabidky vymeny
    # - nastaveni sloupce ulozeneho v databazi
    recipient_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    # - identifikator cilove smeny prijemce
    # - nastaveni sloupce ulozeneho v databazi
    target_shift_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na shifts.id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("shifts.id"), nullable=False, index=True
    )
    # - aktualni stav zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    status: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='pending': vychozi hodnota vytvorena databazi
        String(9), nullable=False, server_default="pending"
    )
    # - cas odpovedi prijemce
    # - nastaveni sloupce ulozeneho v databazi
    responded_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - vyzaduje jedinecnost kombinace sloupcu
        # - name='uq_swap_candidates_recipient': zobrazovane jmeno
        UniqueConstraint("swap_id", "recipient_id", name="uq_swap_candidates_recipient"),
        # - vyzaduje jedinecnost kombinace sloupcu
        # - name='uq_swap_candidates_position': zobrazovane jmeno
        UniqueConstraint("swap_id", "position", name="uq_swap_candidates_position"),
        # - vyzaduje nezaporne poradi prijemce
        # - name='ck_swap_candidates_position': zobrazovane jmeno
        CheckConstraint("position >= 0", name="ck_swap_candidates_position"),
        # - povoli jen definovane stavy prijemce
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status IN ('pending', 'accepted', 'rejected', 'cancelled')",
            # - name='ck_swap_candidates_status': zobrazovane jmeno
            name="ck_swap_candidates_status",
        ),
        # - souhlas nebo odmitnuti vyzaduje cas odpovedi
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status NOT IN ('accepted', 'rejected') OR responded_at IS NOT NULL",
            # - name='ck_swap_candidates_response_time': zobrazovane jmeno
            name="ck_swap_candidates_response_time",
        ),
        # - cekajici nabidka nesmi mit cas odpovedi
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "status <> 'pending' OR responded_at IS NULL",
            # - name='ck_swap_candidates_pending_response': zobrazovane jmeno
            name="ck_swap_candidates_pending_response",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_swap_candidates_accepted",
            # - textova hodnota zapsana primo v kodu
            "swap_id",
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
            # - postgresql_where: podminka pro castecny index postgresql
            postgresql_where=text("status = 'accepted'"),
        ),
    )


# === trida: AuthSession ===
# propojuje objekty pythonu s databazovou tabulkou auth_sessions.
class AuthSession(Base):
    """kratkodobe nahodne pristupove tokeny; puvodni hodnoty existuji jen v cookie s ochranou httponly."""

    # - nazev databazove tabulky
    __tablename__ = "auth_sessions"

    # - ulozeny otisk tokenu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    # - identifikator propojeneho uctu
    # - nastaveni sloupce ulozeneho v databazi
    user_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na users.id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("users.id"), nullable=False, index=True
    )
    # - ulozeny otisk csrf tokenu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # - otisk aktualniho stavu uctu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # - pevny cas vyprseni platnosti
    # - nastaveni sloupce ulozeneho v databazi
    expires_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, index=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - konec platnosti musi byt po vytvoreni
        # - name='ck_auth_sessions_expiry': zobrazovane jmeno
        CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
    )


# === trida: RefreshToken ===
# propojuje objekty pythonu s databazovou tabulkou refresh_tokens.
class RefreshToken(Base):
    """historie postupne menenych obnovovacich tokenu do puvodniho konce platnosti rodiny.

        access_token_hash je historicky udaj: odpovidajici pristupovy radek se pri
        obnoveni odstrani, proto zde zamerne neni cizi klic do auth_sessions."""

    # - nazev databazove tabulky
    __tablename__ = "refresh_tokens"

    # - ulozeny otisk tokenu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    # - rodina tokenu jednoho prihlaseni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    # - index=true: vytvori index pro vyhledavani
    family_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    # - identifikator propojeneho uctu
    # - nastaveni sloupce ulozeneho v databazi
    user_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na users.id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("users.id"), nullable=False, index=True
    )
    # - otisk propojeneho pristupoveho tokenu
    # - nastaveni sloupce ulozeneho v databazi
    access_token_hash: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        String(64), nullable=False, index=True
    )
    # - ulozeny otisk csrf tokenu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # - otisk aktualniho stavu uctu
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # - cas vytvoreni zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    created_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False
    )
    # - pevny cas vyprseni platnosti
    # - nastaveni sloupce ulozeneho v databazi
    expires_at: Mapped[datetime] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=False, index=True
    )
    # - cas pouziti obnovovaciho tokenu
    # - nastaveni sloupce ulozeneho v databazi
    used_at: Mapped[datetime | None] = mapped_column(
        # - nullable=true: povoli databazovou hodnotu null
        # - timezone=true: uklada casy s casovym pasmem
        DateTime(timezone=True), nullable=True
    )

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - konec platnosti musi byt po vytvoreni
        # - name='ck_refresh_tokens_expiry': zobrazovane jmeno
        CheckConstraint("expires_at > created_at", name="ck_refresh_tokens_expiry"),
        # - pouziti nesmi predchazet vytvoreni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "used_at IS NULL OR used_at >= created_at",
            # - name='ck_refresh_tokens_use_time': zobrazovane jmeno
            name="ck_refresh_tokens_use_time",
        ),
        # - databazovy index vybranych sloupcu
        Index(
            # - textova hodnota zapsana primo v kodu
            "uq_refresh_tokens_active_family",
            # - textova hodnota zapsana primo v kodu
            "family_id",
            # - unique=true: zakaze opakovane databazove hodnoty
            unique=True,
            # - postgresql_where: podminka pro castecny index postgresql
            postgresql_where=text("used_at IS NULL"),
            # - sqlite_where: podminka castecneho indexu pro sqlite
            sqlite_where=text("used_at IS NULL"),
        ),
    )


# === trida: CoverageProfile ===
# propojuje objekty pythonu s databazovou tabulkou coverage_profiles.
class CoverageProfile(Base):
    """nezavisle obsazeni pro kombinace pracovniho dne nebo vikendu a denni nebo nocni smeny."""

    # - nazev databazove tabulky
    __tablename__ = "coverage_profiles"
    # - pracovni den nebo vikend
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    day_kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    # - denni, nocni nebo oba typy
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    shift_type: Mapped[str] = mapped_column(String(5), primary_key=True)
    # - pozadovany celkovy pocet pracovniku
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    total: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet lekaru
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    doctors: Mapped[int] = mapped_column(nullable=False)
    # - pozadovany pocet sester
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    nurses: Mapped[int] = mapped_column(nullable=False)
    # - identifikator prirazene kvalifikace
    # - nastaveni sloupce ulozeneho v databazi
    qualification_id: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na qualifications.id
        # - nullable=true: povoli databazovou hodnotu null
        ForeignKey("qualifications.id"), nullable=True
    )
    # - pozadovany pocet kvalifikovanych lekaru
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    # - server_default='0': vychozi hodnota vytvorena databazi
    qualification_count: Mapped[int] = mapped_column(nullable=False, server_default="0")
    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli platne kategorie profilu obsazeni
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "day_kind IN ('weekdays', 'weekends') AND shift_type IN ('day', 'night')",
            # - name='ck_coverage_profiles_kind': zobrazovane jmeno
            name="ck_coverage_profiles_kind",
        ),
        # - minima profesi musi zapadnout do celku
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "total BETWEEN 0 AND 100 AND doctors >= 0 AND nurses >= 0 AND doctors + nurses <= total AND qualification_count BETWEEN 0 AND total AND qualification_count + nurses <= total",
            # - name='ck_coverage_profiles_counts': zobrazovane jmeno
            name="ck_coverage_profiles_counts",
        ),
        # - nenulovy pocet vyzaduje kvalifikaci
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "qualification_id IS NOT NULL OR qualification_count = 0",
            # - name='ck_coverage_profiles_qualification': zobrazovane jmeno
            name="ck_coverage_profiles_qualification",
        ),
    )


# === trida: LimitRule ===
# propojuje objekty pythonu s databazovou tabulkou limit_rules.
class LimitRule(Base):
    """globalni limity s employee_id null nebo osobni limity, pripadne omezene datem."""

    # - nazev databazove tabulky
    __tablename__ = "limit_rules"
    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int | None] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=true: povoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("employees.user_id"), nullable=True, index=True
    )
    # - limity za tyden nebo obdobi
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    scope: Mapped[str] = mapped_column(String(6), nullable=False)
    # - prvni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    # - posledni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    # - nejmensi pocet dennich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    min_day: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi pocet dennich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_day: Mapped[int | None] = mapped_column(nullable=True)
    # - nejmensi pocet nocnich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    min_night: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi pocet nocnich smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_night: Mapped[int | None] = mapped_column(nullable=True)
    # - nejmensi celkovy pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    min_total: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi celkovy pocet smen
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_total: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi pocet dennich smen za sebou
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_consecutive_days: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi pocet nocnich smen za sebou
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_consecutive_nights: Mapped[int | None] = mapped_column(nullable=True)
    # - nejvetsi pocet pracovnich hodin
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    max_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    # - minimalni odpocinek v hodinach
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    rest_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    # - zapne pravidlo minimalniho odpocinku
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    rest_enabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # - zakaze dve smeny v jednom dni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    no_double: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # - zakaze denni smenu po nocni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    no_day_after_night: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli jen tyden nebo obdobi
        # - name='ck_limit_rules_scope': zobrazovane jmeno
        CheckConstraint("scope IN ('week', 'period')", name="ck_limit_rules_scope"),
        # - vyzaduje obe serazena data pravidla
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)",
            # - name='ck_limit_rules_dates': zobrazovane jmeno
            name="ck_limit_rules_dates",
        ),
        # - zakaze zaporne limity smen a hodin
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "min_day >= 0 AND max_day >= 0 AND min_night >= 0 AND max_night >= 0 AND min_total >= 0 AND max_total >= 0 AND max_hours >= 0",
            # - name='ck_limit_rules_nonnegative': zobrazovane jmeno
            name="ck_limit_rules_nonnegative",
        ),
        # - kazde minimum musi byt nejvyse maximum
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "min_day <= max_day AND min_night <= max_night AND min_total <= max_total",
            # - name='ck_limit_rules_ranges': zobrazovane jmeno
            name="ck_limit_rules_ranges",
        ),
        # - udrzi limity v mezich zvoleneho rozsahu
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "COALESCE(min_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_hours, 0) <= CASE WHEN scope = 'week' THEN 168 ELSE 8784 END",
            # - name='ck_limit_rules_scope_bounds': zobrazovane jmeno
            name="ck_limit_rules_scope_bounds",
        ),
        # - povoli 1 az 366 smen za sebou
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "max_consecutive_days BETWEEN 1 AND 366 AND max_consecutive_nights BETWEEN 1 AND 366",
            # - name='ck_limit_rules_consecutive': zobrazovane jmeno
            name="ck_limit_rules_consecutive",
        ),
        # - zapnuty odpocinek musi byt alespon 12 hodin
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "rest_hours BETWEEN 0 AND 72 AND (rest_enabled IS NOT TRUE OR (rest_hours IS NOT NULL AND rest_hours >= 12))",
            # - name='ck_limit_rules_rest': zobrazovane jmeno
            name="ck_limit_rules_rest",
        ),
    )


# === trida: CooperationRule ===
# propojuje objekty pythonu s databazovou tabulkou cooperation_rules.
class CooperationRule(Base):
    """zakazy, skupiny alternativnich kolegu a docasna vypnuti omezena datem, dnem nebo smenou."""

    # - nazev databazove tabulky
    __tablename__ = "cooperation_rules"
    # - identifikator zaznamu
    # - nastaveni sloupce ulozeneho v databazi
    # - primary_key=true: sloupec jednoznacne urcuje zaznam
    id: Mapped[int] = mapped_column(primary_key=True)
    # - identifikator uctu zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    employee_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - nullable=false: nepovoli databazovou hodnotu null
        # - index=true: vytvori index pro vyhledavani
        ForeignKey("employees.user_id"), nullable=False, index=True
    )
    # - zakazana nebo pozadovana spoluprace
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    relation_type: Mapped[str] = mapped_column(String(8), nullable=False)
    # - zapnuti nebo docasne vypnuti pravidla
    # - nastaveni sloupce ulozeneho v databazi
    enabled: Mapped[bool] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default: vychozi hodnota vytvorena databazi
        Boolean, nullable=False, server_default=text("true")
    )
    # - prvni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    from_date: Mapped[date | None] = mapped_column(nullable=True)
    # - posledni datum intervalu vcetne
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=true: povoli databazovou hodnotu null
    to_date: Mapped[date | None] = mapped_column(nullable=True)
    # - denni, nocni nebo oba typy
    # - nastaveni sloupce ulozeneho v databazi
    shift_type: Mapped[str] = mapped_column(
        # - nullable=false: nepovoli databazovou hodnotu null
        # - server_default='both': vychozi hodnota vytvorena databazi
        String(5), nullable=False, server_default="both"
    )
    # pondeli odpovida bitu 0; vsech sedm dnu ma hodnotu 127, bez databazoveho pole dnu.
    # - bity dnu, pondeli je prvni
    # - nastaveni sloupce ulozeneho v databazi
    # - nullable=false: nepovoli databazovou hodnotu null
    # - server_default='127': vychozi hodnota vytvorena databazi
    weekdays_mask: Mapped[int] = mapped_column(nullable=False, server_default="127")
    # - databazove kontroly, indexy a jedinecnost
    __table_args__ = (
        # - povoli platne kombinace vazby a smeny
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "relation_type IN ('blocked', 'required') AND shift_type IN ('day', 'night', 'both')",
            # - name='ck_cooperation_rules_kind': zobrazovane jmeno
            name="ck_cooperation_rules_kind",
        ),
        # - vyzaduje neprazdnou bitovou masku 1 az 127
        CheckConstraint(
            # - name='ck_cooperation_rules_weekdays': zobrazovane jmeno
            "weekdays_mask BETWEEN 1 AND 127", name="ck_cooperation_rules_weekdays"
        ),
        # - vyzaduje obe serazena data vazby
        CheckConstraint(
            # - sql podminka kontrolovana databazi pri zapisu
            "(from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)",
            # - name='ck_cooperation_rules_dates': zobrazovane jmeno
            name="ck_cooperation_rules_dates",
        ),
        # - vypnuti vazby vyzaduje zadana data
        CheckConstraint(
            # - name='ck_cooperation_rules_suspension': zobrazovane jmeno
            "enabled OR from_date IS NOT NULL", name="ck_cooperation_rules_suspension"
        ),
    )


# === trida: CooperationMember ===
# propojuje objekty pythonu s databazovou tabulkou cooperation_members.
class CooperationMember(Base):
    # - nazev databazove tabulky
    __tablename__ = "cooperation_members"
    # - identifikator nadrazeneho pravidla spoluprace
    # - nastaveni sloupce ulozeneho v databazi
    rule_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na cooperation_rules.id
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        # - ondelete='cascade': chovani pri smazani propojeneho zaznamu
        ForeignKey("cooperation_rules.id", ondelete="CASCADE"), primary_key=True
    )
    # - identifikator propojeneho zamestnance
    # - nastaveni sloupce ulozeneho v databazi
    colleague_id: Mapped[int] = mapped_column(
        # - foreignkey: odkaz na employees.user_id
        # - primary_key=true: sloupec jednoznacne urcuje zaznam
        ForeignKey("employees.user_id"), primary_key=True
    )
