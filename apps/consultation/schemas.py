from typing import Optional
from ninja import Schema

from apps.common.schemas.lead_context import LeadContextInput


class ConsultationCreateSchema(Schema):
    patient_name: str
    patient_phone: str
    branch_slug: str
    page_url: Optional[str] = None
    is_ad_agreement: Optional[bool] = None
    is_privacy_agreement: Optional[bool] = None
    context: LeadContextInput | None = None
