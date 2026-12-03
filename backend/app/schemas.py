"""Pydantic request and response schemas for the NeerNeeti API."""

from typing import Literal
from pydantic import BaseModel, Field


class PlotUpdate(BaseModel):
    farmer: str | None = None
    crop_key: str | None = None
    area_acre: float | None = Field(default=None, gt=0)
    soil_key: str | None = None
    stage: str | None = None
    dr_mm: float | None = Field(default=None, ge=0)
    days_since_last_irrigation: float | None = Field(default=None, ge=0)


class SettingsUpdate(BaseModel):
    weight_m: float | None = Field(default=None, ge=0, le=1)
    weight_g: float | None = Field(default=None, ge=0, le=1)
    weight_c: float | None = Field(default=None, ge=0, le=1)
    weight_r: float | None = Field(default=None, ge=0, le=1)
    weight_t: float | None = Field(default=None, ge=0, le=1)
    nudge_cap: float | None = Field(default=None, ge=0, le=0.25)
    pump_rate_lpm: float | None = Field(default=None, gt=0)
    windows: list[list[int]] | None = None
    stock_L: float | None = Field(default=None, ge=0)
    quorum: int | None = Field(default=None, ge=1)
    tail_end_shield: bool | None = None
    lifeline_pct: float | None = Field(default=None, ge=0.0, le=0.50)


class SoilUpdateRequest(BaseModel):
    plot_id: str
    choice: Literal["crumbles", "loose_ball", "sticky"] | None = None
    probe_moisture_pct: float | None = Field(default=None, ge=0, le=100)


class PlanCreateRequest(BaseModel):
    ledger_days: Literal[7, 14] = 14


class ReplanRequest(BaseModel):
    type: Literal["shortage", "power_cut", "pump_derate"]
    params: dict = Field(default_factory=dict)
    at_time_min: int = Field(default=485, ge=0, le=1440)


class VoteEntry(BaseModel):
    plot_id: str
    vote: Literal["none", "agree", "concern"]
    concern: str = ""


class ConfirmPlanRequest(BaseModel):
    votes: list[VoteEntry] = Field(default_factory=list)


class DeliveryItem(BaseModel):
    plot_id: str
    requested_L: float = Field(ge=0)
    allocated_L: float = Field(ge=0)
    delivered_L: float = Field(ge=0)
    note: str = ""


class DeliveriesRequest(BaseModel):
    date: str | None = None
    items: list[DeliveryItem]


class BorewellUpdateRequest(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    label: str | None = None


class PolygonUpdateRequest(BaseModel):
    geometry: dict


class PlotCreateRequest(BaseModel):
    farmer: str = Field(min_length=1, max_length=60)
    crop_key: str
    soil_key: str
    stage: str
    area_acre: float = Field(default=1.0, gt=0.05, le=20.0)
    geometry: dict | None = None
    conveyance_type: Literal["channel", "pipe"] = "channel"
    distance_m: float | None = Field(default=None, ge=0)
    phone: str = Field(default="", max_length=24)
    pin: str = Field(default="1234", min_length=4, max_length=12)
    notes: str = Field(default="", max_length=240)


class FarmerUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    phone: str | None = Field(default=None, max_length=24)
    notes: str | None = Field(default=None, max_length=240)
    crop_key: str | None = None
    soil_key: str | None = None
    stage: str | None = None
    area_acre: float | None = Field(default=None, gt=0.05, le=20.0)
    conveyance_type: Literal["channel", "pipe"] | None = None
    distance_m: float | None = Field(default=None, ge=0)


class FarmerStatusRequest(BaseModel):
    status: Literal["active", "inactive"]


class LoginRequest(BaseModel):
    farmer_id: str = Field(min_length=1)
    pin: str = Field(min_length=1)


class DemoSwitchRequest(BaseModel):
    farmer_id: str = Field(min_length=1)


class SingleVoteRequest(BaseModel):
    plot_id: str = Field(min_length=1)
    vote: Literal["none", "agree", "concern"]
    concern: str = ""
