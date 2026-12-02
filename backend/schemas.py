from pydantic import BaseModel, Field, ConfigDict, EmailStr, StrictInt, StrictStr
from typing import Any, Dict, Optional, List
from datetime import datetime

class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=6, max_length=256)

class UserLogin(BaseModel):
    username: str
    password: str


class LearningContextUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    subject: StrictStr
    path_id: StrictInt

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime

    class Config:
        orm_mode = True

class QuestionCreate(BaseModel):
    title: str
    content: str
    question_type: str
    difficulty: str
    subject: str
    category: Optional[str] = None
    options: Optional[str] = None
    type_config: Optional[str] = None
    answer_config: Optional[str] = None
    correct_answer: str
    explanation: str

class QuestionResponse(BaseModel):
    id: int
    title: str
    content: str
    question_type: str
    difficulty: str
    subject: str
    category: Optional[str] = None
    question_bank_id: Optional[int] = None
    ai_generated: bool = False
    source_topic: Optional[str] = None
    options: Optional[str] = None
    type_config: Optional[str] = None
    answer_config: Optional[str] = None
    created_at: datetime

    class Config:
        orm_mode = True

class QuestionWithAnswer(QuestionResponse):
    correct_answer: str
    explanation: str

class PracticeSubmit(BaseModel):
    question_id: int
    user_answer: str = ""
    answer_data: Optional[Dict[str, Any]] = None
    time_spent: int = 0

class PracticeResponse(BaseModel):
    id: int
    question_id: int
    user_answer: str
    is_correct: Optional[bool] = None
    answer_data: Optional[Dict[str, Any]] = None
    score: Optional[float] = None
    grading_detail: Optional[Dict[str, Any]] = None
    ai_feedback: Optional[str] = None
    ai_analysis: Optional[str] = None
    created_at: datetime

    class Config:
        orm_mode = True


class ReviewTaskCreate(BaseModel):
    user_id: int
    source_type: str
    source_id: str


class ReviewAnswerCheck(BaseModel):
    user_id: int
    user_answer: str = ""
    answer_data: Optional[Dict[str, Any]] = None


class ReviewSubmit(ReviewAnswerCheck):
    rating: str = "mastered"
    time_spent: int = 0

class LearningProgressResponse(BaseModel):
    id: int
    subject: str
    total_questions: int
    correct_count: int
    accuracy_rate: float
    weak_points: Optional[str] = None
    recommendations: Optional[str] = None
    updated_at: datetime

    class Config:
        orm_mode = True
