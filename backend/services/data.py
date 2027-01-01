"""sdilene prevody databazovych dat a ochrana transakci pro obchodni sluzby."""

# - slovniky s vychozi hodnotou a oboustranne fronty
from collections import defaultdict
# - datumy, casy, pasmo utc a casove rozdily
from datetime import datetime
# - pravidla pojmenovanych casovych pasem
from zoneinfo import ZoneInfo

# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - overovani vstupu podle definovanych schemat
from pydantic import ValidationError
# - databazove dotazy a prace s tabulkami
from sqlalchemy import delete, or_, select, text, update

# - tridy zaznamu projektovych databazovych tabulek
from models import (
    # - model prirazeni zamestnance ke smene; model kolegy v pravidle spoluprace; model pokrocileho pravidla spoluprace; model pozadovaneho obsazeni smeny; model osobnich udaju zamestnance
    Assignment, CooperationMember, CooperationRule, CoverageProfile, Employee,
    # - model trvale vazby dvou zamestnancu; model propojeni zamestnance a kvalifikace; model pozadavku zamestnance; model ulohy generovani rozpisu
    EmployeeLink, EmployeeQualification, EmployeeRequest, GenerationJob,
    # - model stavu pracovniho procesu; model globalnich nebo osobnich limitu; model planovaneho obdobi a uzaverky; model pojmenovane kvalifikace; model navrhu nebo zverejneneho rozpisu
    GenerationWorker, LimitRule, PlanningPeriod, Qualification, Schedule,
    # - model globalniho nastaveni planovani; model jedne smeny rozpisu; model nabidky vymeny smen; model prijemce a cilove smeny vymeny; model prihlasovaciho uctu
    Settings, Shift, Swap, SwapCandidate, User,
)
# - schemata limitu, spoluprace a obsazeni smen
from planning_schemas import CooperationRuleInput, CoverageProfileInput, LimitRuleInput
# - typovana schemata vstupu a odpovedi api
from schemas import (
    # - schema odpovedi se soukromymi udaji zamestnance; schema prubehu a voleb vypoctu; schema verejnych udaju zamestnance; schema odpovedi pozadavku zamestnance
    EmployeeResponse, JobResponse, PublicEmployeeResponse, RequestResponse,
    # - schema odpovedi rozpisu; schema konfigurace planovani; schema odpovedi jedne smeny; schema odpovedi nabidky vymeny
    ScheduleResponse, SettingsPayload, ShiftResponse, SwapResponse,
)

# - nazvy ve frontendu a databazove druhy
REQUEST_KINDS = {
    # - textova hodnota zapsana primo v kodu
    "Dovolená": "vacation", "Dostupnost": "available",
    # - textova hodnota zapsana primo v kodu
    "Nedostupnost": "unavailable", "Preference denní": "prefer_day",
    # - textova hodnota zapsana primo v kodu
    "Preference noční": "prefer_night", "Preferovaná spolupráce": "prefer_colleague",
}


# === metoda: lock_inputs ===
# pred ctenim dat pro validaci seradi menici operace pomoci zamku.
# vstup db: otevrena databazova relace od volajiciho
def lock_inputs(db):
    # - postgresql uvolni zamek na konci transakce
    if db.get_bind().dialect.name == "postgresql":
        # - provede pripraveny sql prikaz
        db.execute(text("SELECT pg_advisory_xact_lock(2026010101)"))


# === metoda: today ===
# vrati aktualni kalendarni datum v casovem pasmu aplikace.
# vstupy: volajici nepredava argumenty
def today():
    # - pouzije hranice dne v prazskem pasmu
    return datetime.now(ZoneInfo("Europe/Prague")).date()


# === metoda: manager ===
# overi prihlaseny ucet dodany volajicim routerem.
# vstup actor: prihlaseny uzivatel od volajiciho
def manager(actor):
    # - odmitne neaktivni ucet nebo chybejici opravneni
    if not actor.is_active or actor.role != "manager":
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(403, "Tato akce je dostupná jen vedení.")


# === metoda: staff ===
# overi prihlaseneho zamestnance dodaneho volajicim routerem.
# vstup actor: prihlaseny uzivatel od volajiciho
def staff(actor):
    # - odmitne neaktivni ucet nebo chybejici opravneni
    if not actor.is_active or actor.role != "staff":
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(403, "Tato akce je dostupná jen zaměstnancům.")


# === metoda: stale ===
# oznaci aktivni vypocty jako zastarale bez zmeny ulozenych snimku vstupu.
# vstup db: otevrena databazova relace od volajiciho
def stale(db):
    # - zahrne take pozastavene vypocty
    db.execute(update(GenerationJob).where(
        # - textova hodnota zapsana primo v kodu
        GenerationJob.status.in_(("running", "paused"))
    # - stale: priznak zmen vstupu po spusteni
    ).values(stale=True))


# === metoda: validated ===
# prevede sloucena data sluzby na schema nebo http chybu validace.
# vstup schema: trida vstupniho schematu; zvoli ji volajici sluzba
# vstup values: slovnik sloucenych vstupu; sestavi jej volajici sluzba
def validated(schema, values):
    # - zacne chraneny blok s obsluhou chyb nebo uklidem
    try:
        # - znovu overi cely slouceny vstup
        return schema.model_validate(values)
    # - zachyti chybu overeni vstupniho schematu
    except ValidationError:
        # - nevraci zpet hesla ani vstup
        raise HTTPException(422, "Neplatná nebo rozporná vstupní data.") from None


# === metoda: qualification_id ===
# najde nebo vytvori kvalifikaci v transakci volajiciho.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup name: nazev kvalifikace; pochazi z overeneho vstupu
def qualification_id(db, name):
    # - bez nazvu se kvalifikace nevytvari
    if not name:
        # - vrati pripraveny vysledek
        return None
    # - vyhleda ulozeny nazev kvalifikace
    record = db.scalar(select(Qualification).where(Qualification.name == name))
    # - overi chybejici data
    if record is None:
        # - pripravi novy zaznam kvalifikace
        record = Qualification(name=name)
        # - prida zaznam do databazove relace
        db.add(record)
        # - ziska identifikator bez potvrzeni transakce
        db.flush()
    # - vrati pripraveny vysledek
    return record.id


# === metoda: limit_dto ===
# prevede ulozeny radek limitu na existujici schema api.
# vstup row: zaznam pravidla limitu nacteny volajicim
def limit_dto(row):
    # - vrati pripraveny vysledek
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    return LimitRuleInput(**{
        # - kopiruje pojmenovane atributy do slovniku schematu
        key: getattr(row, key) for key in LimitRuleInput.model_fields
    })


# === metoda: employees ===
# nacte zamestnance a soukroma pole prida pouze pro vedeni.
# vstup db: databazova relace; preda ji sluzba pracovniho prostoru nebo planovani
# vstup private: priznak soukromych udaju pro vedeni; zvoli volajici podle role; vychozi false
def employees(db, private=False, viewer_id=None):
    # - db.execute: provede sestaveny databazovy dotaz
    # - select: vybere ucet i zamestnance
    rows = db.execute(select(User, Employee).join(
        # - join: propoji tabulky pres stejne id
        Employee, Employee.user_id == User.id
    # - where: ponecha jen ucty zamestnancu
    # - order_by: seradi podle jmena a id
    # - all: vrati seznam dvojic zaznamu
    ).where(User.role == "staff").order_by(User.full_name, User.id)).all()
    # - defaultdict: slovnik s automatickou vychozi hodnotou
    # - list: pro kazde id novy seznam
    # - novy klic automaticky dostane prazdny seznam
    qualifications = defaultdict(list)
    # - for rozbali kazdou dvojici vysledku
    # - nacte dvojice id zamestnance a nazvu kvalifikace
    for identifier, name in db.execute(select(
        # - id je z propojovaci tabulky
        # - nazev pochazi z tabulky kvalifikaci
        EmployeeQualification.employee_id, Qualification.name
    # - propoji zaznamy podle id kvalifikace
    ).join(Qualification, Qualification.id == EmployeeQualification.qualification_id)
      # - seradi kvalifikace podle nazvu
      .order_by(Qualification.name)):
        # - append: prida nazev danemu zamestnanci
        qualifications[identifier].append(name)
    # - lambda: vytvori vychozi hodnotu az pri potrebe
    # - set: mnozina bez opakovanych hodnot
    # - blocked/required: zakazana/pozadovana spoluprace
    # - kazdy zamestnanec dostane dve oddelene mnoziny vazeb
    links = defaultdict(lambda: {"blocked": set(), "required": set()})
    # - slovnik ulozenych limitu podle zamestnance
    limits = defaultdict(list)
    # - seskupi pravidla spoluprace podle zamestnance
    cooperation = defaultdict(list)
    # - soukrome vazby nacita pouze pro vedeni
    if private:
        # - nacte ulozene vazby mezi zamestnanci
        for row in db.scalars(select(EmployeeLink)):
            # - db.scalars vraci primo objekty modelu
            # - row: aktualni vazba z databaze
            # - prvni klic vybere vlastnika vazby
            # - druhy klic vybere druh vazby
            # - add: prida id do mnoziny
            # - str: prevede id pro frontend na text
            links[row.employee_id][row.relation_type].add(str(row.colleague_id))
        # - is_not none: vynecha globalni pravidla
        # - nacte jen osobni, nikoli globalni limity
        for row in db.scalars(select(LimitRule).where(LimitRule.employee_id.is_not(None)).order_by(LimitRule.id)):
            # - limit_dto: prevede zaznam na odpoved
            # - append: prida limit jeho vlastnikovi
            limits[row.employee_id].append(limit_dto(row))
        # - slovnik kolegu podle id pravidla
        members = defaultdict(list)
        # - nacte cleny pravidel serazene podle kolegy
        for row in db.scalars(select(CooperationMember).order_by(CooperationMember.colleague_id)):
            # - prida textove id kolegy k pravidlu
            members[row.rule_id].append(str(row.colleague_id))
        # - nacte pokrocila pravidla podle jejich id
        for row in db.scalars(select(CooperationRule).order_by(CooperationRule.id)):
            # - sestavi pravidlo vcetne jeho kolegu
            # - prida je do seznamu vlastnika
            cooperation[row.employee_id].append(CooperationRuleInput(
                # - relation_type: zakazana nebo pozadovana spoluprace
                # - enabled: zda pravidlo prave plati
                relation_type=row.relation_type, enabled=row.enabled,
                # - from_date: zacatek intervalu vcetne
                # - to_date: konec intervalu vcetne
                from_date=row.from_date, to_date=row.to_date,
                # - colleague_ids: identifikatory kolegu tohoto pravidla
                # - shift_type: typ smeny nebo oba typy
                colleague_ids=members[row.id], shift_type=row.shift_type,
                # - range(7): cisla dnu 0 az 6
                # - 1 << day: nastavi bit daneho dne
                # - &: overi bit v ulozene masce
                # - vybere pouze nastavene dny pravidla
                weekdays=[day for day in range(7) if row.weekdays_mask & (1 << day)],
            ))
    # - pripraveny vystup pro volajiciho
    result = []
    # - rows pochazeji z prvniho dotazu
    # - user/employee jsou dva propojene zaznamy
    for user, employee in rows:
        visible = private or user.id == viewer_id
        # - sestavi verejne udaje uctu a zamestnance
        public = PublicEmployeeResponse(
            # - id: identifikator vysledneho zaznamu
            # - name: zobrazovany nazev nebo jmeno
            # - profession: zobrazovany nazev profese
            id=str(user.id), name=user.full_name,
            profession=employee.profession if visible else "",
            # - profession_type: kategorie lekar nebo sestra
            # - active: priznak aktivniho uctu
            profession_type=employee.profession_type if visible else None, active=user.is_active,
            # - qualifications: seznam nazvu kvalifikaci
            qualifications=qualifications[user.id] if visible else [],
        )
        # - rozsirene udaje vraci jen vedeni
        if private:
            # - verejne udaje rozsiri o soukrome
            result.append(EmployeeResponse(
                # - rozbali slovnik na pojmenovane argumenty
                # - email: emailova adresa uctu
                **public.model_dump(), email=user.email,
                # - min_shifts: osobni minimum smen za tyden
                # - max_shifts: osobni maximum smen za tyden
                min_shifts=employee.min_shifts, max_shifts=employee.max_shifts,
                # - max_hours: osobni maximum hodin za tyden
                max_hours=employee.max_hours,
                # - blocked_ids: kolegove se zakazanou spolupraci
                # - key: funkce urcujici poradi razeni
                blocked_ids=sorted(links[user.id]["blocked"], key=int),
                # - required_ids: alternativni pozadovani kolegove
                # - key: funkce urcujici poradi razeni
                required_ids=sorted(links[user.id]["required"], key=int),
                # - limit_rules: pokrocila pravidla pracovnich limitu
                # - cooperation_rules: pokrocila pravidla vztahu kolegu
                limit_rules=limits[user.id], cooperation_rules=cooperation[user.id],
            ))
        # - jinak se provede tato nahradni vetev
        else:
            # - zamestnanci vrati pouze verejne udaje
            result.append(public)
    # - vrati pripraveny vysledek
    return result


# === metoda: settings ===
# nacte skutecne ulozene nastaveni; chybejici konfiguraci nenahrazuje smyslenymi daty.
# vstup db: otevrena databazova relace od volajiciho
def settings(db):
    # - vybrany databazovy zaznam
    row = db.get(Settings, 1)
    # - overi chybejici data
    if row is None:
        # - vrati pripraveny vysledek
        return None
    # - vyjme pole nacitana ze samostatnych tabulek
    excluded = {"qualification", "coverage_profiles", "limit_rules"}
    # - overene hodnoty pripravene k ulozeni
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    values = {key: getattr(row, key) for key in SettingsPayload.model_fields if key not in excluded}
    # - prevede ulozene id kvalifikace na nazev
    values["qualification"] = db.scalar(select(Qualification.name).where(Qualification.id == row.qualification_id)) if row.qualification_id else None
    # - pripravi prazdny seznam profilu obsazeni
    profiles = []
    # - projde ulozene profily podle dne a smeny
    for profile in db.scalars(select(CoverageProfile).order_by(CoverageProfile.day_kind, CoverageProfile.shift_type)):
        # - prida jednu polozku do seznamu
        profiles.append(CoverageProfileInput(
            # - day_kind: pracovni den nebo vikend
            # - shift_type: typ smeny nebo oba typy
            day_kind=profile.day_kind, shift_type=profile.shift_type,
            # - total: celkovy pozadovany pocet pracovniku
            # - doctors: nejmensi pozadovany pocet lekaru
            # - nurses: nejmensi pozadovany pocet sester
            total=profile.total, doctors=profile.doctors, nurses=profile.nurses,
            # - qualification_count: nejmensi pocet kvalifikovanych lekaru
            qualification_count=profile.qualification_count,
            # - qualification: nazev pozadovane kvalifikace
            qualification=db.scalar(select(Qualification.name).where(Qualification.id == profile.qualification_id)) if profile.qualification_id else None,
        ))
    # - vrati pripraveny vysledek
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    return SettingsPayload(**values, coverage_profiles=profiles, limit_rules=[
        # - limit_rules: pokrocila pravidla pracovnich limitu
        limit_dto(rule) for rule in db.scalars(select(LimitRule).where(LimitRule.employee_id.is_(None)).order_by(LimitRule.id))
    ])


# === metoda: request_dto ===
# prevede ulozeny pozadavek na frontendovy nazev a textove identifikatory.
# vstup row: zaznam pozadavku zamestnance nacteny volajicim
def request_dto(row):
    # - vrati pripraveny vysledek
    return RequestResponse(
        # - id: identifikator vysledneho zaznamu
        # - employee_id: identifikator prirazeneho zamestnance
        id=str(row.id), employee_id=str(row.employee_id),
        # - request_type: frontendovy nazev druhu pozadavku
        request_type=next(label for label, kind in REQUEST_KINDS.items() if kind == row.kind),
        # - from_date: zacatek intervalu vcetne
        # - to_date: konec intervalu vcetne
        # - shift_type: typ smeny nebo oba typy
        from_date=row.from_date, to_date=row.to_date, shift_type=row.shift_type,
        # - status: aktualni stav zaznamu
        # - colleague_id: identifikator zvoleneho kolegy
        status=row.status, colleague_id=str(row.colleague_id) if row.colleague_id else None,
        # - recurring: priznak opakovani podle dnu tydne
        # - recurring_days: cisla opakovanych dnu od pondeli
        recurring=row.recurring, recurring_days=row.recurring_days,
        # - reviewed_by: identifikator posuzujiciho vedouciho
        reviewed_by=str(row.reviewed_by) if row.reviewed_by else None,
        # - reviewed_at: cas posouzeni pozadavku
        reviewed_at=row.reviewed_at,
    )


# === metoda: schedule_dto ===
# sestavi odpoved rozpisu s daty a skutecnymi prirazenimi.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup row: ulozeny zaznam; nacte jej a preda volajici
def schedule_dto(db, row):
    # - seskupi prirazene zamestnance podle smeny
    assigned = defaultdict(list)
    # - nacte prirazeni jen pro smeny daneho rozpisu
    for shift_id, employee_id in db.execute(select(Assignment.shift_id, Assignment.employee_id).join(Shift, Shift.id == Assignment.shift_id).where(Shift.schedule_id == row.id).order_by(Assignment.employee_id)):
        # - prida jednu polozku do seznamu
        assigned[shift_id].append(str(employee_id))
    # - vybrane planovaci obdobi z databaze
    period = db.get(PlanningPeriod, row.period_month)
    # - vrati pripraveny vysledek
    return ScheduleResponse(
        # - id: identifikator vysledneho zaznamu
        # - month: klic planovaneho mesice
        # - name: zobrazovany nazev nebo jmeno
        id=str(row.id), month=row.period_month.strftime("%Y-%m"), name=row.name,
        # - status: aktualni stav zaznamu
        # - from_date: zacatek intervalu vcetne
        # - to_date: konec intervalu vcetne
        status=row.status, from_date=period.from_date, to_date=period.to_date,
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        shifts=[ShiftResponse(id=str(shift.id), date=shift.shift_date, type=shift.type,
                              # - employee_ids: identifikatory zamestnancu dane smeny
                              employee_ids=assigned[shift.id]) for shift in db.scalars(
            # - id: identifikator vysledneho zaznamu
            select(Shift).where(Shift.schedule_id == row.id).order_by(Shift.shift_date, Shift.type))],
    )


# === metoda: job_dto ===
# vypocita prubeh z potvrzenych pocitadel pracovnich procesu.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup row: ulozeny zaznam; nacte jej a preda volajici
def job_dto(db, row):
    # - vyhledani ovladani vlastneneho vypoctu
    from services.processes import active
    # - najde ovladani aktualne beziciho vypoctu
    runtime = active(row.id)
    # - nacte ulozene rozhodnuti o vyberu procesu
    execution = row.input_snapshot.get("execution", {})
    # - ulozeny prubeh vsech pracovnich procesu
    workers = list(db.scalars(select(GenerationWorker).where(GenerationWorker.job_id == row.id).order_by(GenerationWorker.worker_no)))
    # - vrati pripraveny vysledek
    return JobResponse(
        # - id: identifikator vysledneho zaznamu
        # - month: klic planovaneho mesice
        # - mode: rezim generovani nebo prevodu dat
        id=str(row.id), month=row.period_month.strftime("%Y-%m"), mode=row.mode,
        # - processes: zvolene maximum pracovnich procesu
        # - status: aktualni stav zaznamu
        # - found: pocet skutecne ulozenych reseni
        processes=row.processes, status=row.status, found=sum(w.found for w in workers),
        # - target: cilovy pocet reseni rezimu limit
        target=row.solution_limit if row.mode == "LIMIT" else None,
        # - obnovi ulozeny casovy limit
        timeout=row.timeout_seconds if row.mode == "TIMEOUT" else None,
        # - process_selection: zpusob vyberu poctu procesu
        process_selection=execution.get("selection"),
        # - active_processes: aktualni pocet povolenych rezervaci
        active_processes=runtime.usage() if runtime and row.status == "running" else 0,
        # - stale: priznak zmen vstupu po spusteni
        # - reason: duvod ukonceni vypoctu
        stale=row.stale, reason=row.reason,
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        workers=[dict(id=w.worker_no, status=w.status, found=w.found) for w in workers],
    )


# === metoda: swap_dto ===
# zachova dvojice prijemcu a smen; historii vedeni omezi na prijate dvojice.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup row: ulozeny zaznam; nacte jej a preda volajici
# vstup private: priznak soukromych udaju pro vedeni; zvoli volajici podle role
def swap_dto(db, row, private):
    # - nacte prijemce nabidky v ulozenem poradi
    candidates = list(db.scalars(select(SwapCandidate).where(SwapCandidate.swap_id == row.id).order_by(SwapCandidate.position)))
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    visible = [c for c in candidates if c.status == "accepted"] if private else candidates
    # - vrati pripraveny vysledek
    return SwapResponse(
        # - id: identifikator vysledneho zaznamu
        # - sender_id: identifikator odesilatele nabidky
        # - offered_shift_id: identifikator nabizene smeny
        id=str(row.id), sender_id=str(row.sender_id), offered_shift_id=str(row.offered_shift_id),
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        recipient_ids=[str(c.recipient_id) for c in visible],
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        target_shift_ids=[str(c.target_shift_id) for c in visible],
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        declined_ids=[str(c.recipient_id) for c in visible if c.status == "rejected"], status=row.status,
    )


# === metoda: check_rules ===
# pred nahrazenim ulozenych pravidel odmitne rozpory casove omezenych limitu.
# vstup rules: overene limity od volajiciho
def check_rules(rules, global_rules=False):
    # - enumerate poskytne poradi i prvni pravidlo
    for index, first in enumerate(rules):
        # - porovna pouze nasledujici pravidla bez opakovani dvojic
        for second in rules[index + 1:]:
            # - casove omezene vyjimky mohou nahradit trvala pravidla.
            if first.scope != second.scope or bool(first.from_date) != bool(second.from_date):
                # - preskoci zbytek iterace a pokracuje dalsi polozkou
                continue
            # - overi datum nebo podminky intervalu
            if first.from_date and (first.to_date < second.from_date or second.to_date < first.from_date):
                # - preskoci zbytek iterace a pokracuje dalsi polozkou
                continue
            # - overi datum nebo podminky intervalu
            if first.from_date and (first.from_date, first.to_date) != (second.from_date, second.to_date):
                # - odmitne neplatnou operaci nebo vstup
                raise HTTPException(422, "Datované limity stejného rozsahu se nesmí překrývat.")
            # - odmitne rozdilna prekryvajici se globalni pravidla
            if global_rules and first.model_dump() != second.model_dump():
                # - odmitne neplatnou operaci nebo vstup
                raise HTTPException(422, "Slouč překrývající se globální limity do jednoho pravidla.")
            # - najde spolecne vyplnene limity bez rozsahu a dat
            shared = set(first.model_dump(exclude_none=True)) & set(second.model_dump(exclude_none=True)) - {"scope", "from_date", "to_date"}
            # - hleda rozdilne hodnoty stejneho vyplneneho limitu
            if any(getattr(first, key) != getattr(second, key) for key in shared):
                # - odmitne neplatnou operaci nebo vstup
                raise HTTPException(422, "Překrývající se limity mají rozporné hodnoty.")


# === metoda: replace_limits ===
# nahradi pravidla limitu jednoho vlastnika v transakci volajiciho.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup rules: overena pravidla; pripravi je a preda volajici
# vstup employee_id: identifikator zamestnance; od volajiciho, nebo none pro globalni limity; vychozi none
def replace_limits(db, rules, employee_id=None):
    # - odmitne rozporna prekryvajici se pravidla limitu
    check_rules(rules, employee_id is None)
    # - sql podminka vybirajici vlastnika pravidla
    condition = LimitRule.employee_id.is_(None) if employee_id is None else LimitRule.employee_id == employee_id
    # - provede pripraveny sql prikaz
    db.execute(delete(LimitRule).where(condition))
    # - projde overena vstupni pravidla limitu
    for rule in rules:
        # - prida zaznam do databazove relace
        db.add(LimitRule(employee_id=employee_id, **rule.model_dump()))


# === metoda: replace_employee_relations ===
# po overeni identifikatoru kolegu nahradi vazby kvalifikaci a spoluprace.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup identifier: ciselny identifikator zamestnance; preda jej volajici
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
def replace_employee_relations(db, identifier, data):
    # - spoji id kolegu bez duplicit jako cisla
    identifiers = set(map(int, data.blocked_ids + data.required_ids))
    # - doplni kolegy z pokrocilych pravidel
    for rule in data.cooperation_rules:
        # - prida dalsi id do mnoziny bez duplicit
        identifiers.update(map(int, rule.colleague_ids))
    # - rozpozna zakazany odkaz zamestnance na sebe
    if identifier in identifiers:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(422, "Zaměstnanec nemůže odkazovat sám na sebe.")
    # - drive ulozene propojene identifikatory
    existing = set(db.scalars(select(Employee.user_id).where(Employee.user_id.in_(identifiers))))
    # - zjisti, zda nektere zadane id neexistuje
    if existing != identifiers:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(422, "Vybraný kolega neexistuje.")
    # - pred smazanim dat overi limity
    check_rules(data.limit_rules)
    # - projde pokrocila pravidla vcetne jejich poradi
    for index, first in enumerate(data.cooperation_rules):
        # - porovna s dalsimi pravidly spoluprace
        for second in data.cooperation_rules[index + 1:]:
            # - trvale vazby umoznuji casove omezene vyjimky.
            if bool(first.from_date) != bool(second.from_date):
                # - preskoci zbytek iterace a pokracuje dalsi polozkou
                continue
            # - overi datum nebo podminky intervalu
            if first.from_date and (first.to_date < second.from_date or second.to_date < first.from_date):
                # - preskoci zbytek iterace a pokracuje dalsi polozkou
                continue
            # - overi datum nebo podminky intervalu
            if not set(first.weekdays).intersection(second.weekdays) or first.shift_type != second.shift_type and "both" not in {first.shift_type, second.shift_type}:
                # - preskoci zbytek iterace a pokracuje dalsi polozkou
                continue
            # - porovna typ vazby a mnozinu kolegu
            same = first.relation_type == second.relation_type and set(first.colleague_ids) == set(second.colleague_ids)
            # - vybere kolegy ze zakazane vazby
            blocked = set(first.colleague_ids if first.relation_type == "blocked" else second.colleague_ids)
            # - vybere kolegy z pozadovane vazby
            required = set(first.colleague_ids if first.relation_type == "required" else second.colleague_ids)
            # - zjisti, zda zakaz vylucuje vsechny pozadovane kolegy
            conflict = first.enabled and second.enabled and first.relation_type != second.relation_type and required.issubset(blocked)
            # - rozpozna rozpornou aktivaci nebo neslucitelne vazby
            if same and first.enabled != second.enabled or conflict:
                # - odmitne neplatnou operaci nebo vstup
                raise HTTPException(422, "Překrývající se pravidla spolupráce si odporují.")
    # - provede pripraveny sql prikaz
    db.execute(delete(EmployeeQualification).where(EmployeeQualification.employee_id == identifier))
    # - projde nazvy zadanych kvalifikaci
    for name in data.qualifications:
        # - prida zaznam do databazove relace
        db.add(EmployeeQualification(employee_id=identifier, qualification_id=qualification_id(db, name)))
    # - provede pripraveny sql prikaz
    db.execute(delete(EmployeeLink).where(EmployeeLink.employee_id == identifier))
    # - oddelene zpracuje zakazane a pozadovane vazby
    for relation, colleagues in (("blocked", data.blocked_ids), ("required", data.required_ids)):
        # - projde id kolegu daneho typu vazby
        for colleague in colleagues:
            # - prida zaznam do databazove relace
            db.add(EmployeeLink(employee_id=identifier, colleague_id=int(colleague), relation_type=relation))
    # - nahradi overena ulozena pravidla limitu
    replace_limits(db, data.limit_rules, identifier)
    # - vybere id dosavadnich pravidel zamestnance
    rule_ids = select(CooperationRule.id).where(CooperationRule.employee_id == identifier)
    # - provede pripraveny sql prikaz
    db.execute(delete(CooperationMember).where(CooperationMember.rule_id.in_(rule_ids)))
    # - provede pripraveny sql prikaz
    db.execute(delete(CooperationRule).where(CooperationRule.employee_id == identifier))
    # - projde nova overena pravidla spoluprace
    for rule in data.cooperation_rules:
        # - databazovy zaznam pripraveny k ulozeni
        stored = CooperationRule(
            # - employee_id: identifikator prirazeneho zamestnance
            # - rozbali slovnik na pojmenovane argumenty
            # - exclude: pole vynechana pri prevodu modelu
            employee_id=identifier, **rule.model_dump(exclude={"colleague_ids", "weekdays"}),
            # - weekdays_mask: dny tydne jako soucet bitu
            weekdays_mask=sum(1 << day for day in rule.weekdays),
        )
        # - prida zaznam do databazove relace
        db.add(stored)
        # - odesle zmeny, transakci ponecha otevrenou
        db.flush()
        # - projde kolegy prave ukladaneho pravidla
        for colleague in rule.colleague_ids:
            # - prida zaznam do databazove relace
            db.add(CooperationMember(rule_id=stored.id, colleague_id=int(colleague)))
