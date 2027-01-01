"""zverejneni pouziva stejna pravidla planovani jako generovani a vymeny."""
# - datumy, casy, pasmo utc a casove rozdily
from datetime import UTC, datetime
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import select, update
# - tridy zaznamu projektovych databazovych tabulek
from models import Schedule, User
# - tridy zaznamu projektovych databazovych tabulek
from models import PlanningPeriod, Shift
# - typovana schemata vstupu a odpovedi api
from schemas import PlanningInput
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - projektove sluzby obchodnich operaci
from services import data as shared, planning




# ****************************************************************************
# *** vlastni [v09.09, v09.10] | zverejneni ***
# otazka: kde se schvali rozpis a zpristupni personalu?
# - planning.validate_schedule overi aktualni pravidla.
# - odmitne prekryv jinych publikovanych obdobi a v danem obdobi ponecha jedine zverejneni.
# ****************************************************************************

# === metoda: publish_schedule ===
# overi a zverejni jeden rozpis jako jediny zverejneny v danem obdobi.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup schedule_id: identifikator rozpisu; preda jej router nebo sluzba
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def publish_schedule(db: Session, schedule_id: int, actor: User) -> None:
    # - vyzaduje aktivni ucet vedouciho
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - vybrany databazovy zaznam
    row = db.scalar(select(Schedule).where(Schedule.id == schedule_id).with_for_update().execution_options(populate_existing=True))
    # - overi chybejici data
    if row is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Rozpis nebyl nalezen.")
    # - odmitne prekryvajici se samostatne zverejnene intervaly.
    period = db.get(PlanningPeriod, row.period_month)
    # - overi a sjednoti hranice obdobi rozpisu
    bounds = PlanningInput(month=row.period_month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
    # - vyhleda zverejnenou smenu jineho prekryvajiciho se obdobi
    overlapping = db.scalar(select(Shift.id).join(Schedule, Schedule.id == Shift.schedule_id)
        # - textova hodnota zapsana primo v kodu
        .where(Schedule.status == "published", Schedule.period_month != row.period_month,
               # - pevna hodnota pouzita v teto operaci
               Shift.shift_date >= bounds.from_date, Shift.shift_date <= bounds.to_date).limit(1))
    # - nalezeny prekryv zabrani zverejneni rozpisu
    if overlapping is not None:
        # - vrati konflikt kvuli prekryvajicimu se zverejneni
        raise HTTPException(409, "Období se překrývá s jiným zveřejněným rozpisem.")
    # - uplatni vsechna aktualni pravidla rozpisu
    planning.validate_schedule(db, schedule_id)
    # - provede pripraveny sql prikaz
    db.execute(update(Schedule).where(Schedule.period_month == row.period_month, Schedule.id != row.id,
                                     # - status: aktualni stav zaznamu
                                     # - published_by: identifikator zverejnujiciho vedouciho
                                     # - published_at: cas zverejneni rozpisu
                                     Schedule.status == "published").values(status="draft", published_by=None, published_at=None))
    # - uvolni predchozi jedinecne zverejneni
    db.flush()
    # - ulozi zverejneni, vedouciho a cas zaroven
    row.status, row.published_by, row.published_at = "published", actor.id, datetime.now(UTC)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
