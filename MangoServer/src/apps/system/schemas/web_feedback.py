from typing import Literal

from pydantic import Field

from mangotools.enums import NotificationLevelEnum
from src.apps.system.enums.web_feedback import WebFeedbackKind
from src.common.schemas import StrictSchema


class WebFeedbackEvent(StrictSchema):
    """仅服务器向 Web 发布的附加事件，不替换执行器命令或结果协议。"""
    schema_version: Literal[1] = 1
    event_id: str = Field(min_length=1, max_length=160)
    recipient_id: str = Field(pattern=r'^[1-9]\d*$')
    kind: WebFeedbackKind
    level: NotificationLevelEnum
    resource_key: str = Field(min_length=1, max_length=180)
    revision: int = Field(ge=0)
    title: str = Field(max_length=120)
    summary: str = Field(max_length=500)
    status: str = Field(default='', max_length=32)
    task_id: str | None = Field(default=None, max_length=64)
    task_type: str = Field(default='', max_length=64)
    task_name: str = Field(default='', max_length=128)
    task_type_label: str = Field(default='', max_length=64)
    business_id: str | None = Field(default=None, max_length=64)
    business_type: str = Field(default='', max_length=64)
    duration_seconds: int | None = Field(default=None, ge=0)
    subscription_key: str = Field(default='', max_length=64)
    notification_enabled: bool = True
