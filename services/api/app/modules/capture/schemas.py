from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

PLATFORM_CAPABILITIES: dict[str, dict[str, Any]] = {
    "web": {
        "dom_events": True,
        "accessible_names": True,
        "screenshots": True,
        "redaction_supported": True,
        "limitations": ["Requires active tab permission; cross-origin iframes restricted by browser sandbox."],
    },
    "desktop": {
        "window_metadata": True,
        "ui_automation": "os_dependent",
        "screenshots": True,
        "limitations": [
            "Windows UIA / macOS ScreenCaptureKit + AX / Linux PipeWire + AT-SPI; OS permission prompt required."
        ],
    },
    "android": {
        "media_projection_screen": True,
        "cross_app_dom": False,
        "screenshots": True,
        "limitations": ["Cross-app UI interaction trees unavailable without AccessibilityService; screen + timestamps captured."],
    },
    "ios": {
        "replaykit_recording": True,
        "cross_app_dom": False,
        "screenshots": True,
        "limitations": ["iOS sandbox prohibits cross-app event capture; supports ReplayKit video/screenshot import only."],
    },
    "meeting": {
        "audio_video_upload": True,
        "transcript_upload": True,
        "live_capture": "provider_dependent",
        "limitations": ["Live Zoom/Teams capture requires configured OAuth credentials or dev_mock adapter."],
    },
}


class CaptureSessionCreate(BaseModel):
    project_id: UUID
    environment_id: UUID
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    consent_confirmed: bool = True
    recording_notice_shown: bool = True


class CaptureSessionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["draft", "active", "completing", "processing", "completed", "failed"] | None = None


class CaptureSourceCreate(BaseModel):
    platform: Literal["web", "desktop", "android", "ios", "meeting"]
    source_name: str = Field(min_length=1, max_length=200)
    device_info: dict[str, Any] = Field(default_factory=dict)
    capabilities: dict[str, Any] | None = None
    clock_offset_ms: int = 0


class CaptureSourceRead(BaseModel):
    id: UUID
    session_id: UUID
    platform: str
    source_name: str
    device_info: dict[str, Any]
    capabilities: dict[str, Any]
    status: str
    clock_offset_ms: int
    created_at: datetime


class CaptureSessionRead(BaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    environment_id: UUID
    title: str
    description: str | None
    status: str
    consent_confirmed: bool
    recording_notice_shown: bool
    started_at: datetime | None
    ended_at: datetime | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    sources: list[CaptureSourceRead] = []
    event_count: int = 0
    screenshot_count: int = 0
    transcript_count: int = 0


class CaptureElementInput(BaseModel):
    label: str | None = Field(default=None, max_length=512)
    role: str | None = Field(default=None, max_length=128)
    accessible_name: str | None = Field(default=None, max_length=512)
    selector_hint: str | None = Field(default=None, max_length=512)
    tag_name: str | None = Field(default=None, max_length=64)


class CaptureActionInput(BaseModel):
    type: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=1024)


class CaptureRedactionInput(BaseModel):
    applied: bool = True
    rules: list[str] = Field(default_factory=list, max_length=32)


class CaptureEventEnvelopeInput(BaseModel):
    event_id: UUID
    session_id: UUID
    source_id: UUID
    platform: Literal["web", "desktop", "android", "ios", "meeting"]
    event_type: Literal[
        "navigation",
        "click",
        "input",
        "selection",
        "scroll",
        "form_submit",
        "screen_change",
        "window_change",
        "app_change",
        "screenshot",
        "custom",
    ]
    sequence_number: int = Field(ge=0)
    occurred_at: datetime
    relative_time_ms: int = Field(ge=0)
    page_url: str | None = Field(default=None, max_length=2048)
    page_title: str | None = Field(default=None, max_length=512)
    element: CaptureElementInput | None = None
    action: CaptureActionInput
    screenshot_ref: str | None = Field(default=None, max_length=256)
    redaction: CaptureRedactionInput = Field(default_factory=CaptureRedactionInput)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("payload")
    @classmethod
    def validate_payload_size(cls, v: dict[str, Any]) -> dict[str, Any]:
        import json

        encoded = json.dumps(v)
        if len(encoded.encode("utf-8")) > 16384:
            raise ValueError("Event payload exceeds 16 KB limit")
        return v


class CaptureEventBatchRequest(BaseModel):
    events: list[CaptureEventEnvelopeInput] = Field(min_length=1, max_length=500)


class CaptureEventBatchResponse(BaseModel):
    accepted: int
    duplicates_ignored: int


class ScreenshotUploadRequest(BaseModel):
    source_id: UUID | None = None
    relative_time_ms: int = Field(default=0, ge=0)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    image_base64: str | None = None
    filename: str = Field(default="screenshot.png", max_length=255)
    ocr_text: str | None = None


class ScreenshotRead(BaseModel):
    id: UUID
    session_id: UUID
    source_id: UUID | None
    storage_key: str
    relative_time_ms: int
    normalized_time_ms: int | None
    width: int | None
    height: int | None
    ocr_text: str | None
    is_keyframe: bool
    download_url: str | None = None
    created_at: datetime
