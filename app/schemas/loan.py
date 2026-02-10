from pydantic import BaseModel, Field
from typing import Optional


class ExtractedLoanData(BaseModel):
    applicant_name: Optional[str] = Field(None, description="Full name of the applicant")
    occupation: Optional[str] = Field(None, description="What they do for a living")
    occupation_detail: Optional[str] = Field(None, description="More detail about their work")
    amount_requested: Optional[float] = Field(None, description="Loan amount requested")
    amount_currency: str = Field("MXN", description="Currency code")
    loan_purpose: Optional[str] = Field(None, description="What the money is for")
    loan_purpose_category: Optional[str] = Field(
        None, description="Category: negocio, emergencia, personal, educacion, salud, otro"
    )
    repayment_plan: Optional[str] = Field(None, description="How they plan to repay")
    repayment_period_days: Optional[int] = Field(None, description="Estimated repayment period in days")
    monthly_income_estimate: Optional[float] = Field(None, description="Monthly income if mentioned")
    confidence_score: float = Field(0.0, description="Overall extraction confidence 0-1")
    flags: list[str] = Field(default_factory=list, description="Any concerns or red flags")
    missing_fields: list[str] = Field(default_factory=list, description="Fields that could not be extracted")
