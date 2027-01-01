"""vymeny smen s vice prijemci ulozene zaroven a znovu overene podle aktualnich pravidel."""

# - datumy, casy, pasmo utc a casove rozdily
from datetime import UTC, datetime
# - http chyby a obsluha weboveho rozhrani
from fastapi import HTTPException
# - databazove dotazy a prace s tabulkami
from sqlalchemy import select
# - tridy zaznamu projektovych databazovych tabulek
from models import Swap, SwapCandidate, User
# - databazove relace a jejich vytvareni
from sqlalchemy.orm import Session
# - typovana schemata vstupu a odpovedi api
from schemas import SwapCreate, SwapRespond
# - projektove sluzby obchodnich operaci
from services import data as shared, planning




# ****************************************************************************
# *** povinna originalni funkce [p10.01] | vlastni vymeny [v10] ***
# otazka: kde je funkce pridana nad zakladni zadani?
# - vymena smen plni pozadavek alespon jedne uzitecne originalni funkce.
# - planning.check_exchange overi kazdou dvojici prijemce a cilove smeny.
# - vsechny kandidaty ulozi ve stejnem poradi; originalitu proti spoluzakum musi potvrdit vyucujici.
# ****************************************************************************

# === metoda: create_swap ===
# overi kazdou vybranou dvojici a ulozi celou nabidku zaroven.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def create_swap(db: Session, data: SwapCreate, actor: User) -> None:
    # - overeni vlastnictvi zverejnene smeny
    from dependencies import owned_published_shift
    # - vyzaduje aktivni ucet zamestnance
    shared.staff(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - prevede identifikator nabizene smeny na cislo
    offered = int(data.offered_shift_id)
    # - overi vlastni smenu ve zverejnenem rozpisu
    owned_published_shift(db, offered, actor)
    # - nejprve overi kazdou vybranou dvojici vymeny
    for candidate in data.candidates:
        # - overi obe nasimulovane zmeny prirazeni
        planning.check_exchange(db, actor.id, offered, int(candidate.employee_id), int(candidate.shift_id))
    # - vybrany databazovy zaznam
    row = Swap(sender_id=actor.id, offered_shift_id=offered, status="pending")
    # - prida zaznam do databazove relace
    db.add(row)
    # - odesle zmeny, transakci ponecha otevrenou
    db.flush()
    # - potom ulozi kandidaty vcetne jejich poradi
    for position, candidate in enumerate(data.candidates):
        # - prida zaznam do databazove relace
        db.add(SwapCandidate(swap_id=row.id, position=position, recipient_id=int(candidate.employee_id),
                             # - target_shift_id: identifikator cilove smeny vymeny
                             # - status: aktualni stav zaznamu
                             target_shift_id=int(candidate.shift_id), status="pending"))
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()




# ****************************************************************************
# *** vlastni [v10.10 az v10.15] | prijeti v jedne transakci ***
# otazka: kde se zabrani dvojimu prijeti a castecne vymene?
# - advisory zamek a with_for_update seradi soubezne odpovedi.
# - planning.check_exchange znovu overi aktualni pravidla obou zamestnancu.
# - obe prirazeni, stav nabidky a stavy kandidatu ulozi jediny db.commit.
# ****************************************************************************

# === metoda: respond_swap ===
# prijme vymenu nejvyse jednou a ulozi obe zmenena prirazeni v jedne transakci.
# vstup db: otevrena databazova relace; preda ji volajici sluzba nebo router
# vstup swap_id: identifikator nabidky vymeny; z adresy nebo volajiciho
# vstup data: overeny vstupni model; vytvori jej router nebo volajici
# vstup actor: prihlaseny ucet; preda jej router po overeni relace
def respond_swap(db: Session, swap_id: int, data: SwapRespond, actor: User) -> None:
    # - vyzaduje aktivni ucet zamestnance
    shared.staff(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - ulozena nabidka vymeny
    offer = db.scalar(select(Swap).where(Swap.id == swap_id).with_for_update().execution_options(populate_existing=True))
    # - overi chybejici data
    if offer is None:
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(404, "Žádost o výměnu nebyla nalezena.")
    # - overi aktualni stav postupu
    if offer.status != "pending":
        # - odmitne neplatnou operaci nebo vstup
        raise HTTPException(409, "Žádost již byla vyřízena.")
    # - nacte a zamkne aktualni kandidaty v ulozenem poradi
    candidates = list(db.scalars(select(SwapCandidate).where(SwapCandidate.swap_id == swap_id)
                                 # - populate_existing: obnovi i drive nactene objekty
                                 .order_by(SwapCandidate.position).with_for_update().execution_options(populate_existing=True)))
    # - aktualni cas v utc
    now = datetime.now(UTC)
    # - zruseni nabidky zpracuje oddelene od odpovedi
    if data.action == "cancel":
        # - zruseni povoli jen puvodnimu odesilateli
        if offer.sender_id != actor.id:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(403, "Zrušit žádost může jen její odesílatel.")
        # - ulozi zruseni nabidky a cas uzavreni
        offer.status, offer.resolved_at = "cancelled", now
        # - pri zruseni projde vsechny prijemce nabidky
        for candidate in candidates:
            # - overi aktualni stav postupu
            if candidate.status == "pending":
                # - ulozi zruseni kandidata a cas odpovedi
                candidate.status, candidate.responded_at = "cancelled", now
    # - jinak se provede tato nahradni vetev
    else:
        # - kandidat prirazeni zamestnancu ke smenam
        candidate = next((c for c in candidates if c.recipient_id == actor.id), None)
        # - overi chybejici data
        if candidate is None:
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(403, "Nejsi adresátem žádosti.")
        # - overi aktualni stav postupu
        if candidate.status != "pending":
            # - odmitne neplatnou operaci nebo vstup
            raise HTTPException(409, "Na žádost už jsi odpověděl.")
        # - prijeti nabidky provede obe zmeny prirazeni
        if data.action == "accept":
            # - po ziskani zamku transakce znovu overi
            first, second = planning.check_exchange(db, offer.sender_id, offer.offered_shift_id,
                                                     # - target_shift_id: identifikator cilove smeny vymeny
                                                     candidate.recipient_id, candidate.target_shift_id)
            # - v obou smenach navzajem vymeni zamestnance
            first.employee_id, second.employee_id = candidate.recipient_id, offer.sender_id
            # - u obou zmen zaznamena jednajiciho uzivatele
            first.assigned_by = second.assigned_by = actor.id
            # - oznaci kandidata za prijateho a ulozi cas
            candidate.status, candidate.responded_at = "accepted", now
            # - oznaci celou nabidku za prijatou a uzavrenou
            offer.status, offer.resolved_at = "accepted", now
            # - po prijeti projde ostatni kandidaty
            for other in candidates:
                # - overi aktualni stav postupu
                if other.id != candidate.id and other.status == "pending":
                    # - zbyle prijemce zrusi po uspesnem prijeti
                    other.status, other.responded_at = "cancelled", now
            # - oznaci vstupy aktivnich vypoctu jako zastarale
            shared.stale(db)
        # - jinak se provede tato nahradni vetev
        else:
            # - ulozi odmitnuti kandidata a cas odpovedi
            candidate.status, candidate.responded_at = "rejected", now
            # - overi aktualni stav postupu
            if all(c.status != "pending" for c in candidates):
                # - uzavre nabidku jako odmitnutou s casem
                offer.status, offer.resolved_at = "rejected", now
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
