"""skutecna data pracovniho prostoru odfiltrovana pred predanim http routeru."""

# - datumy, casy, pasmo utc a casove rozdily
from datetime import timedelta
# - databazove dotazy a prace s tabulkami
from sqlalchemy import select
# - tridy zaznamu projektovych databazovych tabulek
from models import EmployeeRequest, GenerationJob, PlanningPeriod, Schedule, Swap, SwapCandidate
# - typovana schemata vstupu a odpovedi api
from schemas import PlanningInput, PlanningResponse, WorkspaceResponse
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - tridy zaznamu projektovych databazovych tabulek
from models import User
# - projektove sluzby obchodnich operaci
from services import data as shared




# ****************************************************************************
# *** vlastni [v01.04, v08.06, v11] | nacitani a viditelnost ***
# otazka: kde se pripravi data pro prihlaseneho uzivatele?
# - vedeni vidi konfiguraci a navrhy; personal dostane vlastni pozadavky a zverejnene rozpisy.
# - shared.employees, settings a prevody dto sestavi odpoved.
# - otevreny nesoulad v02.07: verejny seznam dosud vraci kvalifikace a profesni udaje i cizich zamestnancu.
# - v pdf kontroly je tento bod castecny a nezaskrtnuty.
# ****************************************************************************

# === metoda: get_workspace ===
# nacte skutecne zaznamy pracovniho prostoru a podle prihlaseneho uzivatele omezi viditelnost.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def get_workspace(db: Session, actor: User) -> WorkspaceResponse:
    # - vedeni dostane soukromou konfiguraci
    private = actor.role == "manager"
    # - ulozena konfigurace aplikace
    config = shared.settings(db)
    # - vybrane planovaci obdobi z databaze
    period = db.scalar(select(PlanningPeriod).where(PlanningPeriod.is_selected.is_(True)))
    # - ulozene obdobi pouzije vcetne skutecne uzaverky
    if period:
        # - odvodi uzavreni z ulozene uzaverky obdobi
        plan = PlanningResponse(month=period.month.strftime("%Y-%m"), cutoff=period.cutoff_date,
                                # - closed: zda uz uzaverka nastala
                                closed=shared.today() >= period.cutoff_date,
                                # - from_date: zacatek intervalu vcetne
                                # - to_date: konec intervalu vcetne
                                from_date=period.from_date, to_date=period.to_date)
    # - jinak se provede tato nahradni vetev
    else:
        # - neulozeny nahled pouzije kalendar serveru
        month = (shared.today().replace(day=28) + timedelta(days=4)).replace(day=1)
        # - pripravi nahled mesice bez ulozeni
        preview = PlanningInput(month=month.strftime("%Y-%m"))
        # - sestavi uzavreny nahled pro nezvolene obdobi
        plan = PlanningResponse(month=preview.month, from_date=preview.from_date, to_date=preview.to_date,
                                # - cutoff: datum uzaverky pozadavku zamestnancu
                                # - closed: zda uz uzaverka nastala
                                # - days: casovy rozdil zadany ve dnech
                                cutoff=month - timedelta(days=config.cutoff_days if config else 0), closed=True)
    # - pripravi dotaz rozpisu serazeny podle obdobi
    schedules = select(Schedule).order_by(Schedule.period_month.desc(), Schedule.id)
    # - pripravi dotaz pozadavku serazeny podle data
    requests = select(EmployeeRequest).order_by(EmployeeRequest.from_date, EmployeeRequest.id)
    # - pripravi dotaz vymen od nejnovejsich
    swaps = select(Swap).order_by(Swap.id.desc())
    # - zamestnanci omezi pozadavky a nabidky na vlastni
    if not private:
        # - skryje navrhy a cizi pozadavky
        schedules = schedules.where(Schedule.status == "published")
        # - omezi pozadavky na prihlaseneho zamestnance
        requests = requests.where(EmployeeRequest.employee_id == actor.id)
        # - vybere pouze odeslane nebo prijate vlastni nabidky
        swaps = swaps.where((Swap.sender_id == actor.id) | Swap.id.in_(
            # - id: identifikator vysledneho zaznamu
            select(SwapCandidate.swap_id).where(SwapCandidate.recipient_id == actor.id)))
    # - jinak se provede tato nahradni vetev
    else:
        # - vedeni zobrazi pouze prijate vymeny
        swaps = swaps.where(Swap.status == "accepted")
    # - ulozena uloha generovani
    job = db.scalar(select(GenerationJob).order_by(GenerationJob.id.desc()).limit(1)) if private else None
    # - vrati pripraveny vysledek
    return WorkspaceResponse(
        # - employees: seznam viditelnych zamestnancu
        employees=shared.employees(db, private, viewer_id=actor.id),
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        schedules=[shared.schedule_dto(db, row) for row in db.scalars(schedules)],
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        requests=[shared.request_dto(row) for row in db.scalars(requests)],
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        swaps=[shared.swap_dto(db, row, private) for row in db.scalars(swaps)],
        # - settings: ulozena konfigurace planovani
        # - job: udaje aktualniho generovani
        # - planning: vybrane obdobi a uzaverka
        settings=config if private else None, job=shared.job_dto(db, job) if job else None, planning=plan,
    )
