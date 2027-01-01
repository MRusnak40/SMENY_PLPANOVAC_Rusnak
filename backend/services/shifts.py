"""overene upravy vedouciho a hledani kandidatu vymeny pro zamestnance."""
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import delete, select
# - tridy zaznamu projektovych databazovych tabulek
from models import Assignment, Employee, Schedule, Shift, User
# - typovana schemata vstupu a odpovedi api
from schemas import ShiftResponse, SwapCandidateResponse, ShiftUpdate
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - projektove sluzby obchodnich operaci
from services import data as shared, planning




# ****************************************************************************
# *** vlastni [v09.05 az v09.09] | rucni uprava ***
# otazka: kde vedouci pridava a odebira zamestnance ze smeny?
# - novy seznam prirazeni musi obsahovat aktivni existujici zamestnance.
# - planning.validate_schedule overi cely vysledny rozpis pred potvrzenim.
# ****************************************************************************

# === metoda: update_shift ===
# prirazeni ulozi jen tehdy, pokud cely vysledny rozpis zustane platny.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup shift_id: identifikator smeny; z adresy nebo volajici sluzby
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def update_shift(db: Session, shift_id: int, data: ShiftUpdate, actor: User) -> None:
    # - vyzaduje aktivni ucet vedouciho
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - vybrany databazovy zaznam
    row = db.get(Shift, shift_id)
    # - overi chybejici data
    if row is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Směna nebyla nalezena.")
    # - identifikatory vybranych zamestnancu
    ids = list(map(int, data.employee_ids))
    # - pravidla platna pro aktualni datum
    active = set(db.scalars(select(Employee.user_id).join(User, User.id == Employee.user_id).where(User.is_active.is_(True), User.role == "staff", Employee.user_id.in_(ids))))
    # - odmitne neexistujici nebo neaktivni zamestnance
    if active != set(ids):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(422, "Vyber aktivní existující zaměstnance.")
    # - provede pripraveny sql prikaz
    db.execute(delete(Assignment).where(Assignment.shift_id == shift_id))
    # - projde id nove prirazenych zamestnancu
    for identifier in ids:
        # - prida zaznam do databazove relace
        db.add(Assignment(shift_id=shift_id, employee_id=identifier, assigned_by=actor.id))
    # - odesle zmeny, transakci ponecha otevrenou
    db.flush()
    # - uplatni vsechna aktualni pravidla rozpisu
    planning.validate_schedule(db, row.schedule_id)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()




# ****************************************************************************
# *** vlastni [v10.04, v10.05] | vyhledani vymen ***
# otazka: kde se hledaji jen platne moznosti vymeny?
# - owned_published_shift overi nabizenou vlastni smenu.
# - planning.check_exchange nasimuluje kazdou dvojici a neplatne moznosti vyradi.
# ****************************************************************************

# === metoda: find_swap_candidates ===
# vrati jen prave platne dvojice prijemcu a smen bez zverejneni soukromych pravidel.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup shift_id: identifikator smeny; z adresy nebo volajici sluzby
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def find_swap_candidates(db: Session, shift_id: int, actor: User) -> list[SwapCandidateResponse]:
    # - overeni vlastnictvi zverejnene smeny
    from dependencies import owned_published_shift
    # - vyzaduje aktivni ucet zamestnance
    shared.staff(actor)
    # - overi vlastnictvi a zverejneni nabizene smeny
    owned_published_shift(db, shift_id, actor)
    # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
    people = {int(row.id): row for row in shared.employees(db) if row.active}
    # - pripraveny vystup pro volajiciho
    result = []
    # - projde cizi prirazeni jinych zverejnenych smen
    for target, assignment in db.execute(select(Shift, Assignment).join(
            # - id: identifikator vysledneho zaznamu
            Assignment, Assignment.shift_id == Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
            # - id: identifikator vysledneho zaznamu
            .where(Schedule.status == "published", Shift.id != shift_id, Assignment.employee_id != actor.id)
            # - type: denni nebo nocni typ smeny
            .order_by(Shift.shift_date, Shift.type, Assignment.employee_id)):
        # - pro prvniho kolegu pripravi samostatnou nabidkovou skupinu
        if assignment.employee_id not in people:
            # - preskoci zbytek iterace a pokracuje dalsi polozkou
            continue
        # - zacne chraneny blok s obsluhou chyb nebo uklidem
        try:
            # - overi obe nasimulovane zmeny prirazeni
            planning.check_exchange(db, actor.id, shift_id, assignment.employee_id, target.id)
        # - zachyti odmitnutou http operaci
        except HTTPException as error:
            # - overi aktualni stav postupu
            if error.status_code != 409:
                # - odmitne neplatnou operaci nebo vstup
                raise
            # - preskoci zbytek iterace a pokracuje dalsi polozkou
            continue
        # - identifikatory vybranych zamestnancu
        ids = list(db.scalars(select(Assignment.employee_id).where(Assignment.shift_id == target.id).order_by(Assignment.employee_id)))
        # - prida jednu polozku do seznamu
        result.append(SwapCandidateResponse(employee=people[assignment.employee_id],
                      # - shift: schema obsahujici udaje smeny
                      # - id: identifikator vysledneho zaznamu
                      # - date: kalendarni datum smeny
                      # - type: denni nebo nocni typ smeny
                      # - employee_ids: identifikatory zamestnancu dane smeny
                      shift=ShiftResponse(id=str(target.id), date=target.shift_date, type=target.type, employee_ids=list(map(str, ids)))))
    # - vrati pripraveny vysledek
    return result
