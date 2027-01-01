"""ukladani pozadavku, vlastnictvi, kontrola uzaverky a zmeny stavu posouzeni."""

# - datumy, casy, pasmo utc a casove rozdily
from datetime import UTC, datetime
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import select
# - tridy zaznamu projektovych databazovych tabulek
from models import Employee, EmployeeRequest, PlanningPeriod, User
# - typovana schemata vstupu a odpovedi api
from schemas import RequestCreate, RequestResponse, RequestPatch, RequestDecision
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - projektove sluzby obchodnich operaci
from services import data as shared




# ****************************************************************************
# *** povinne [p03] a vlastni [v09.03] | vlastnictvi a uzaverka ***
# otazka: kde se zakaze zamestnanci menit pozadavky po uzaverce?
# - kontroluje vlastnika, aktivni ucet, vybrane obdobi a datum uzaverky.
# - vedouci ma opravneni k oprave i po uzaverce.
# ****************************************************************************

# === metoda: check_target ===
# pred ulozenim pozadavku overi vlastnictvi a zvolene obdobi.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def check_target(db, data, actor):
    # - overi chybejici data
    if not data.employee_id or db.get(Employee, int(data.employee_id)) is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(422, "Vyber existujícího zaměstnance.")
    # - overi chybejici data
    if data.colleague_id and db.get(Employee, int(data.colleague_id)) is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(422, "Vybraný kolega neexistuje.")
    # - overi roli prihlaseneho uctu
    if actor.role == "staff":
        # - vyzaduje aktivni ucet zamestnance
        shared.staff(actor)
        # - nedovoli zamestnanci zalozit cizi pozadavek
        if int(data.employee_id) != actor.id:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(403, "Můžeš měnit pouze vlastní požadavky.")
        # - vybrane planovaci obdobi z databaze
        period = db.scalar(select(PlanningPeriod).where(PlanningPeriod.is_selected.is_(True)))
        # - overi chybejici data
        if period is None:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(409, "Vedení musí nejprve vybrat plánovací období.")
        # - overi datum nebo podminky intervalu
        if shared.today() >= period.cutoff_date:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(403, "Uzávěrka požadavků již proběhla.")
        # - typovana schemata vstupu a odpovedi api
        from schemas import PlanningInput
        # - platny interval pravidla vcetne kraju
        bounds = PlanningInput(month=period.month.strftime("%Y-%m"), from_date=period.from_date, to_date=period.to_date)
        # - overi datum nebo podminky intervalu
        if data.from_date < bounds.from_date or data.to_date > bounds.to_date:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(422, "Požadavek musí patřit do vybraného období.")
    # - jinak se provede tato nahradni vetev
    else:
        # - vyzaduje aktivni ucet vedouciho
        shared.manager(actor)


# === metoda: apply ===
# zkopiruje overene hodnoty pozadavku do databazoveho zaznamu.
# vstup row: ulozeny zaznam; nacte jej a preda volajici
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
def apply(row, data):
    # - zkopiruje overena pole obdobi, stavu a opakovani
    for key in ("from_date", "to_date", "shift_type", "status", "recurring", "recurring_days"):
        # - zkopiruje atribut podle jeho nazvu
        setattr(row, key, getattr(data, key))
    # - prevede nazev pozadavku na databazovy druh
    row.kind = shared.REQUEST_KINDS[data.request_type]
    # - prevede textove id zamestnance na cislo
    row.employee_id = int(data.employee_id)
    # - ulozi id kolegy, nebo chybejici hodnotu
    row.colleague_id = int(data.colleague_id) if data.colleague_id else None




# ****************************************************************************
# *** povinne [p03] | ulozeni pozadavku ***
# otazka: kde se ulozi dostupnost, dovolena a preference?
# - check_target overi vlastnictvi a obdobi.
# - apply prevede overeny druh a pole do databazoveho zaznamu.
# - submit_requests nasledne zmeni vlastni navrhy na odeslane pozadavky.
# ****************************************************************************

# === metoda: create_request ===
# po overeni vlastnictvi a uzaverky vytvori jeden pozadavek.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def create_request(db: Session, data: RequestCreate, actor: User) -> RequestResponse:
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - overi roli prihlaseneho uctu
    if actor.role == "staff":
        # - odmitne vylozene zadaneho jineho vlastnika
        if data.employee_id is not None and data.employee_id != str(actor.id):
            # - vrati zakaz vytvareni cizich pozadavku
            raise HTTPException(403, "Můžeš vytvářet pouze vlastní požadavky.")
        # - zamestnanci vynuti vlastnictvi a rozepsany stav
        data = data.model_copy(update={"employee_id": str(actor.id), "status": "draft"})
    # - overi vlastnictvi a uzaverku zamestnance
    check_target(db, data, actor)
    # - vybrany databazovy zaznam
    row = EmployeeRequest()
    # - prevede overene schema do noveho zaznamu
    apply(row, data)
    # - overi aktualni stav postupu
    if actor.role == "manager" and data.status in {"approved", "rejected"}:
        # - zapise vedouciho a cas posouzeni
        row.reviewed_by, row.reviewed_at = actor.id, datetime.now(UTC)
    # - prida zaznam do databazove relace
    db.add(row)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
    # - vrati pripraveny vysledek
    return shared.request_dto(row)


# === metoda: update_request ===
# slouci dodana pole a pred ulozenim znovu overi cely pozadavek.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup request_id: identifikator pozadavku; pochazi z cesty v adrese
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def update_request(db: Session, request_id: int, data: RequestPatch, actor: User) -> RequestResponse:
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - vybrany databazovy zaznam
    row = db.scalar(select(EmployeeRequest).where(EmployeeRequest.id == request_id).with_for_update().execution_options(populate_existing=True))
    # - overi chybejici data
    if row is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - overi roli prihlaseneho uctu
    if actor.role == "staff" and row.employee_id != actor.id:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(403, "Tento požadavek nemůžeš upravit.")
    # - overi roli prihlaseneho uctu
    if actor.role == "staff":
        # - zabrani presunu uzavreneho pozadavku do budoucna
        check_target(db, shared.request_dto(row), actor)
    # - pouze vylozene dodana pole aktualizace
    changes = data.model_dump(exclude_unset=True)
    # - odmitne pokus zmenit vlastnika existujiciho pozadavku
    if changes.get("employee_id", str(row.employee_id)) != str(row.employee_id):
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(403, "Vlastníka požadavku nelze změnit.")
    # - overi roli prihlaseneho uctu
    if actor.role == "staff":
        # - zamestnaneckou upravu vrati do rozepsaneho stavu
        changes["status"] = "draft"
    # - znovu overena uplna data pozadavku
    merged = shared.validated(RequestCreate, {**shared.request_dto(row).model_dump(exclude={"id", "reviewed_by", "reviewed_at"}), **changes})
    # - overi vlastnictvi a uzaverku zamestnance
    check_target(db, merged, actor)
    # - zapise znovu overena sloucena data pozadavku
    apply(row, merged)
    # - eviduje posuzujiciho jen pri rozhodnuti vedouciho
    row.reviewed_by = actor.id if actor.role == "manager" and merged.status in {"approved", "rejected"} else None
    # - doplnuje cas pouze pri existujicim posouzeni
    row.reviewed_at = datetime.now(UTC) if row.reviewed_by else None
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
    # - vrati pripraveny vysledek
    return shared.request_dto(row)


# === metoda: decide_request ===
# ulozi rozhodnuti vedouciho a zachova udaje o posouzeni.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup request_id: identifikator pozadavku; pochazi z cesty v adrese
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def decide_request(db: Session, request_id: int, data: RequestDecision, actor: User) -> None:
    # - vyzaduje aktivni ucet vedouciho
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - vybrany databazovy zaznam
    row = db.get(EmployeeRequest, request_id)
    # - overi chybejici data
    if row is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Požadavek nebyl nalezen.")
    # - ulozi rozhodnuti, vedouciho a aktualni cas
    row.status, row.reviewed_by, row.reviewed_at = data.status, actor.id, datetime.now(UTC)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()


# === metoda: submit_requests ===
# pred uzaverkou odesle vsechny platne vlastni navrhy v jedne transakci.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def submit_requests(db: Session, actor: User) -> None:
    # - vyzaduje aktivni ucet zamestnance
    shared.staff(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - radky vracene databazi
    rows = list(db.scalars(select(EmployeeRequest).where(EmployeeRequest.employee_id == actor.id, EmployeeRequest.status == "draft")))
    # - nejprve overi vsechny odesilane pozadavky
    for row in rows:
        # - overi vlastnictvi a uzaverku zamestnance
        check_target(db, shared.request_dto(row), actor)
    # - teprve potom upravi vsechny overene pozadavky
    for row in rows:
        # - oznaci odeslany pozadavek a cas odeslani
        row.status, row.submitted_at = "pending", datetime.now(UTC)
    # - oznaci vstupy aktivnich vypoctu jako zastarale
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
