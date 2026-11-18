from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class AssistantQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="Farmer spoken or typed question")
    language_hint: Optional[str] = Field("auto", description="Language hint: 'auto', 'hi', or 'en'")
    session_id: Optional[str] = Field(None, description="Session ID for multi-turn conversation context")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Client-passed context if available")


class AssistantQueryResponse(BaseModel):
    intent: str = Field(..., description="Recognized agricultural intent")
    answer: str = Field(..., description="Concise, farmer-friendly natural language answer")
    response_language: str = Field("hi", description="Language of response: 'hi' or 'en'")
    crop_name: Optional[str] = Field(None, description="Resolved agricultural commodity")
    market_name: Optional[str] = Field(None, description="Resolved APMC market name")
    data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Structured verified data payload")
    clarification_needed: bool = Field(False, description="True if more details are needed from farmer")
    follow_up_prompt: Optional[str] = Field(None, description="Suggested next action or question prompt")
    session_id: str = Field(default="", description="Active session ID for conversation continuity")
