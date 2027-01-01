"""Multi-recipient exchange logic to implement with atomic acceptance."""
# - Inputs: Supplied by calling router.
# - NotImplementedError: Unfinished operation returns HTTP 501.

# - Database models, sessions, and queries.
from sqlalchemy.orm import Session

# - Project database table classes.
from models import User
# - Project input and response schemas.
from schemas import SwapCreate, SwapRespond


# === Method: create_swap ===
# Unfinished: creates a shift exchange offer with recipient and target pairs.
# Input db: Open session passed by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def create_swap(db: Session, data: SwapCreate, actor: User) -> None:
    """Revalidate all candidates and store one offer plus ordered candidate rows.

    Preserve each recipient/target pair, reject duplicate recipients and save
    no candidate that violates current ownership, publication or planning rules.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.swaps.create_swap")


# === Method: respond_swap ===
# Unfinished: processes one recipient response or sender cancellation.
# Input db: Open session passed by caller.
# Input swap_id: Record ID supplied by caller.
# Input data: Validated input from caller or FastAPI.
# Input actor: Authenticated account from calling router.
# Returns: None.
def respond_swap(db: Session, swap_id: int, data: SwapRespond, actor: User) -> None:
    """Lock offer/candidates and both shifts before checking their CURRENT state.

    Accept only a pending eligible candidate; revalidate via planning.validate_swap,
    swap assignments and mark the winning/other candidates and offer in ONE commit.
    Reject only the actor's candidate, keeping ordering/history intact. Mark the
    offer rejected only when all candidates declined. A sender may cancel a
    pending offer. Set resolution/response timestamps; never accept twice.
    """
    # - Stop: service implementation still missing.
    raise NotImplementedError("services.swaps.respond_swap")
