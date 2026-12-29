"""Controller: the turns of a chat."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from .. import providers
from ..models import conversation, message, project, skills
from ..schemas import TurnIn
from ..services import turns
from ..services.chat import Chats, NotAllowed
from ..views import stream

router = APIRouter()


def chats() -> Chats:
    """The service, with the model server that is the chosen one now. A reply stays on it to its end."""
    return Chats(providers.current(), conversation, message, project, skills)


@router.post("/api/conversations/{conv_id}/turns")
async def add_turn(conv_id: str, body: TurnIn,
                   service: Annotated[Chats, Depends(chats)]) -> StreamingResponse:
    """Add a message to a chat, or answer the last one again, and stream the reply.

    Every stream ends with exactly one `done` or `error` event, sent once the reply has been saved.
    """
    try:
        turn = await service.start(conv_id, body)
    except turns.Busy:
        raise HTTPException(409, "This chat is still getting a reply. Stop it, or wait for it.") from None
    except (NotAllowed, turns.NothingToAnswer) as e:
        raise HTTPException(400, str(e)) from None
    except turns.NotFound as e:
        raise HTTPException(404, str(e)) from None
    return stream.answer(turn.listen())


@router.post("/api/conversations/{conv_id}/stop")
async def stop(conv_id: str) -> dict[str, bool]:
    """End the reply that is being written. What there is of it has been saved when this answers."""
    return {"stopped": await turns.stop(conv_id)}
