"""Multi-recipient exchange logic to implement with atomic acceptance."""

from sqlalchemy.orm import Session

from models import User
from schemas import SwapCreate, SwapRespond


def create_swap(db: Session, data: SwapCreate, actor: User) -> None:
    """Revalidate all candidates and store one offer plus ordered candidate rows.

    Preserve each recipient/target pair, reject duplicate recipients and save
    no candidate that violates current ownership, publication or planning rules.
    """
    raise NotImplementedError("services.swaps.create_swap")


def respond_swap(db: Session, swap_id: int, data: SwapRespond, actor: User) -> None:
    """Lock offer/candidates and both shifts before checking their CURRENT state.

    Accept only a pending eligible candidate; revalidate via planning.validate_swap,
    swap assignments and mark the winning/other candidates and offer in ONE commit.
    Reject only the actor's candidate, keeping ordering/history intact. Mark the
    offer rejected only when all candidates declined. A sender may cancel a
    pending offer. Set resolution/response timestamps; never accept twice.
    """
    raise NotImplementedError("services.swaps.respond_swap")
