from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.assistant import AssistantQueryRequest, AssistantQueryResponse
from app.services.assistant_service import AgriculturalVoiceAssistantService

router = APIRouter(prefix="/assistant", tags=["Voice Assistant"])


@router.post(
    "/query",
    response_model=AssistantQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Process conversational voice or text query in Hindi or English",
)
def query_assistant(
    request: AssistantQueryRequest,
    db: Session = Depends(get_db),
):
    """
    Interprets natural language Hindi and English speech/text questions from Indian farmers,
    extracts agricultural intent and parameters, queries genuine database records and ML pipelines,
    and returns verified, explainable decision-support answers.
    """
    try:
        service = AgriculturalVoiceAssistantService(db)
        return service.process_query(request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Assistant processing error: {str(e)}",
        )
