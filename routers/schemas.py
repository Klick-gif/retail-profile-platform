from datetime import date, datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

Source = Literal['online_mall', 'offline_store', 'member_system', 'social_media', 'service_records', 'profile_upload']


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Condition(StrictModel):
    field: str = Field(min_length=1, max_length=80)
    op: Literal['eq', 'ne', 'gt', 'gte', 'lt', 'lte', 'in', 'contains']
    value: Any


class RuleRequest(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    conditions: list[Condition] = Field(default_factory=list, max_length=20)
    logic: Literal['and', 'or'] = 'and'


class ClusterRequest(StrictModel):
    name: str = Field(default='自动分群', min_length=1, max_length=80)
    algorithm: Literal['kmeans', 'dbscan', 'hierarchical'] = 'kmeans'
    n_clusters: int = Field(default=4, ge=2, le=12)
    eps: float = Field(default=1.1, gt=0, le=10)
    min_samples: int = Field(default=8, ge=2, le=100)


class TemplateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    objective: str = Field(min_length=1, max_length=200)
    conditions: list[Condition] = Field(default_factory=list, max_length=20)
    channel: Literal['短信', 'APP推送', '社交媒体'] = 'APP推送'
    content: str = Field(min_length=1, max_length=2000)
    offer: str = Field(default='', max_length=200)


class CampaignRequest(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    template_id: str
    segment_id: str | None = None
    channel: Literal['短信', 'APP推送', '社交媒体'] = 'APP推送'
    budget: float = Field(default=1000, gt=0, le=10000000)
    cost_per_contact: float = Field(default=.1, ge=0, le=10000)
    max_users: int = Field(default=1000, ge=2, le=100000)
    treatment_ratio: float = Field(default=.5, gt=0, lt=1)
    seed: int = 42
    control_content: str = Field(default='精选好物，欢迎到店选购。', min_length=1, max_length=2000)


class MarketingEvent(StrictModel):
    event_id: str = Field(min_length=1, max_length=100)
    one_id: str = Field(min_length=1, max_length=100)
    type: Literal['reached', 'clicked', 'ordered', 'paid', 'repurchased', 'survey']
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    amount: float = Field(default=0, ge=0, le=100000000)
    cost: float = Field(default=0, ge=0, le=1000000)
    score: int | None = Field(default=None, ge=0, le=10)


class EventsRequest(StrictModel):
    events: list[MarketingEvent] = Field(min_length=1, max_length=20000)


class SimulateRequest(StrictModel):
    seed: int = 42


class HistoryMessage(StrictModel):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(StrictModel):
    question: str = Field(min_length=1, max_length=4000)
    segment_id: str | None = None
    purpose: Literal['chat', 'copy', 'report'] = 'chat'
    history: list[HistoryMessage] = Field(default_factory=list, max_length=6)


class ApiSyncRequest(StrictModel):
    source: Source
    url: str = Field(min_length=8, max_length=2000)
    records_key: str = Field(default='records', max_length=100)


class SourceSettings(StrictModel):
    enabled: bool = True
    description: str = Field(default='', max_length=300)


class SystemSettings(StrictModel):
    reference_date: date | None = None


class LLMConnectionSettings(StrictModel):
    enabled: bool
    base_url: str = Field(min_length=1, max_length=2048)
    model: str = Field(min_length=1, max_length=256)
    api_key: SecretStr | None = Field(default=None, max_length=8192)
    clear_api_key: bool = False
    max_output_tokens: int = Field(ge=1)
    daily_token_budget: int = Field(ge=0)
    timeout_seconds: float = Field(gt=0)


class MeasurementRow(StrictModel):
    one_id: str
    active_before: bool | None = None
    active_after: bool | None = None
    orders_before: int | None = Field(default=None, ge=0)
    orders_after: int | None = Field(default=None, ge=0)
    amount_before: float | None = Field(default=None, ge=0)
    amount_after: float | None = Field(default=None, ge=0)
    retained_before: bool | None = None
    retained_after: bool | None = None
    nps_before: int | None = Field(default=None, ge=0, le=10)
    nps_after: int | None = Field(default=None, ge=0, le=10)


class MeasurementRequest(StrictModel):
    baseline_start: date
    baseline_end: date
    observation_start: date
    observation_end: date
    retention_definition: str = Field(min_length=5, max_length=300)
    rows: list[MeasurementRow] = Field(min_length=2, max_length=100000)

