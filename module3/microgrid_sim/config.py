"""Configuration dataclasses and YAML/JSON serialization for MicrogridSimulator."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
import json
import yaml


@dataclass
class GridConfig:
    """Grid connection limits, tariffs, and CO2 intensity."""
    connected: bool = True
    p_imp_max_kw: float = 10.0
    p_exp_max_kw: float = 10.0
    pi_imp_eur_kwh: float = 0.28
    pi_exp_eur_kwh: float = 0.05
    pi_peak_eur_kw: float = 0.0
    capex_eur_kw: float = 150.0
    capex_fixed_eur: float = 0.0
    co2_kg_kwh: float = 0.18


@dataclass
class PVConfig:
    """Photovoltaic array & inverter ratings."""
    c_pv_kwp: float = 5.0
    p_inv_max_kw: float | None = None
    c_pv_max_kwp: float = 25.0
    capex_eur_kwp: float = 1000.0
    inv_capex_eur_kw: float = 150.0
    lifetime_years: int = 20
    co2_kg_kwp: float = 1800.0


@dataclass
class BatteryConfig:
    """Battery energy storage system parameters."""
    c_bat_kwh: float = 10.0
    p_inv_kw: float = 5.0
    c_bat_max_kwh: float = 100.0
    soc_init_frac: float = 0.50
    soc_min_frac: float = 0.20
    soc_max_frac: float = 0.90
    eta_c: float = 0.95
    eta_d: float = 0.95
    c_rate_max: float = 1.0
    pi_deg_eur_kwh: float = 0.01
    capex_eur_kwh: float = 350.0
    inv_capex_eur_kw: float = 150.0
    lifetime_years: int = 10
    co2_kg_kwh: float = 150.0

    @property
    def p_max_kw(self) -> float:
        if self.c_bat_kwh <= 0.0:
            return 0.0
        return min(self.p_inv_kw, self.c_rate_max * self.c_bat_kwh)

    @property
    def soc_min_kwh(self) -> float:
        return self.soc_min_frac * self.c_bat_kwh

    @property
    def soc_max_kwh(self) -> float:
        return self.soc_max_frac * self.c_bat_kwh

    @property
    def soc_init_kwh(self) -> float:
        return self.soc_init_frac * self.c_bat_kwh


@dataclass
class GensetConfig:
    """Backup dispatchable generator (diesel/gas)."""
    enabled: bool = False
    p_max_kw: float = 5.0
    p_min_kw: float = 0.0
    fuel_cost_eur_kwh: float = 0.19
    capex_eur_kw: float = 200.0
    lifetime_years: int = 15
    co2_kg_kwh: float = 0.300


@dataclass
class EVConfig:
    """Electric vehicle charging / optional V2G parameters."""
    enabled: bool = False
    c_ev_kwh: float = 60.0
    p_nom_kw: float = 10.0
    eta: float = 0.98
    soc_init_frac: float = 0.50
    soc_min_frac: float = 0.20
    soc_max_frac: float = 0.95
    soc_target_frac: float = 0.80
    allow_v2g: bool = False
    shortfall_penalty_eur_kwh: float = 5.0


@dataclass
class HeatPumpConfig:
    """1R1C building thermal envelope + reversible heat pump."""
    enabled: bool = False
    p_max_kw: float = 10.0
    cop: float = 2.5
    c_th_kwh_per_c: float = 0.128242  # (307781.25 * 1.5) / 3.6e6 from HW4 param.py
    delta_t_max_c: float = 2.0
    t_init_c: float = 20.0
    comfort_penalty_eur_ch: float = 10.0


@dataclass
class ShiftableLoadConfig:
    """Simple shiftable appliance window (used in Stage 3 residential TOU demo)."""
    enabled: bool = False
    energy_req_kwh: float = 12.0
    p_max_kw: float = 7.4
    start_hour: float = 17.0
    end_hour: float = 7.0  # wraps next day if < start_hour


@dataclass
class EconomicConfig:
    """Economic & penalty settings."""
    dt_minutes: int = 15
    horizon_years: int = 20
    discount_rate: float = 0.05
    shed_penalty_eur_kwh: float = 10.0
    spill_penalty_eur_kwh: float = 1.0
    eps_bat_eur_kwh: float = 0.005

    @property
    def dt_hours(self) -> float:
        return self.dt_minutes / 60.0


@dataclass
class MicrogridConfig:
    """Complete microgrid system specification."""
    name: str = "microgrid"
    description: str = ""
    grid: GridConfig = field(default_factory=GridConfig)
    pv: PVConfig = field(default_factory=PVConfig)
    battery: BatteryConfig = field(default_factory=BatteryConfig)
    genset: GensetConfig = field(default_factory=GensetConfig)
    ev: EVConfig = field(default_factory=EVConfig)
    heat_pump: HeatPumpConfig = field(default_factory=HeatPumpConfig)
    shiftable_load: ShiftableLoadConfig = field(default_factory=ShiftableLoadConfig)
    economics: EconomicConfig = field(default_factory=EconomicConfig)

    @property
    def dt_hours(self) -> float:
        return self.economics.dt_hours

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MicrogridConfig":
        return cls(
            name=data.get("name", "microgrid"),
            description=data.get("description", ""),
            grid=GridConfig(**data.get("grid", {})),
            pv=PVConfig(**data.get("pv", {})),
            battery=BatteryConfig(**data.get("battery", {})),
            genset=GensetConfig(**data.get("genset", {})),
            ev=EVConfig(**data.get("ev", {})),
            heat_pump=HeatPumpConfig(**data.get("heat_pump", {})),
            shiftable_load=ShiftableLoadConfig(**data.get("shiftable_load", {})),
            economics=EconomicConfig(**data.get("economics", {})),
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> "MicrogridConfig":
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        return cls.from_dict(raw)

    def to_yaml(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.to_dict(), f, sort_keys=False)

    @classmethod
    def from_json(cls, path: str | Path) -> "MicrogridConfig":
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))
