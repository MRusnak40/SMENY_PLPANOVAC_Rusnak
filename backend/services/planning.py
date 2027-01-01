"""vyber planovacich obdobi a sdilena validace rozpisu podle databazovych dat."""

# - datumy, casy, pasmo utc a casove rozdily
from datetime import timedelta
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import select, update
# - tridy zaznamu projektovych databazovych tabulek
from models import Assignment, GenerationJob, PlanningPeriod, Schedule, Shift, Swap, SwapCandidate
# - typovana schemata vstupu a odpovedi api
from schemas import PlanningInput, PlanningResponse
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - tridy zaznamu projektovych databazovych tabulek
from models import User
# - projektove sluzby obchodnich operaci
from services import data as shared
# - pravidla a prenositelne vetve hledani rozpisu
from services.rules import Rules




# ****************************************************************************
# *** povinne [p04.01] | vyber obdobi ***
# otazka: kde se vybira mesic nebo vlastni interval?
# - vstupni schema overi hranice intervalu.
# - ulozene pouzite obdobi nelze potichu zmenit; uzaverka se odvozuje z nastaveni.
# ****************************************************************************

# === metoda: select_period ===
# ulozi vybrane obdobi bez zmeny dat jiz pouzitych vypoctem.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def select_period(db: Session, data: PlanningInput, actor: User) -> PlanningResponse:
    # - vyzaduje aktivni ucet vedouciho
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - ulozena konfigurace aplikace
    config = shared.settings(db)
    # - overi chybejici data
    if config is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Nejprve ulož nastavení plánování.")
    # - odvodi klic mesice z prvniho dne intervalu
    month = data.from_date.replace(day=1)
    # - vybrany databazovy zaznam
    row = db.get(PlanningPeriod, month)
    # - existujici obdobi upravi misto vytvoreni dalsiho
    if row:
        # - aktualni ulozene udaje zamestnance
        current = PlanningInput(month=data.month, from_date=row.from_date, to_date=row.to_date)
        # - porovna puvodni a nove hranice obdobi
        changed = (current.from_date, current.to_date) != (data.from_date, data.to_date)
        # - zjisti, zda obdobi uz pouziva rozpis nebo vypocet
        used = db.scalar(select(Schedule.id).where(Schedule.period_month == month).limit(1)) or db.scalar(select(GenerationJob.id).where(GenerationJob.period_month == month).limit(1))
        # - odmitne zmenu hranic jiz pouziteho obdobi
        if changed and used:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(409, "Období používaného rozpisu nebo výpočtu nelze změnit.")
        # - uzaverku upravi jen pri zmene hranic
        if changed:
            # - vypocita uzaverku odectenim nastaveneho poctu dnu
            row.cutoff_date = data.from_date - timedelta(days=config.cutoff_days)
    # - jinak se provede tato nahradni vetev
    else:
        # - vybrany databazovy zaznam
        row = PlanningPeriod(month=month, cutoff_date=data.from_date - timedelta(days=config.cutoff_days))
        # - prida zaznam do databazove relace
        db.add(row)
    # - pred upravou jedinecneho indexu zrusi vyber
    db.execute(update(PlanningPeriod).values(is_selected=False))
    # - odesle zmeny, transakci ponecha otevrenou
    db.flush()
    # - zapise hranice obdobi a priznak vyberu
    row.from_date, row.to_date, row.is_selected = data.from_date, data.to_date, True
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
    # - vrati pripraveny vysledek
    return PlanningResponse(month=data.month, from_date=row.from_date, to_date=row.to_date,
                            # - cutoff: datum uzaverky pozadavku zamestnancu
                            # - closed: zda uz uzaverka nastala
                            cutoff=row.cutoff_date, closed=shared.today() >= row.cutoff_date)




# ****************************************************************************
# *** povinne [p05.01, p07.05] | zmrazeni vstupu ***
# otazka: odkud vypocet dostane sve vstupy?
# - shared.settings nacte konfiguraci; shared.employees nacte zamestnance a osobni pravidla.
# - pozadavky se vyberou podle prekryvu obdobi; kontext doplni okolni zverejnene smeny.
# - vysledek je serializovatelny snimek predany procesum bez databazove relace.
# ****************************************************************************

# === metoda: snapshot ===
# vytvori snimek skutecne konfigurace a pozadavku pro interval vcetne obou kraju.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup period: ulozene planovaci obdobi; nacte je volajici
def snapshot(db, period):
    # - tridy zaznamu projektovych databazovych tabulek
    from models import EmployeeRequest
    # - ulozena konfigurace aplikace
    config = shared.settings(db)
    # - overi chybejici data
    if config is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Nejprve ulož nastavení plánování.")
    # - platny interval pravidla vcetne kraju
    bounds = PlanningInput(month=period.month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    dates = [bounds.from_date + timedelta(days=index) for index in range((bounds.to_date - bounds.from_date).days + 1)]
    # - vrati pripraveny vysledek
    # - zahrne historii sousednich zverejnenych smen
    context = {}
    # - nacte okolni zverejnene smeny do kontextu
    neighboring = db.execute(select(Shift.id, Shift.shift_date, Shift.type, Assignment.employee_id)
        # - id: identifikator vysledneho zaznamu
        .join(Assignment, Assignment.shift_id == Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
        # - textova hodnota zapsana primo v kodu
        .where(Schedule.status == "published", Schedule.period_month != period.month,
               # - days: casovy rozdil zadany ve dnech
               Shift.shift_date >= bounds.from_date - timedelta(days=366),
               # - days: casovy rozdil zadany ve dnech
               Shift.shift_date <= bounds.to_date + timedelta(days=366),
               # - to_date: konec intervalu vcetne
               (Shift.shift_date < bounds.from_date) | (Shift.shift_date > bounds.to_date)))
    # - projde id smeny, datum, typ a zamestnance
    for identifier, day, kind, employee in neighboring:
        # - slozi klic z id smeny, data a typu
        key = (identifier, day, kind)
        # - pro novou okolni smenu zalozi prazdny kontext
        context.setdefault(key, dict(shiftId=str(identifier), date=day.isoformat(), type=kind, employeeIds=[]))
        # - prida zamestnance k odpovidajici okolni smene
        context[key]["employeeIds"].append(str(employee))
    # - vrati snimek skutecnych dat v serializovatelnem tvaru
    return dict(period={"from": bounds.from_date.isoformat(), "to": bounds.to_date.isoformat()},
                # - context: zverejnena prirazeni v okolnich obdobich
                context=list(context.values()),
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                dates=[day.isoformat() for day in dates],
                # - settings: ulozena konfigurace planovani
                # - mode: rezim generovani nebo prevodu dat
                # - by_alias: pouzije vnejsi nazvy poli api
                settings=config.model_dump(mode="json", by_alias=True),
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                employees=[e.model_dump(mode="json", by_alias=True) for e in shared.employees(db, True)],
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                requests=[shared.request_dto(r).model_dump(mode="json", by_alias=True) for r in db.scalars(
                    # - to_date: konec intervalu vcetne
                    select(EmployeeRequest).where(EmployeeRequest.from_date <= bounds.to_date, EmployeeRequest.to_date >= bounds.from_date))])


# === metoda: assignments ===
# nacte identifikatory prirazeni a zachova i ulozene prazdne smeny.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup schedule_id: identifikator rozpisu; preda jej router nebo sluzba
def assignments(db, schedule_id):
    # - radky vracene databazi
    rows = db.execute(select(Shift.shift_date, Shift.type, Assignment.employee_id).outerjoin(
        # - id: identifikator vysledneho zaznamu
        Assignment, Assignment.shift_id == Shift.id).where(Shift.schedule_id == schedule_id)).all()
    # - kandidat prirazeni zamestnancu ke smenam
    candidate = {}
    # - projde radky skutecnych prirazeni
    for day, kind, identifier in rows:
        # - vytvori chybejici prazdnou kolekci
        candidate.setdefault((day, kind), [])
        # - overi chybejici data
        if identifier is not None:
            # - prida jednu polozku do seznamu
            candidate[day, kind].append(identifier)
    # - vrati pripraveny vysledek
    return candidate


# === metoda: validate_schedule ===
# overi cely rozpis proti aktualne ulozenym pravidlum planovani.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup schedule_id: identifikator rozpisu; preda jej router nebo sluzba
def validate_schedule(db: Session, schedule_id: int) -> None:
    # - vybrany databazovy zaznam
    row = db.get(Schedule, schedule_id)
    # - overi chybejici data
    if row is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    # - sestavi pravidla z aktualnich ulozenych vstupu
    engine = Rules(snapshot(db, db.get(PlanningPeriod, row.period_month)))
    # - odmitne cely rozpis porusujici aktualni pravidla
    if not engine.valid(assignments(db, row.id)):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Rozpis porušuje obsazení, dostupnost nebo aktivní pravidla.")




# ****************************************************************************
# *** vlastni [v10.05, v10.13] | overeni vymeny ***
# otazka: kde se znovu overi oba zamestnanci a obe smeny?
# - simuluje obe zmeny v dotcenych rozpisech i okolnim kontextu.
# - rules.py -> valid pouzije stejna pravidla jako pri generovani.
# - skutecne ulozeni obou zmen provadi swaps.respond_swap.
# ****************************************************************************

# === metoda: check_exchange ===
# pred prijetim vymeny nasimuluje obe zmeny prirazeni.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup sender: identifikator odesilatele nabidky; ze sluzby vymen
# vstup offered: identifikator nabizene smeny; ze sluzby vymen
# vstup recipient: identifikator prijemce nabidky; ze sluzby vymen
# vstup target: identifikator cilove smeny; ze sluzby vymen
def check_exchange(db, sender, offered, recipient, target):
    # - nacte obe smeny ucastnici se vymeny
    first, second = db.get(Shift, offered), db.get(Shift, target)
    # - overi chybejici data
    if first is None or second is None or offered == target or sender == recipient:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Neplatná dvojice pro výměnu.")
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    schedules = [db.get(Schedule, identifier) for identifier in sorted({first.schedule_id, second.schedule_id})]
    # - overi aktualni stav postupu
    if any(row.status != "published" for row in schedules):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Vyměnit lze jen směny zveřejněného rozpisu.")
    # - obe prirazeni ucastnici se vymeny
    pair = []
    # - overi obe dvojice smeny a zamestnance
    for shift_id, employee_id in ((offered, sender), (target, recipient)):
        # - vybrany databazovy zaznam
        row = db.scalar(select(Assignment).where(Assignment.shift_id == shift_id, Assignment.employee_id == employee_id))
        # - overi chybejici data
        if row is None:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(409, "Přiřazení směn se mezitím změnilo.")
        # - prida jednu polozku do seznamu
        pair.append(row)
    # - zkontroluje kazdy dotceny rozpis vymeny
    for schedule in schedules:
        # - kandidat prirazeni zamestnancu ke smenam
        candidate = assignments(db, schedule.id)
        # - nasimuluje odchod a prichod v obou smenach
        for shift, previous, following in ((first, sender, recipient), (second, recipient, sender)):
            # - rozlisi smenu uvnitr kontrolovaneho rozpisu
            if shift.schedule_id == schedule.id:
                # - identifikatory vybranych zamestnancu
                ids = candidate[shift.shift_date, shift.type]
                # - odmitne druhe prirazeni stejneho zamestnance
                if following in ids:
                    # - odmitne neplatnou operaci nebo vstup
                    raise HTTPException(409, "Zaměstnanec už na cílové směně pracuje.")
                # - pri simulaci odebere puvodniho zamestnance
                ids.remove(previous)
                # - prida jednu polozku do seznamu
                ids.append(following)
        # - overi datum nebo podminky intervalu
        # - nasimuluje i zmeny kontextu sousednich obdobi
        frozen = snapshot(db, db.get(PlanningPeriod, schedule.period_month))
        # - projde take ulozeny okolni kontext
        for context in frozen["context"]:
            # - projde obe zmeny pro okolni kontext
            for shift, previous, following in ((first, sender, recipient), (second, recipient, sender)):
                # - najde odpovidajici smenu v okolnim kontextu
                if context["shiftId"] == str(shift.id):
                    # - odebere puvodniho zamestnance z okolniho kontextu
                    context["employeeIds"].remove(str(previous))
                    # - prida budouciho zamestnance do okolniho kontextu
                    context["employeeIds"].append(str(following))
        # - odmitne neplatny vysledek simulovane vymeny
        if not Rules(frozen).valid(candidate):
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(409, "Výměna porušuje aktuální plánovací pravidla.")
    # - vrati pripraveny vysledek
    return pair


# === metoda: validate_swap ===
# nacte ulozenou nabidku a overi vybranou dvojici prijemce a smeny.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup swap_id: identifikator nabidky vymeny; z adresy nebo volajiciho
# vstup candidate_id: identifikator kandidata nabidky; preda jej volajici
def validate_swap(db: Session, swap_id: int, candidate_id: int) -> None:
    # - nacte nabidku a zvoleneho kandidata
    offer, candidate = db.get(Swap, swap_id), db.get(SwapCandidate, candidate_id)
    # - overi chybejici data
    if offer is None or candidate is None or candidate.swap_id != swap_id:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Výměna nebyla nalezena.")
    # - overi obe nasimulovane zmeny prirazeni
    check_exchange(db, offer.sender_id, offer.offered_shift_id, candidate.recipient_id, candidate.target_shift_id)
