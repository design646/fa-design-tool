import copy
from datetime import datetime
import io
import json
import math
import os
import pandas as pd
import streamlit as st

# ==============================================================================
# 1. 앱 기본 설정, 로컬 JSON 저장 경로 및 표준 공학 스펙 DB
# ==============================================================================
st.set_page_config(
    page_title="FA 자동화 종합 설계·선정 툴 (최적 가감속 & 표준 벨트규격 통합)",
    page_icon="⚙️",
    layout="wide",
)

try:
  BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
  BASE_DIR = os.getcwd()

DB_FILE_PATH = os.path.join(BASE_DIR, "fa_projects_db.json")

G_ACCEL = 9.81  # 중력가속도 (m/s^2)
STEEL_DENSITY = 7850.0  # 강재 밀도 (kg/m^3)

DEFAULT_AXES = [
    "X축 (메인 이송)",
    "Y축 (서브 이송)",
    "Z축 (리프트)",
    "Θ축 (인덱스/회전)",
]

# 파나소닉 MINAS A6 시리즈 표준 스펙 (100W ~ 5000W)
PANASONIC_SERVOS = [
    {
        "power_w": 100,
        "model": "MHMF012L1U2M",
        "brake_model": "MHMF012L1V2M (브레이크 내장)",
        "rated_torque": 0.32,
        "max_torque": 0.95,
        "rated_rpm": 3000,
        "rotor_inertia": 0.048e-4,
        "flange": "40각",
        "driver": "파나소닉 서보드라이버 (MADLN05SE / 100W)",
    },
    {
        "power_w": 200,
        "model": "MHMF022L1U2M",
        "brake_model": "MHMF022L1V2M (브레이크 내장)",
        "rated_torque": 0.64,
        "max_torque": 1.91,
        "rated_rpm": 3000,
        "rotor_inertia": 0.260e-4,
        "flange": "60각",
        "driver": "파나소닉 서보드라이버 (MBDLN25SE / 200W)",
    },
    {
        "power_w": 400,
        "model": "MHMF042L1U2M",
        "brake_model": "MHMF042L1V2M (브레이크 내장)",
        "rated_torque": 1.27,
        "max_torque": 3.82,
        "rated_rpm": 3000,
        "rotor_inertia": 0.440e-4,
        "flange": "60각",
        "driver": "파나소닉 서보드라이버 (MCDLN35SE / 400W)",
    },
    {
        "power_w": 750,
        "model": "MHMF082L1U2M",
        "brake_model": "MHMF082L1V2M (브레이크 내장)",
        "rated_torque": 2.39,
        "max_torque": 7.16,
        "rated_rpm": 3000,
        "rotor_inertia": 1.470e-4,
        "flange": "80각",
        "driver": "파나소닉 서보드라이버 (MDDLN45SE / 750W)",
    },
    {
        "power_w": 1000,
        "model": "MSMF102L1G6M",
        "brake_model": "MSMF102L1H6M (브레이크 내장)",
        "rated_torque": 3.18,
        "max_torque": 9.55,
        "rated_rpm": 3000,
        "rotor_inertia": 2.050e-4,
        "flange": "100각",
        "driver": "파나소닉 서보드라이버 (MDDLN55SE / 1.0kW 고속형)",
    },
    {
        "power_w": 1000,
        "model": "MDMF102L1G6M",
        "brake_model": "MDMF102L1H6M (브레이크 내장)",
        "rated_torque": 4.77,
        "max_torque": 14.30,
        "rated_rpm": 2000,
        "rotor_inertia": 13.80e-4,
        "flange": "130각",
        "driver": "파나소닉 서보드라이버 (MDDLN55SE / 1.0kW 중관성)",
    },
    {
        "power_w": 1500,
        "model": "MDMF152L1G6M",
        "brake_model": "MDMF152L1H6M (브레이크 내장)",
        "rated_torque": 7.16,
        "max_torque": 21.50,
        "rated_rpm": 2000,
        "rotor_inertia": 18.20e-4,
        "flange": "130각",
        "driver": "파나소닉 서보드라이버 (MEDLN83SE / 1.5kW)",
    },
    {
        "power_w": 2000,
        "model": "MDMF202L1G6M",
        "brake_model": "MDMF202L1H6M (브레이크 내장)",
        "rated_torque": 9.55,
        "max_torque": 28.60,
        "rated_rpm": 2000,
        "rotor_inertia": 23.20e-4,
        "flange": "130각",
        "driver": "파나소닉 서보드라이버 (MFDLNA3SE / 2.0kW)",
    },
    {
        "power_w": 3000,
        "model": "MDMF302L1G6M",
        "brake_model": "MDMF302L1H6M (브레이크 내장)",
        "rated_torque": 14.30,
        "max_torque": 43.00,
        "rated_rpm": 2000,
        "rotor_inertia": 34.40e-4,
        "flange": "130각",
        "driver": "파나소닉 서보드라이버 (MFDLNB3SE / 3.0kW)",
    },
    {
        "power_w": 5000,
        "model": "MDMF502L1G6M",
        "brake_model": "MDMF502L1H6M (브레이크 내장)",
        "rated_torque": 23.90,
        "max_torque": 71.60,
        "rated_rpm": 2000,
        "rotor_inertia": 83.00e-4,
        "flange": "180각",
        "driver": "파나소닉 서보드라이버 (5.0kW 전용 앰프)",
    },
]

# Nidec Shimpo 유성/로터리 감속기 플랜지별 정격·최대가속 허용 출력 토크 및 입력 관성
SHIMPO_REDUCERS = {
    "40각": {
        "series": "SHIMPO-VRSF-040",
        "rotary_series": "SHIMPO-VRT-040 (중공/고강성)",
        "allow_rated_torque": 16.0,
        "allow_peak_torque": 32.0,
        "inertia": 0.03e-4,
    },
    "60각": {
        "series": "SHIMPO-VRSF-060",
        "rotary_series": "SHIMPO-VRT-060 (중공/고강성)",
        "allow_rated_torque": 42.0,
        "allow_peak_torque": 85.0,
        "inertia": 0.13e-4,
    },
    "80각": {
        "series": "SHIMPO-VRSF-080",
        "rotary_series": "SHIMPO-VRT-080 (중공/고강성)",
        "allow_rated_torque": 90.0,
        "allow_peak_torque": 180.0,
        "inertia": 0.52e-4,
    },
    "100각": {
        "series": "SHIMPO-VRSF-100",
        "rotary_series": "SHIMPO-VRT-100 (중공/고강성)",
        "allow_rated_torque": 180.0,
        "allow_peak_torque": 360.0,
        "inertia": 1.40e-4,
    },
    "130각": {
        "series": "SHIMPO-VRSF-130",
        "rotary_series": "SHIMPO-VRT-130 (중공/고강성)",
        "allow_rated_torque": 350.0,
        "allow_peak_torque": 700.0,
        "inertia": 4.20e-4,
    },
    "180각": {
        "series": "SHIMPO-VRSF-180",
        "rotary_series": "SHIMPO-VRT-180 (중공/고강성)",
        "allow_rated_torque": 750.0,
        "allow_peak_torque": 1500.0,
        "inertia": 14.5e-4,
    },
}

# THK 표준 볼스크류 축 규격 (단위: mm, N)
BALL_SCREW_SPECS = [
    {"d_nom": 12, "d_root": 9.9, "d_m": 12.25, "Ca_N": 4400.0, "C0a_N": 7500.0},
    {"d_nom": 15, "d_root": 12.5, "d_m": 15.50, "Ca_N": 7100.0, "C0a_N": 13000.0},
    {"d_nom": 16, "d_root": 13.2, "d_m": 16.65, "Ca_N": 9200.0, "C0a_N": 17500.0},
    {"d_nom": 20, "d_root": 16.9, "d_m": 20.50, "Ca_N": 11600.0, "C0a_N": 24500.0},
    {"d_nom": 25, "d_root": 21.5, "d_m": 25.50, "Ca_N": 16500.0, "C0a_N": 38000.0},
    {"d_nom": 32, "d_root": 27.5, "d_m": 32.75, "Ca_N": 24800.0, "C0a_N": 62000.0},
    {"d_nom": 40, "d_root": 34.5, "d_m": 41.00, "Ca_N": 39500.0, "C0a_N": 102000.0},
]

BS_SUPPORT_FACTORS = {
    "고정 - 지지 (Fixed - Supported, BK-BF 표준)": {"a2": 15.1, "n2": 10.0, "unit": "BK/BF 서포트 유닛"},
    "고정 - 고정 (Fixed - Fixed, BK-BK 고강성)": {"a2": 21.9, "n2": 20.0, "unit": "BK/BK 양단 고정 유닛"},
    "지지 - 지지 (Supported - Supported)": {"a2": 9.7, "n2": 5.0, "unit": "BF/BF 단순 지지 유닛"},
    "고정 - 자유 (Fixed - Free, 외팔보)": {"a2": 3.4, "n2": 1.3, "unit": "BK 편측 고정 유닛"},
}

# 미스미(MISUMI) / 표준 서보 직선 구동용 오픈엔드 타이밍 벨트 · 풀리 5대 표준 규격 DB
TIMING_BELT_SPECS = {
    "S3M (HTD 원호치형 / 피치 3mm)": {
        "code": "S3M",
        "family": "HTD-S",
        "pitch_mm": 3.0,
        "std_widths": [6, 10, 15],
        "std_teeth": [18, 20, 24, 28, 30, 32, 36, 40],
        "allow_tension_n_per_mm": 14.0,
        "unit_mass_kg_m_mm": 0.0022,
        "cord_desc": "고토크 원호치형 (글래스/스틸 심선)",
        "max_auto_stroke_mm": 450.0,
        "max_auto_mass_kg": 6.0,
    },
    "S5M (HTD 원호치형 / 피치 5mm)": {
        "code": "S5M",
        "family": "HTD-S",
        "pitch_mm": 5.0,
        "std_widths": [10, 15, 20, 25],
        "std_teeth": [20, 24, 25, 28, 30, 32, 36, 40],
        "allow_tension_n_per_mm": 28.0,
        "unit_mass_kg_m_mm": 0.0038,
        "cord_desc": "고토크 원호치형 (스틸코드 심선)",
        "max_auto_stroke_mm": 1200.0,
        "max_auto_mass_kg": 25.0,
    },
    "AT5 (고강성 PU 스틸심선 / 피치 5mm)": {
        "code": "AT5",
        "family": "AT",
        "pitch_mm": 5.0,
        "std_widths": [10, 16, 25, 32],
        "std_teeth": [20, 24, 25, 28, 30, 32, 36, 40],
        "allow_tension_n_per_mm": 45.0,
        "unit_mass_kg_m_mm": 0.0034,
        "cord_desc": "폴리우레탄(PU) + 고강성 스틸코드",
        "max_auto_stroke_mm": 1800.0,
        "max_auto_mass_kg": 55.0,
    },
    "S8M (HTD 중하중 원호치형 / 피치 8mm)": {
        "code": "S8M",
        "family": "HTD-S",
        "pitch_mm": 8.0,
        "std_widths": [15, 25, 30, 40, 50],
        "std_teeth": [22, 24, 28, 30, 32, 36, 40],
        "allow_tension_n_per_mm": 56.0,
        "unit_mass_kg_m_mm": 0.0058,
        "cord_desc": "중하중 원호치형 (스틸/아라미드 심선)",
        "max_auto_stroke_mm": 4500.0,
        "max_auto_mass_kg": 160.0,
    },
    "AT10 (고강성 중하중 PU / 피치 10mm)": {
        "code": "AT10",
        "family": "AT",
        "pitch_mm": 10.0,
        "std_widths": [16, 25, 32, 50],
        "std_teeth": [20, 22, 24, 25, 28, 30, 32, 36, 40],
        "allow_tension_n_per_mm": 90.0,
        "unit_mass_kg_m_mm": 0.0060,
        "cord_desc": "폴리우레탄(PU) + 대구경 스틸코드",
        "max_auto_stroke_mm": 6500.0,
        "max_auto_mass_kg": 350.0,
    },
}

# THK 볼 타입 LM 가이드 표준 규격 (50km 기준 기본 동정격하중 C, 기본 정정격하중 C0, 단위: N)
LM_GUIDE_SPECS = [
    {"model": "THK-SR15W", "C_N": 9510.0, "C0_N": 19300.0},
    {"model": "THK-SR20W", "C_N": 12500.0, "C0_N": 25200.0},
    {"model": "THK-SR25W", "C_N": 20300.0, "C0_N": 39500.0},
    {"model": "THK-SR30W", "C_N": 30000.0, "C0_N": 56800.0},
    {"model": "THK-SR35W", "C_N": 41700.0, "C0_N": 77200.0},
    {"model": "THK-SHS45V", "C_N": 86500.0, "C0_N": 146000.0},
]

# THK 일체형 크로스롤러 베어링 (RU 시리즈 - 인덱스 테이블 회전 지지용, 단위: mm, N)
CROSS_ROLLER_SPECS = [
    {"model": "THK-RU42", "dp_mm": 42.0, "C_N": 8330.0, "C0_N": 13500.0},
    {"model": "THK-RU66", "dp_mm": 66.0, "C_N": 17000.0, "C0_N": 30900.0},
    {"model": "THK-RU85", "dp_mm": 85.0, "C_N": 20300.0, "C0_N": 40600.0},
    {"model": "THK-RU124", "dp_mm": 124.0, "C_N": 39200.0, "C0_N": 85100.0},
    {"model": "THK-RU148", "dp_mm": 148.0, "C_N": 43500.0, "C0_N": 104000.0},
    {"model": "THK-RU178", "dp_mm": 178.0, "C_N": 60300.0, "C0_N": 152000.0},
    {"model": "THK-RU228", "dp_mm": 228.0, "C_N": 83600.0, "C0_N": 229000.0},
    {"model": "THK-RU297", "dp_mm": 297.0, "C_N": 135000.0, "C0_N": 376000.0},
    {"model": "THK-RU445", "dp_mm": 445.0, "C_N": 211000.0, "C0_N": 647000.0},
]

RACK_MATERIAL_STRESS = {
    "S45C 고주파 열처리 연삭 (표준 FA용)": 190.0,
    "SCM440 침탄 열처리 정밀연삭 (고하중 갠트리용)": 280.0,
    "S45C 조질/무열처리 (경하중용)": 110.0,
}

STANDARD_RACK_MODULES = [1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0]

AC_MOTOR_LINEUP = [
    (15, "0.1kW 단상/삼상 소형 인버터"),
    (25, "0.1kW 단상/삼상 소형 인버터"),
    (40, "0.1kW 단상/삼상 소형 인버터"),
    (60, "0.1kW 단상/삼상 소형 인버터"),
    (90, "0.2kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (120, "0.2kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (180, "0.2kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (200, "0.2kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (400, "0.4kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (750, "0.75kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
    (1500, "1.5kW 인버터 (Mitsubishi FR-E800 / LS G100)"),
]

MATERIAL_DENSITIES = {
    "알루미늄 (Aluminum, A6061)": 2.70,
    "스틸 / 일반구조용강 (Steel, SS400/S45C)": 7.85,
    "스테인리스 (SUS304)": 7.93,
    "황동 (Brass)": 8.50,
    "아세탈 / 델린 (POM)": 1.41,
    "MC 나일론 (MC Nylon)": 1.16,
    "피크 (PEEK)": 1.31,
    "우레탄 (Urethane)": 1.20,
    "아크릴 (Acrylic)": 1.19,
}

CYLINDER_BORES_MM = [12, 16, 20, 25, 32, 40, 50, 63, 80, 100]


# ==============================================================================
# 2. 로컬 JSON 영구 저장 · 복원 및 위젯 상태 동기화 헬퍼 함수
# ==============================================================================
def make_empty_project(proj_type: str = "사용자 정의 프로젝트") -> dict:
  return {
      "type": proj_type,
      "axis_data": {ax: {} for ax in DEFAULT_AXES},
  }


def load_db_from_disk() -> dict | None:
  """로컬 fa_projects_db.json 파일에서 전체 프로젝트 및 마지막 작업 위치 로드."""
  if not os.path.exists(DB_FILE_PATH):
    return None
  try:
    with open(DB_FILE_PATH, "r", encoding="utf-8") as f:
      data = json.load(f)
    if (
        isinstance(data, dict)
        and isinstance(data.get("projects"), dict)
        and data["projects"]
    ):
      for p_val in data["projects"].values():
        p_val.setdefault("axis_data", {})
        for ax in DEFAULT_AXES:
          p_val["axis_data"].setdefault(ax, {})
      return data
  except Exception as exc:
    st.warning(f"⚠️ 로컬 저장 파일 로드 중 예외 발생 (기본 상태로 시작): {exc}")
  return None


def build_export_payload(selected_proj: str, selected_ax: str) -> str:
  payload = {
      "version": "2.3",
      "last_selected_project": selected_proj,
      "last_selected_axis": selected_ax,
      "projects": st.session_state.projects,
  }
  return json.dumps(payload, ensure_ascii=False, indent=2)


def save_db_to_disk(
    selected_proj: str, selected_ax: str, force: bool = False
) -> bool:
  """데이터 변경 시에만 임시 파일을 거쳐 원자적(Atomic)으로 로컬 JSON 갱신."""
  serialized = build_export_payload(selected_proj, selected_ax)
  if (
      not force
      and st.session_state.get("_last_saved_serialized") == serialized
  ):
    return False

  try:
    tmp_path = DB_FILE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
      f.write(serialized)
    os.replace(tmp_path, DB_FILE_PATH)
    st.session_state["_last_saved_serialized"] = serialized
    st.session_state["_last_saved_time"] = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    return True
  except Exception as exc:
    st.warning(f"⚠️ 로컬 자동 저장 실패: {exc}")
    return False


def ui_float(
    short_key: str,
    label: str,
    default_val: float,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    min_val: float | None = None,
    max_val: float | None = None,
    step: float = 1.0,
    fmt: str | None = None,
    help_txt: str | None = None,
    container=st,
) -> float:
  full_key = f"{short_key}_{key_prefix}"
  if full_key not in st.session_state:
    raw = saved_inputs.get(short_key, default_val)
    try:
      val = float(raw)
    except (TypeError, ValueError):
      val = float(default_val)
    if min_val is not None:
      val = max(float(min_val), val)
    if max_val is not None:
      val = min(float(max_val), val)
    st.session_state[full_key] = val
  else:
    cur_v = float(st.session_state[full_key])
    if min_val is not None and cur_v < float(min_val):
      st.session_state[full_key] = float(min_val)
    if max_val is not None and cur_v > float(max_val):
      st.session_state[full_key] = float(max_val)

  kwargs = {"step": float(step), "key": full_key}
  if min_val is not None:
    kwargs["min_value"] = float(min_val)
  if max_val is not None:
    kwargs["max_value"] = float(max_val)
  if fmt is not None:
    kwargs["format"] = fmt
  if help_txt is not None:
    kwargs["help"] = help_txt

  res = float(container.number_input(label, **kwargs))
  recorded_inputs[short_key] = res
  return res


def ui_int(
    short_key: str,
    label: str,
    default_val: int,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    min_val: int | None = None,
    max_val: int | None = None,
    step: int = 1,
    help_txt: str | None = None,
    container=st,
) -> int:
  full_key = f"{short_key}_{key_prefix}"
  if full_key not in st.session_state:
    raw = saved_inputs.get(short_key, default_val)
    try:
      val = int(round(float(raw)))
    except (TypeError, ValueError):
      val = int(default_val)
    if min_val is not None:
      val = max(int(min_val), val)
    if max_val is not None:
      val = min(int(max_val), val)
    st.session_state[full_key] = val
  else:
    cur_v = int(st.session_state[full_key])
    if min_val is not None and cur_v < int(min_val):
      st.session_state[full_key] = int(min_val)
    if max_val is not None and cur_v > int(max_val):
      st.session_state[full_key] = int(max_val)

  kwargs = {"step": int(step), "key": full_key}
  if min_val is not None:
    kwargs["min_value"] = int(min_val)
  if max_val is not None:
    kwargs["max_value"] = int(max_val)
  if help_txt is not None:
    kwargs["help"] = help_txt

  res = int(container.number_input(label, **kwargs))
  recorded_inputs[short_key] = res
  return res


def ui_select(
    short_key: str,
    label: str,
    options: list,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    default_idx: int = 0,
    help_txt: str | None = None,
    container=st,
):
  full_key = f"{short_key}_{key_prefix}"
  if (
      full_key not in st.session_state
      or st.session_state[full_key] not in options
  ):
    saved_val = saved_inputs.get(short_key)
    if saved_val in options:
      st.session_state[full_key] = options[options.index(saved_val)]
    else:
      safe_idx = min(max(0, default_idx), len(options) - 1)
      st.session_state[full_key] = options[safe_idx]

  kwargs = {"key": full_key}
  if help_txt is not None:
    kwargs["help"] = help_txt
  res = container.selectbox(label, options, **kwargs)
  recorded_inputs[short_key] = res
  return res


def ui_radio(
    short_key: str,
    label: str,
    options: list,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    default_idx: int = 0,
    horizontal: bool = False,
    help_txt: str | None = None,
    container=st,
):
  full_key = f"{short_key}_{key_prefix}"
  if (
      full_key not in st.session_state
      or st.session_state[full_key] not in options
  ):
    saved_val = saved_inputs.get(short_key)
    if saved_val in options:
      st.session_state[full_key] = options[options.index(saved_val)]
    else:
      safe_idx = min(max(0, default_idx), len(options) - 1)
      st.session_state[full_key] = options[safe_idx]

  kwargs = {"key": full_key, "horizontal": horizontal}
  if help_txt is not None:
    kwargs["help"] = help_txt
  res = container.radio(label, options, **kwargs)
  recorded_inputs[short_key] = res
  return res


def ui_check(
    short_key: str,
    label: str,
    default_val: bool,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    help_txt: str | None = None,
    container=st,
) -> bool:
  full_key = f"{short_key}_{key_prefix}"
  if full_key not in st.session_state:
    st.session_state[full_key] = bool(
        saved_inputs.get(short_key, default_val)
    )
  kwargs = {"key": full_key}
  if help_txt is not None:
    kwargs["help"] = help_txt
  res = bool(container.checkbox(label, **kwargs))
  recorded_inputs[short_key] = res
  return res


def ui_text(
    short_key: str,
    label: str,
    default_val: str,
    saved_inputs: dict,
    key_prefix: str,
    recorded_inputs: dict,
    container=st,
) -> str:
  full_key = f"{short_key}_{key_prefix}"
  if full_key not in st.session_state:
    st.session_state[full_key] = str(saved_inputs.get(short_key, default_val))
  res = str(container.text_input(label, key=full_key))
  recorded_inputs[short_key] = res
  return res


# ==============================================================================
# 3. 정밀 공학 계산 함수군 (직선 3대 기구 + 회전 인덱스 테이블 통합)
# ==============================================================================
def calc_kinematics_profile(
    stroke_m: float,
    is_cpm_mode: bool,
    target_v_m_min: float,
    cpm: float,
    is_reciprocating: bool,
    t_dwell: float,
    t_accel: float,
) -> dict:
  """직선 이송용 사다리꼴(및 삼각형 한계 보정) 속도·가속도 프로파일 산출."""
  warnings = []
  stroke_m = max(stroke_m, 1e-4)
  t_accel = max(t_accel, 0.01)
  t_dwell = max(t_dwell, 0.0)

  if not is_cpm_mode:
    v_target_ms = max(target_v_m_min / 60.0, 1e-4)
    accel = v_target_ms / t_accel
    if stroke_m >= v_target_ms * t_accel:
      v_max = v_target_ms
      t_a_eff = t_accel
      t_c = (stroke_m / v_max) - t_a_eff
      t_m = 2.0 * t_a_eff + t_c
    else:
      t_a_eff = math.sqrt(stroke_m / accel)
      v_max = accel * t_a_eff
      t_c = 0.0
      t_m = 2.0 * t_a_eff
      warnings.append(
          f"스트로크가 짧아 목표 속도 도달 전 감속하는 삼각형 프로파일로 운전됩니다 "
          f"(실제 도달 최고속도: {v_max * 60.0:.2f} m/min)."
      )
    t_step_dwell = t_dwell
    t_cycle_full = 2.0 * (t_m + t_step_dwell)
    equiv_recip_cpm = 60.0 / max(t_cycle_full, 1e-4)
    travel_m_per_min = 2.0 * stroke_m * equiv_recip_cpm
  else:
    t_cycle = 60.0 / max(cpm, 0.1)
    if t_dwell >= t_cycle * 0.92:
      warnings.append(
          f"휴지 시간({t_dwell:.2f}s)이 1사이클 주기({t_cycle:.2f}s) 대비 과도하여 "
          "유효 이송 시간을 최소 안전치로 보정했습니다."
      )
      t_dwell_adj = t_cycle * 0.85
    else:
      t_dwell_adj = t_dwell

    if is_reciprocating:
      t_m = (t_cycle - t_dwell_adj) / 2.0
      t_step_dwell = t_dwell_adj / 2.0
      travel_m_per_min = 2.0 * stroke_m * cpm
      equiv_recip_cpm = cpm
    else:
      t_m = t_cycle - t_dwell_adj
      t_step_dwell = t_dwell_adj
      travel_m_per_min = stroke_m * cpm
      equiv_recip_cpm = cpm / 2.0

    t_m = max(t_m, 0.04)
    if t_m > 2.0 * t_accel:
      t_a_eff = t_accel
      v_max = stroke_m / (t_m - t_a_eff)
      t_c = t_m - 2.0 * t_a_eff
      accel = v_max / t_a_eff
    else:
      t_a_eff = t_m / 2.0
      v_max = stroke_m / max(t_a_eff, 1e-3)
      t_c = 0.0
      accel = v_max / max(t_a_eff, 1e-3)
      warnings.append(
          f"이송 할당 시간({t_m:.3f}s)이 가감속 시간(2×{t_accel:.2f}s) 이하이므로 "
          f"삼각형 가감속(유효 ta={t_a_eff:.3f}s)으로 보정되었습니다."
      )

  return {
      "v_max_ms": v_max,
      "v_max_m_min": v_max * 60.0,
      "accel_ms2": accel,
      "t_a": t_a_eff,
      "t_c": t_c,
      "t_m": t_m,
      "t_step_dwell": t_step_dwell,
      "t_step_total": t_m + t_step_dwell,
      "travel_m_per_min": travel_m_per_min,
      "equiv_recip_cpm": equiv_recip_cpm,
      "warnings": warnings,
  }


def calc_rotary_kinematics_profile(
    step_angle_deg: float,
    is_direct_time_mode: bool,
    t_index_sec: float,
    cpm: float,
    t_dwell: float,
    t_accel: float,
) -> dict:
  """인덱스 테이블(회전축)용 사다리꼴 각속도·각가속도 프로파일 산출."""
  warnings = []
  delta_theta_rad = math.radians(max(step_angle_deg, 1.0))
  t_accel = max(t_accel, 0.01)
  t_dwell = max(t_dwell, 0.0)

  if is_direct_time_mode:
    t_m = max(t_index_sec, 0.04)
    t_step_dwell = t_dwell
    cpm_equiv = 60.0 / max(t_m + t_step_dwell, 1e-4)
  else:
    t_cycle = 60.0 / max(cpm, 0.1)
    if t_dwell >= t_cycle * 0.92:
      warnings.append(
          f"작업 대기 시간({t_dwell:.2f}s)이 1인덱싱 주기({t_cycle:.2f}s) 대비 과도하여 "
          "인덱싱 회전 시간을 최소 안전치로 보정했습니다."
      )
      t_step_dwell = t_cycle * 0.85
    else:
      t_step_dwell = t_dwell
    t_m = max(t_cycle - t_step_dwell, 0.04)
    cpm_equiv = cpm

  if t_m > 2.0 * t_accel:
    t_a_eff = t_accel
    omega_max = delta_theta_rad / (t_m - t_a_eff)
    t_c = t_m - 2.0 * t_a_eff
    alpha_rad_s2 = omega_max / t_a_eff
  else:
    t_a_eff = t_m / 2.0
    omega_max = delta_theta_rad / max(t_a_eff, 1e-3)
    t_c = 0.0
    alpha_rad_s2 = omega_max / max(t_a_eff, 1e-3)
    warnings.append(
        f"인덱싱 회전 시간({t_m:.3f}s)이 가감속 시간(2×{t_accel:.2f}s) 이하이므로 "
        f"삼각형 각속도 프로파일(유효 ta={t_a_eff:.3f}s)로 보정되었습니다."
    )

  n_table_max_rpm = (omega_max * 60.0) / (2.0 * math.pi)
  n_table_mean_rpm = cpm_equiv * (step_angle_deg / 360.0)

  return {
      "omega_max_rad_s": omega_max,
      "alpha_rad_s2": alpha_rad_s2,
      "n_table_max_rpm": n_table_max_rpm,
      "n_table_mean_rpm": n_table_mean_rpm,
      "cpm_equiv": cpm_equiv,
      "t_a": t_a_eff,
      "t_c": t_c,
      "t_m": t_m,
      "t_step_dwell": t_step_dwell,
      "t_step_total": t_m + t_step_dwell,
      "warnings": warnings,
  }


def select_and_verify_ball_screw(
    stroke_mm: float,
    lead_mm: float,
    support_key: str,
    f_load_n: float,
    m_total_kg: float,
    kin: dict,
    target_life_hr: float,
    nut_margin_mm: float = 120.0,
) -> dict:
  """볼스크류 4대 공학 검증 (위험속도, DmN, N단위 좌굴하중, 미스미 기준 이동거리 가중 수명 Lh)."""
  factors = BS_SUPPORT_FACTORS[support_key]
  a2 = factors["a2"]
  n2 = factors["n2"]

  l_b_mm = stroke_mm + nut_margin_mm
  l_rev_m = lead_mm / 1000.0
  n_screw_max = (kin["v_max_ms"] * 60.0) / max(l_rev_m, 1e-5)
  n_screw_mean = kin["travel_m_per_min"] / max(l_rev_m, 1e-5)

  f_acc = f_load_n + m_total_kg * kin["accel_ms2"]
  f_const = f_load_n
  f_dec = abs(f_load_n - m_total_kg * kin["accel_ms2"])
  f_max_n = max(f_acc, f_const, f_dec)

  t_a, t_c = kin["t_a"], kin["t_c"]
  denom_dist = max(t_a + t_c, 1e-5)
  f_mean_n = (
      (
          ((f_acc**3) * 0.5 * t_a)
          + ((f_const**3) * t_c)
          + ((f_dec**3) * 0.5 * t_a)
      )
      / denom_dist
  ) ** (1.0 / 3.0)
  f_w = 1.2

  chosen = None
  eval_records = []
  for spec in BALL_SCREW_SPECS:
    d_r = spec["d_root"]
    d_m = spec["d_m"]
    n_crit_allow = a2 * (d_r / (l_b_mm**2)) * 1e7
    n_dmn_allow = 70000.0 / d_m
    n_allow = min(n_crit_allow, n_dmn_allow)
    p_buckling_allow_n = n2 * ((d_r**4) / (l_b_mm**2)) * 1e4
    life_hr = ((spec["Ca_N"] / (f_w * max(f_mean_n, 1.0))) ** 3) * (
        1e6 / (60.0 * max(n_screw_mean, 0.1))
    )
    static_sf = spec["C0a_N"] / max(f_max_n, 1.0)

    passed = (
        (n_screw_max <= n_allow)
        and (f_max_n <= p_buckling_allow_n)
        and (life_hr >= target_life_hr)
        and (static_sf >= 2.0)
    )
    rec = {
        **spec,
        "l_b_mm": l_b_mm,
        "n_screw_max": n_screw_max,
        "n_crit_allow": n_crit_allow,
        "n_dmn_allow": n_dmn_allow,
        "n_allow": n_allow,
        "f_max_n": f_max_n,
        "p_buckling_allow_n": p_buckling_allow_n,
        "life_hr": life_hr,
        "passed": passed,
    }
    eval_records.append(rec)
    if passed and chosen is None:
      chosen = rec

  is_fallback = False
  if chosen is None:
    chosen = eval_records[-1]
    is_fallback = True

  d_s_m = chosen["d_nom"] / 1000.0
  l_s_m = l_b_mm / 1000.0
  j_screw = (math.pi * STEEL_DENSITY * l_s_m * (d_s_m**4)) / 32.0

  return {
      **chosen,
      "j_screw": j_screw,
      "is_fallback": is_fallback,
      "support_unit": factors["unit"],
  }


def select_and_verify_timing_belt(
    is_auto: bool,
    auto_family_pref: str,
    manual_profile_key: str,
    manual_teeth: int,
    manual_width_mm: int,
    pulley_mat: str,
    stroke_mm: float,
    lm_span_mm: float,
    m_total_kg: float,
    theta_rad: float,
    mu_guide: float,
    ext_force_n: float,
    kin: dict,
    is_cpm_mode: bool,
) -> dict:
  """5대 표준 타이밍 벨트(S3M/S5M/AT5/S8M/AT10) 규격 선정, 허용 장력 검증 및 오픈엔드 발주 길이 산출."""
  rho_pulley = 2700.0 if "알루미늄" in pulley_mat else STEEL_DENSITY
  k_s = 1.60 if theta_rad > 0.0 else (1.45 if is_cpm_mode else 1.30)

  def eval_combo(prof_key: str, z_t: int, b_mm: int) -> dict:
    spec = TIMING_BELT_SPECS[prof_key]
    p_mm = spec["pitch_mm"]
    l_rev_mm = p_mm * z_t
    l_rev_m = l_rev_mm / 1000.0
    d_p_mm = l_rev_mm / math.pi

    l_belt_calc_mm = (
        2.0 * (stroke_mm + lm_span_mm + 80.0) + (math.pi * d_p_mm) + 120.0
    )
    l_belt_order_mm = int(math.ceil(l_belt_calc_mm / 100.0) * 100)
    m_belt_kg = (
        (l_belt_calc_mm / 1000.0) * b_mm * spec["unit_mass_kg_m_mm"]
    )

    m_linear_eff_kg = m_total_kg + m_belt_kg
    f_load_n = ext_force_n + m_linear_eff_kg * G_ACCEL * (
        math.sin(theta_rad) + mu_guide * math.cos(theta_rad)
    )
    f_eff_max_n = f_load_n + m_linear_eff_kg * kin["accel_ms2"]
    f_design_n = k_s * f_eff_max_n

    z_mesh = z_t // 2
    k_z = 1.0 if z_mesh >= 6 else max(0.4, 1.0 - 0.2 * (6 - z_mesh))
    k_v = 10.0 / (10.0 + kin["v_max_ms"])
    f_allow_n = spec["allow_tension_n_per_mm"] * b_mm * k_z * k_v
    belt_sf = f_allow_n / max(f_eff_max_n, 1.0)

    n_pulley_max_rpm = (kin["v_max_ms"] * 60.0) / max(l_rev_m, 1e-5)

    d_p_m = d_p_mm / 1000.0
    w_p_m = (b_mm + 6.0) / 1000.0
    j_pulleys_rot = (math.pi * rho_pulley * w_p_m * (d_p_m**4)) / 16.0

    tension_ok = f_design_n <= f_allow_n
    speed_ok = kin["v_max_ms"] <= 10.0
    passed = tension_ok and speed_ok

    return {
        "profile_key": prof_key,
        "code": spec["code"],
        "pitch_mm": p_mm,
        "z_teeth": int(z_t),
        "z_mesh": int(z_mesh),
        "width_mm": int(b_mm),
        "d_p_mm": d_p_mm,
        "l_rev_mm": l_rev_mm,
        "l_rev_m": l_rev_m,
        "l_belt_calc_mm": l_belt_calc_mm,
        "l_belt_order_mm": l_belt_order_mm,
        "m_belt_kg": m_belt_kg,
        "m_linear_eff_kg": m_linear_eff_kg,
        "f_load_n": f_load_n,
        "f_eff_max_n": f_eff_max_n,
        "k_s": k_s,
        "f_design_n": f_design_n,
        "f_allow_n": f_allow_n,
        "belt_sf": belt_sf,
        "n_pulley_max_rpm": n_pulley_max_rpm,
        "j_pulleys_rot": j_pulleys_rot,
        "cord_desc": spec["cord_desc"],
        "tension_ok": tension_ok,
        "speed_ok": speed_ok,
        "passed": passed,
    }

  def find_best_auto(family_filter: str) -> tuple[dict, bool]:
    if "AT 계열" in family_filter:
      prof_keys = [
          k for k, v in TIMING_BELT_SPECS.items() if v["family"] == "AT"
      ]
    elif "HTD-S" in family_filter:
      prof_keys = [
          k for k, v in TIMING_BELT_SPECS.items() if v["family"] == "HTD-S"
      ]
    else:
      prof_keys = list(TIMING_BELT_SPECS.keys())

    if m_total_kg >= 40.0 or stroke_mm >= 1800.0:
      min_prac_w = 25
    elif m_total_kg >= 10.0 or stroke_mm >= 600.0:
      min_prac_w = 15
    else:
      min_prac_w = 6

    last_eval = None
    for p_key in prof_keys:
      sp = TIMING_BELT_SPECS[p_key]
      if (
          stroke_mm > sp["max_auto_stroke_mm"]
          or m_total_kg > sp["max_auto_mass_kg"]
      ):
        continue

      cand_teeth = [z for z in sp["std_teeth"] if z >= 24] or sp["std_teeth"]
      z_opt = cand_teeth[-1]
      for z_cand in cand_teeth:
        n_test = (kin["v_max_ms"] * 60.0) / (
            (sp["pitch_mm"] * z_cand) / 1000.0
        )
        if n_test <= 1500.0:
          z_opt = z_cand
          break

      for w_cand in sp["std_widths"]:
        if w_cand < min_prac_w:
          continue
        res = eval_combo(p_key, z_opt, w_cand)
        last_eval = res
        if res["passed"]:
          return res, False

    if last_eval is None:
      fb_key = prof_keys[-1]
      fb_sp = TIMING_BELT_SPECS[fb_key]
      last_eval = eval_combo(
          fb_key, fb_sp["std_teeth"][-2], fb_sp["std_widths"][-1]
      )
    return last_eval, True

  if is_auto:
    chosen, is_fb = find_best_auto(auto_family_pref)
    return {**chosen, "is_fallback": is_fb, "rec_upgrade_txt": None}

  chosen = eval_combo(manual_profile_key, manual_teeth, manual_width_mm)
  rec_txt = None
  if not chosen["passed"]:
    auto_alt, _ = find_best_auto("전체")
    if auto_alt["passed"]:
      rec_txt = (
          f"{auto_alt['code']} 치형 / 폭 {auto_alt['width_mm']}mm "
          f"(풀리 {auto_alt['z_teeth']}T, 허용장력 {auto_alt['f_allow_n']:.0f}N)"
      )
    else:
      rec_txt = "랙앤피니언 또는 볼스크류 구동 전환 권장 (벨트 허용장력 한계 초과)"

  return {
      **chosen,
      "is_fallback": not chosen["passed"],
      "rec_upgrade_txt": rec_txt,
  }


def verify_rack_and_pinion(
    module_mm: float,
    z_pinion: int,
    face_width_mm: float,
    rack_tooth_type: str,
    rack_mat_key: str,
    f_load_n: float,
    m_total_kg: float,
    kin: dict,
    stroke_mm: float,
    lm_span_mm: float,
) -> dict:
  """랙앤피니언 기구학·피니언 회전관성 및 루이스(Lewis) 굽힘 허용 접선력 검증."""
  d_p_mm = module_mm * z_pinion
  l_rev_m = (math.pi * d_p_mm) / 1000.0

  d_p_m = d_p_mm / 1000.0
  b_p_m = face_width_mm / 1000.0
  j_pinion = (math.pi * STEEL_DENSITY * b_p_m * (d_p_m**4)) / 32.0

  f_t_max_n = f_load_n + m_total_kg * kin["accel_ms2"]
  sigma_lim = RACK_MATERIAL_STRESS[rack_mat_key]
  y_lewis = max(0.25, 0.484 - (2.87 / max(z_pinion, 12)))
  k_v = 6.0 / (6.0 + kin["v_max_ms"])
  k_helix = 1.25 if "헬리컬" in rack_tooth_type else 1.0

  f_t_allow_n = sigma_lim * face_width_mm * module_mm * y_lewis * k_v * k_helix
  tooth_sf = f_t_allow_n / max(f_t_max_n, 1.0)
  passed = f_t_max_n <= f_t_allow_n

  req_m_calc = math.sqrt(
      f_t_max_n / max(10.0 * sigma_lim * y_lewis * k_v * k_helix, 1e-3)
  )
  rec_module = next(
      (m for m in STANDARD_RACK_MODULES if m >= req_m_calc),
      STANDARD_RACK_MODULES[-1],
  )

  rack_req_len_mm = stroke_mm + lm_span_mm + 150.0
  rack_seg_qty = max(1, math.ceil(rack_req_len_mm / 1000.0))

  return {
      "d_p_mm": d_p_mm,
      "l_rev_m": l_rev_m,
      "j_pinion": j_pinion,
      "f_t_max_n": f_t_max_n,
      "f_t_allow_n": f_t_allow_n,
      "tooth_sf": tooth_sf,
      "passed": passed,
      "rec_module": rec_module,
      "rack_req_len_mm": rack_req_len_mm,
      "rack_seg_qty": int(rack_seg_qty),
  }


def select_and_verify_lm_guide(
    m_total_kg: float,
    theta_rad: float,
    kin: dict,
    h_cg_mm: float,
    l_span_mm: float,
    target_life_hr: float,
) -> dict:
  """설치 각도·가감속 오버행 모멘트, 접촉계수(fc=0.81) 및 미스미 이동거리 가중 평균하중 기반 LM 가이드 검증."""
  l_span_mm = max(l_span_mm, 20.0)
  h_cg_mm = max(h_cg_mm, 0.0)

  p_normal = (m_total_kg * G_ACCEL * math.cos(theta_rad)) / 4.0
  p_gravity_moment = (
      m_total_kg * G_ACCEL * math.sin(theta_rad) * h_cg_mm
  ) / (2.0 * l_span_mm)
  p_accel_moment = (m_total_kg * kin["accel_ms2"] * h_cg_mm) / (2.0 * l_span_mm)

  p_const = p_normal + p_gravity_moment
  p_max = p_const + p_accel_moment

  t_a, t_c = kin["t_a"], kin["t_c"]
  denom_dist = max(t_a + t_c, 1e-5)
  p_mean = ((((p_max**3) * t_a) + ((p_const**3) * t_c)) / denom_dist) ** (
      1.0 / 3.0
  )

  f_c = 0.81
  f_w = 1.3
  hourly_travel_km = max((kin["travel_m_per_min"] * 60.0) / 1000.0, 1e-5)

  chosen = None
  records = []
  for spec in LM_GUIDE_SPECS:
    life_km = 50.0 * (((f_c * spec["C_N"]) / (f_w * max(p_mean, 1.0))) ** 3)
    life_hr = life_km / hourly_travel_km
    f_s = spec["C0_N"] / max(p_max, 1.0)
    passed = (life_hr >= target_life_hr) and (f_s >= 3.0)
    rec = {
        **spec,
        "p_max_n": p_max,
        "p_mean_n": p_mean,
        "life_hr": life_hr,
        "f_s": f_s,
        "passed": passed,
    }
    records.append(rec)
    if passed and chosen is None:
      chosen = rec

  is_fallback = False
  if chosen is None:
    chosen = records[-1]
    is_fallback = True

  return {**chosen, "is_fallback": is_fallback}


def select_and_verify_cross_roller_bearing(
    table_dia_mm: float,
    table_thick_mm: float,
    m_rot_total_kg: float,
    unbal_mass_kg: float,
    station_pcd_mm: float,
    theta_rad: float,
    ext_force_n: float,
    n_table_mean_rpm: float,
    target_life_hr: float,
) -> dict:
  """인덱스 테이블용 THK 크로스롤러 베어링(RU 시리즈) 등가하중·정적안전율·수명(p=10/3) 검증."""
  f_axial_n = m_rot_total_kg * G_ACCEL * math.cos(theta_rad)
  f_radial_n = m_rot_total_kg * G_ACCEL * math.sin(theta_rad) + ext_force_n
  m_overturn_n_mm = (
      (unbal_mass_kg * G_ACCEL * math.cos(theta_rad) * station_pcd_mm)
      + (
          m_rot_total_kg
          * G_ACCEL
          * math.sin(theta_rad)
          * (table_thick_mm / 2.0 + 30.0)
      )
      + (ext_force_n * (table_thick_mm + 30.0))
  )

  f_w = 1.5
  chosen = None
  records = []
  for spec in CROSS_ROLLER_SPECS:
    dp = spec["dp_mm"]
    rad_equiv = f_radial_n + (2.0 * m_overturn_n_mm / dp)
    if rad_equiv <= 1e-6:
      p_dyn_n = 0.67 * f_axial_n
    else:
      ratio_fa = f_axial_n / rad_equiv
      x_fac, y_fac = (1.0, 0.45) if ratio_fa <= 1.5 else (0.67, 0.67)
      p_dyn_n = x_fac * rad_equiv + y_fac * f_axial_n

    p_stat_n = rad_equiv + 0.44 * f_axial_n
    f_s = spec["C0_N"] / max(p_stat_n, 1.0)
    life_hr = ((spec["C_N"] / (f_w * max(p_dyn_n, 1.0))) ** (10.0 / 3.0)) * (
        1e6 / (60.0 * max(n_table_mean_rpm, 0.05))
    )
    geom_ok = dp >= (0.32 * table_dia_mm)
    passed = geom_ok and (f_s >= 3.0) and (life_hr >= target_life_hr)

    rec = {
        **spec,
        "p_dyn_n": p_dyn_n,
        "p_stat_n": p_stat_n,
        "f_s": f_s,
        "life_hr": life_hr,
        "passed": passed,
    }
    records.append(rec)
    if passed and chosen is None:
      chosen = rec

  is_fallback = False
  if chosen is None:
    chosen = records[-1]
    is_fallback = True

  return {**chosen, "is_fallback": is_fallback}


def evaluate_servo_for_ratio(
    ratio_i: float,
    n_out_max_rpm: float,
    t_out_load: float,
    j_out_load: float,
    kin_timing: dict,
    safety_factor: float,
    allow_inertia_ratio: float,
    needs_holding_torque: bool,
    is_rotary_table: bool = False,
) -> tuple[list, list]:
  """감속기 출력단 기준 통합 인터페이스(직선 3대 기구 + 회전 인덱스 테이블 공통) 서보 검증."""
  if ratio_i == 1.0:
    eta_gear = 1.0
  elif ratio_i <= 10.0:
    eta_gear = 0.90
  else:
    eta_gear = 0.85

  n_motor_rpm = n_out_max_rpm * ratio_i
  alpha_motor = (2.0 * math.pi * n_motor_rpm) / (
      60.0 * max(kin_timing["t_a"], 1e-3)
  )

  t_load = t_out_load / (ratio_i * eta_gear)
  j_load_ref = j_out_load / (ratio_i**2)

  passed_list = []
  diag_list = []

  for srv in PANASONIC_SERVOS:
    flange = srv["flange"]
    red_info = SHIMPO_REDUCERS[flange]
    j_red = 0.0 if ratio_i == 1.0 else red_info["inertia"]
    j_load_total = j_load_ref + j_red
    inertia_ratio = j_load_total / srv["rotor_inertia"]

    t_accel = (
        srv["rotor_inertia"] + j_red + (j_load_ref / eta_gear)
    ) * alpha_motor
    t_peak = abs(t_load) + t_accel
    t_hold = t_load if needs_holding_torque else 0.0

    t_a = kin_timing["t_a"]
    t_c = kin_timing["t_c"]
    t_dwell = kin_timing["t_step_dwell"]
    t_total = max(kin_timing["t_step_total"], 1e-5)

    t_rms = math.sqrt(
        (
            ((t_load + t_accel) ** 2) * t_a
            + (t_load**2) * t_c
            + ((t_load - t_accel) ** 2) * t_a
            + (t_hold**2) * t_dwell
        )
        / t_total
    )

    t_peak_sf = t_peak * safety_factor
    t_rms_sf = t_rms * safety_factor

    out_peak_torque = t_peak_sf * ratio_i * eta_gear
    out_rms_torque = t_rms_sf * ratio_i * eta_gear
    if ratio_i == 1.0:
      reducer_ok = True
    else:
      reducer_ok = (out_peak_torque <= red_info["allow_peak_torque"]) and (
          out_rms_torque <= red_info["allow_rated_torque"]
      )

    rpm_ok = n_motor_rpm <= srv["rated_rpm"]
    peak_ok = t_peak_sf <= (0.8 * srv["max_torque"])
    rms_ok = t_rms_sf <= srv["rated_torque"]
    inertia_ok = inertia_ratio <= allow_inertia_ratio

    red_series_name = (
        red_info["rotary_series"] if is_rotary_table else red_info["series"]
    )

    record = {
        "servo": srv,
        "ratio_i": ratio_i,
        "n_out_max_rpm": n_out_max_rpm,
        "n_motor_rpm": n_motor_rpm,
        "t_load": t_load,
        "t_accel": t_accel,
        "t_peak_sf": t_peak_sf,
        "t_rms_sf": t_rms_sf,
        "j_load_total": j_load_total,
        "inertia_ratio": inertia_ratio,
        "reducer_series": red_series_name,
        "reducer_allow_rated": red_info["allow_rated_torque"],
        "reducer_allow_peak": red_info["allow_peak_torque"],
        "out_peak_torque": out_peak_torque,
        "out_rms_torque": out_rms_torque,
        "rpm_ok": rpm_ok,
        "peak_ok": peak_ok,
        "rms_ok": rms_ok,
        "inertia_ok": inertia_ok,
        "reducer_ok": reducer_ok,
    }

    if rpm_ok and peak_ok and rms_ok and inertia_ok and reducer_ok:
      passed_list.append(record)
    else:
      diag_list.append(record)

  return passed_list, diag_list


# ==============================================================================
# 4. 초기 세션 부팅 (로컬 JSON 파일 자동 복원) 및 상단 프로젝트 관리 바
# ==============================================================================
if "projects" not in st.session_state:
  loaded_db = load_db_from_disk()
  if loaded_db is not None:
    st.session_state.projects = loaded_db["projects"]
    restored_proj = loaded_db.get("last_selected_project")
    if restored_proj in st.session_state.projects:
      st.session_state["top_proj_select"] = restored_proj
    restored_axis = loaded_db.get("last_selected_axis")
    if restored_axis in DEFAULT_AXES:
      st.session_state["top_axis_select"] = restored_axis
    st.session_state["_last_saved_time"] = (
        f"로컬 파일 복원 완료 ({os.path.basename(DB_FILE_PATH)})"
    )
  else:
    st.session_state.projects = {
        "자동화 장비 1호기": make_empty_project("기본 프로젝트")
    }
    st.session_state["_last_saved_time"] = "신규 세션"

st.title("⚙️ FA 자동화 종합 설계·선정 / 구매품 툴 (최적 가감속 & 표준 벨트규격 통합)")
st.write(
    "볼스크류 · 표준 타이밍벨트(S3M~AT10) · 랙앤피니언 · 인덱스 테이블 · AC 컨베이어의 "
    "최적 가감속 프로파일(1/3 법칙) 및 BOM이 실시간 검증·자동 저장됩니다."
)

top_col1, top_col2, top_col3 = st.columns([2.2, 2.0, 1.0])
with top_col1:
  project_list = list(st.session_state.projects.keys())
  if (
      "top_proj_select" not in st.session_state
      or st.session_state["top_proj_select"] not in project_list
  ):
    st.session_state["top_proj_select"] = project_list[0]
  selected_project = st.selectbox(
      "📁 저장된 프로젝트 선택", project_list, key="top_proj_select"
  )
with top_col2:
  new_project_name = st.text_input(
      "새 프로젝트 / 복제할 프로젝트 이름", value="", key="new_proj_input"
  )
with top_col3:
  st.write("")
  if st.button("➕ 프로젝트 생성", use_container_width=True):
    clean_name = new_project_name.strip()
    if clean_name and clean_name not in st.session_state.projects:
      st.session_state.projects[clean_name] = make_empty_project()
      st.session_state["top_proj_select"] = clean_name
      save_db_to_disk(clean_name, DEFAULT_AXES[0], force=True)
      st.rerun()
    elif not clean_name:
      st.warning("생성할 프로젝트 이름을 입력해 주세요.")
    else:
      st.warning("이미 존재하는 프로젝트 이름입니다.")

with st.expander(
    f"💾 로컬 자동 저장 & 프로젝트 복제·백업 관리 "
    f"(최근 상태: {st.session_state.get('_last_saved_time', '-')})",
    expanded=False,
):
  st.caption(f"📂 로컬 자동 저장 경로: `{DB_FILE_PATH}`")
  mgr_c1, mgr_c2, mgr_c3 = st.columns([1.2, 1.2, 1.6])

  with mgr_c1:
    if st.button("📋 현재 프로젝트 복제 (파생 호기 생성)", use_container_width=True):
      target_copy_name = (
          new_project_name.strip()
          if new_project_name.strip()
          else f"{selected_project}_복사본"
      )
      suffix_idx = 2
      base_copy_name = target_copy_name
      while target_copy_name in st.session_state.projects:
        target_copy_name = f"{base_copy_name}_{suffix_idx}"
        suffix_idx += 1

      st.session_state.projects[target_copy_name] = copy.deepcopy(
          st.session_state.projects[selected_project]
      )
      st.session_state.projects[target_copy_name]["type"] = "복제 파생 프로젝트"
      st.session_state["top_proj_select"] = target_copy_name
      save_db_to_disk(target_copy_name, DEFAULT_AXES[0], force=True)
      st.rerun()

  with mgr_c2:
    if st.button("🗑️ 현재 프로젝트 삭제", use_container_width=True):
      if len(st.session_state.projects) > 1:
        del st.session_state.projects[selected_project]
        for k in list(st.session_state.keys()):
          if k.endswith(tuple(f"_{selected_project}_{ax}" for ax in DEFAULT_AXES)):
            del st.session_state[k]
        next_proj = list(st.session_state.projects.keys())[0]
        st.session_state["top_proj_select"] = next_proj
        save_db_to_disk(next_proj, DEFAULT_AXES[0], force=True)
        st.rerun()
      else:
        st.warning("최소 1개의 프로젝트는 유지되어야 합니다.")

  with mgr_c3:
    current_axis_for_export = st.session_state.get(
        "top_axis_select", DEFAULT_AXES[0]
    )
    json_backup_str = build_export_payload(
        selected_project, current_axis_for_export
    )
    st.download_button(
        label="📤 전체 프로젝트 JSON 백업 파일 내보내기 (.json)",
        data=json_backup_str.encode("utf-8"),
        file_name=f"FA_Projects_Backup_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        use_container_width=True,
    )

  up_c1, up_c2, up_c3 = st.columns([2.2, 1.2, 1.0])
  with up_c1:
    uploaded_json = st.file_uploader(
        "JSON 백업 파일 불러오기 (.json)",
        type=["json"],
        label_visibility="collapsed",
    )
  with up_c2:
    restore_mode = st.radio(
        "복원 방식",
        ["기존 목록에 병합", "전체 덮어쓰기"],
        horizontal=True,
        label_visibility="collapsed",
    )
  with up_c3:
    if st.button("📂 JSON 복원 적용", use_container_width=True):
      if uploaded_json is None:
        st.warning("먼저 복원할 .json 파일을 선택해 주세요.")
      else:
        try:
          imported_data = json.loads(uploaded_json.getvalue().decode("utf-8"))
          imported_projs = imported_data.get("projects", {})
          if not isinstance(imported_projs, dict) or not imported_projs:
            st.error("유효한 프로젝트 데이터가 없는 JSON 파일입니다.")
          else:
            for p_val in imported_projs.values():
              p_val.setdefault("axis_data", {})
              for ax in DEFAULT_AXES:
                p_val["axis_data"].setdefault(ax, {})

            if "덮어쓰기" in restore_mode:
              st.session_state.projects = imported_projs
            else:
              st.session_state.projects.update(imported_projs)

            for k in list(st.session_state.keys()):
              if any(k.endswith(f"_{ax}") for ax in DEFAULT_AXES):
                del st.session_state[k]

            first_imported = imported_data.get(
                "last_selected_project", list(imported_projs.keys())[0]
            )
            if first_imported in st.session_state.projects:
              st.session_state["top_proj_select"] = first_imported
            save_db_to_disk(
                st.session_state["top_proj_select"], DEFAULT_AXES[0], force=True
            )
            st.success("JSON 프로젝트 데이터가 복원되었습니다!")
            st.rerun()
        except Exception as exc:
          st.error(f"JSON 파일 파싱 오류: {exc}")

current_proj_data = st.session_state.projects[selected_project]
for ax_key in DEFAULT_AXES:
  current_proj_data["axis_data"].setdefault(ax_key, {})

st.markdown("---")

ax_bar_c1, ax_bar_c2 = st.columns([2.2, 1.8])
with ax_bar_c1:
  if (
      "top_axis_select" not in st.session_state
      or st.session_state["top_axis_select"] not in DEFAULT_AXES
  ):
    st.session_state["top_axis_select"] = DEFAULT_AXES[0]
  axis_selection = st.selectbox(
      "📐 설계 축 선택", DEFAULT_AXES, key="top_axis_select"
  )

key_prefix = f"{selected_project}_{axis_selection}"
saved_axis_bundle = current_proj_data["axis_data"].get(axis_selection, {})
saved_inputs = saved_axis_bundle.get("inputs", {})
recorded_inputs = copy.deepcopy(saved_inputs)

with ax_bar_c2:
  st.write("")
  include_axis_in_bom = ui_check(
      "inc_bom",
      f"✅ '{axis_selection}'을 프로젝트 전 축 통합 BOM에 포함",
      saved_axis_bundle.get("include_in_bom", True),
      saved_inputs,
      key_prefix,
      recorded_inputs,
      help_txt="사용하지 않는 축(예: 2축 설비의 Z축·Θ축)은 체크를 해제하면 전 축 통합 BOM에서 제외됩니다.",
  )

# ==============================================================================
# 5. 좌우 분할 메인 레이아웃
# ==============================================================================
main_col, bom_col = st.columns([1.58, 1.0])

with main_col:
  # ----------------------------------------------------------------------------
  # [1단계] 구동부 섹션
  # ----------------------------------------------------------------------------
  with st.expander(
      f"▶ 1단계: 구동부 [{axis_selection}] (서보 4대 기구 / AC 컨베이어 & 감속기)",
      expanded=True,
  ):
    col_a, col_b = st.columns(2)

    with col_a:
      st.subheader("🛠️ 모터·기구 및 하중 조건")
      motor_type = ui_select(
          "m_type",
          f"구동원 타입 ({axis_selection})",
          [
              "파나소닉 서보 + 감속기/직결 구동",
              "AC 인덕션 기어드 모터 (컨베이어)",
          ],
          saved_inputs,
          key_prefix,
          recorded_inputs,
      )

      default_dir_idx = 1 if "Z축" in axis_selection else 0
      transport_dir = ui_select(
          "dir",
          "설치 방향 (수평 / 수직 / 경사)",
          [
              "수평 설치 (Horizontal, 0°)",
              "수직 설치 (Vertical, 90°)",
              "경사 설치 (Inclined)",
          ],
          saved_inputs,
          key_prefix,
          recorded_inputs,
          default_idx=default_dir_idx,
      )

      if "수직" in transport_dir:
        incline_deg = 90.0
      elif "경사" in transport_dir:
        incline_deg = ui_float(
            "inc",
            "설치 경사 각도 θ (°)",
            15.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=1.0,
            max_val=89.0,
            step=1.0,
        )
      else:
        incline_deg = 0.0
      theta_rad = math.radians(incline_deg)

      if "파나소닉 서보" in motor_type:
        default_mech_idx = 3 if "Θ축" in axis_selection else 0
        drive_mechanism = ui_radio(
            "mech",
            "서보 동력전달 기구 선택",
            [
                "볼스크류 구동 (직결 / 감속기)",
                "타이밍 벨트 · 풀리 구동",
                "랙앤피니언 (Rack & Pinion) 구동",
                "인덱스 테이블 (회전축) 구동",
            ],
            saved_inputs,
            key_prefix,
            recorded_inputs,
            default_idx=default_mech_idx,
        )
        if "수직" in transport_dir and "타이밍 벨트" in drive_mechanism:
          st.warning(
              "⚠️ 수직 리프트에 타이밍 벨트 적용 시 벨트 파단 낙하 위험이 있으므로 "
              "낙하방지 스토퍼/카운터웨이트를 병행하거나 볼스크류 구동을 권장합니다."
          )
      else:
        drive_mechanism = "벨트/롤러 컨베이어"

      is_rotary_mode = (
          "파나소닉 서보" in motor_type and "인덱스 테이블" in drive_mechanism
      )

      # [이송물 / 스테이션 워크 중량 설정]
      st.markdown("---")
      title_col1, title_col2 = st.columns([2.1, 1.9])
      with title_col1:
        st.markdown("📦 **[이송물(워크) 중량 설정]**")
      with title_col2:
        enable_weight_setting = ui_check(
            "w_toggle",
            "이송물 중량 설정 켜기",
            True,
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )

      parts_state_key = f"parts_list_{key_prefix}"
      if parts_state_key not in st.session_state:
        st.session_state[parts_state_key] = copy.deepcopy(
            saved_inputs.get("parts_list", [])
        )

      work_weight_kg = 0.0
      if enable_weight_setting:
        weight_input_method = ui_radio(
            "w_method",
            "워크(제품) 중량 산정 방식",
            ["직접 입력 (무게)", "재질별 부피·밀도 다중 부품 계산"],
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )

        if "직접 입력" in weight_input_method:
          w_c1, w_c2 = st.columns([1, 2])
          weight_unit = ui_select(
              "gb_unit",
              "단위",
              ["kg", "g"],
              saved_inputs,
              key_prefix,
              recorded_inputs,
              container=w_c1,
          )
          w_label = (
              "스테이션당 워크(제품) 1개 무게"
              if is_rotary_mode
              else "단일 이송물(워크) 무게"
          )
          default_w = 2.0 if is_rotary_mode else 10.0
          raw_weight = ui_float(
              "gb_w",
              w_label,
              default_w,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.5,
              container=w_c2,
          )
          work_weight_kg = (
              raw_weight / 1000.0 if weight_unit == "g" else raw_weight
          )
        else:
          st.caption(
              "💡 도면 치수(직경 Ø 기준)로 개별 부품 무게를 계산하고 여러 부품을 누적 합산할 수 있습니다."
          )
          part_label = ui_text(
              "plabel",
              "부품명 (선택)",
              "베이스 플레이트",
              saved_inputs,
              key_prefix,
              recorded_inputs,
          )
          selected_material = ui_select(
              "mat",
              "부품 재질",
              list(MATERIAL_DENSITIES.keys()),
              saved_inputs,
              key_prefix,
              recorded_inputs,
          )
          density_g_cm3 = MATERIAL_DENSITIES[selected_material]

          m_shape = ui_select(
              "shape",
              "형상 선택",
              ["직육면체 (판재/블록)", "원기둥 / 중공축 (축/롤러/파이프, 직경 Ø)"],
              saved_inputs,
              key_prefix,
              recorded_inputs,
          )

          dim_error = False
          if "직육면체" in m_shape:
            cd1, cd2, cd3 = st.columns(3)
            dim_l = ui_float(
                "dl",
                "가로 (mm)",
                200.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=1.0,
                step=10.0,
                container=cd1,
            )
            dim_w = ui_float(
                "dw",
                "세로 (mm)",
                150.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=1.0,
                step=10.0,
                container=cd2,
            )
            dim_h = ui_float(
                "dh",
                "두께 (mm)",
                12.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=0.1,
                step=1.0,
                container=cd3,
            )
            volume_cm3 = (dim_l * dim_w * dim_h) / 1000.0
          else:
            cd1, cd2, cd3 = st.columns(3)
            dim_do = ui_float(
                "ddo",
                "외경 ØDo (mm)",
                50.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=1.0,
                step=1.0,
                container=cd1,
            )
            dim_di = ui_float(
                "ddi",
                "내경 ØDi (mm, 중실=0)",
                0.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=0.0,
                step=1.0,
                container=cd2,
            )
            dim_len = ui_float(
                "dcl",
                "길이 L (mm)",
                100.0,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=1.0,
                step=10.0,
                container=cd3,
            )
            if dim_di >= dim_do:
              st.error("중공 내경(ØDi)은 외경(ØDo)보다 작아야 합니다.")
              volume_cm3 = 0.0
              dim_error = True
            else:
              volume_cm3 = (
                  (math.pi * ((dim_do**2) - (dim_di**2)) / 4.0) * dim_len / 1000.0
              )

          part_qty = ui_int(
              "pqty",
              "수량 (ea)",
              1,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=1,
              step=1,
          )
          single_calc_kg = (volume_cm3 * density_g_cm3 * part_qty) / 1000.0

          btn_c1, btn_c2 = st.columns(2)
          if btn_c1.button("➕ 부품 목록에 누적 추가", key=f"add_p_{key_prefix}"):
            if not dim_error and single_calc_kg > 0:
              st.session_state[parts_state_key].append({
                  "부품명": part_label or "부품",
                  "재질": selected_material.split(" (")[0],
                  "수량": int(part_qty),
                  "중량(kg)": round(float(single_calc_kg), 4),
              })
          if btn_c2.button("🗑️ 누적 목록 초기화", key=f"clr_p_{key_prefix}"):
            st.session_state[parts_state_key] = []

          if st.session_state[parts_state_key]:
            parts_df = pd.DataFrame(st.session_state[parts_state_key])
            st.dataframe(parts_df, use_container_width=True, height=135)
            work_weight_kg = float(parts_df["중량(kg)"].sum())
            st.info(f"⚖️ **누적 조립체 총중량:** `{work_weight_kg:.3f} kg`")
          else:
            work_weight_kg = single_calc_kg
            st.info(
                f"⚖️ **현재 부품 계산 중량:** `{work_weight_kg:.3f} kg` "
                "(여러 부품을 합산하려면 '누적 추가'를 누르세요)"
            )

      recorded_inputs["parts_list"] = copy.deepcopy(
          st.session_state[parts_state_key]
      )

      if "파나소닉 서보" in motor_type:
        if is_rotary_mode:
          station_jig_kg = ui_float(
              "st_jig",
              "스테이션 1개당 지그(치구) 자중 (kg)",
              1.5,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.5,
              help_txt="회전 원판 자체 무게는 우측 원판 외경·두께·재질로 자동 산출됩니다.",
          )
          jig_weight_kg = 0.0
          st.caption(
              f"⚖️ 스테이션 1개당 합산 질량: **`{work_weight_kg + station_jig_kg:.3f} kg`** "
              f"(워크 `{work_weight_kg:.3f} kg` + 치구 `{station_jig_kg:.3f} kg`)"
          )
        else:
          jig_weight_kg = ui_float(
              "jig_w",
              "직선 테이블 / 지그(운반체) 자중 (kg)",
              5.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.5,
          )
          station_jig_kg = 0.0
          st.caption(
              f"⚖️ 구동부 적용 총 이동 질량: **`{work_weight_kg + jig_weight_kg:.3f} kg`** "
              f"(워크 `{work_weight_kg:.3f} kg` + 지그 `{jig_weight_kg:.3f} kg`)"
          )
      else:
        jig_weight_kg = 0.0
        station_jig_kg = 0.0

      total_moving_mass_kg = work_weight_kg + jig_weight_kg

    # --------------------------------------------------------------------------
    # 우측 컬럼 (col_b): 기구 제원 및 운동/속도 프로파일 입력
    # --------------------------------------------------------------------------
    with col_b:
      st.subheader("📏 기구 제원 및 속도 조건")

      if "AC 인덕션" in motor_type:
        st.caption("💡 벨트 두께 보정 선속도, 중량선별 계량 시간 및 AC 소요 동력 산정")
        ac_c1, ac_c2 = st.columns(2)
        ac_rpm = ui_float(
            "ac_rpm",
            "🟦 모터 정격 회전수 (RPM)",
            1750.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=100.0,
            step=50.0,
            container=ac_c1,
        )
        ac_gear_ratio = ui_float(
            "ac_ratio",
            "🟦 기어드 감속비 (i)",
            15.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=1.0,
            step=1.0,
            container=ac_c2,
        )

        ac_c3, ac_c4 = st.columns(2)
        ac_roller_dia = ui_float(
            "ac_dia",
            "🟦 구동 롤러 직경 (mm)",
            50.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=5.0,
            step=0.5,
            container=ac_c3,
        )
        ac_belt_thick = ui_float(
            "ac_bt",
            "🟦 벨트 두께 tb (mm, 롤러직결=0)",
            1.5,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=0.0,
            step=0.1,
            container=ac_c4,
        )

        use_pulley = ui_check(
            "pulley",
            "🟦 타이밍/체인 풀리 비 적용",
            False,
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )
        if use_pulley:
          p_c1, p_c2 = st.columns(2)
          ac_m_pulley = ui_float(
              "mp",
              "모터측 잇수 (Zm)",
              33.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=5.0,
              step=1.0,
              container=p_c1,
          )
          ac_r_pulley = ui_float(
              "rp",
              "롤러측 잇수 (Zr)",
              24.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=5.0,
              step=1.0,
              container=p_c2,
          )
          pulley_ratio = ac_m_pulley / max(ac_r_pulley, 1.0)
        else:
          pulley_ratio = 1.0

        use_inverter = ui_check(
            "inv",
            "🟦 인버터 주파수 변속 적용",
            False,
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )
        if use_inverter:
          f_c1, f_c2 = st.columns(2)
          ac_inv_freq = ui_float(
              "if",
              "운전 주파수 (Hz)",
              50.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=5.0,
              max_val=120.0,
              step=1.0,
              container=f_c1,
          )
          ac_base_freq = ui_float(
              "bf",
              "정격 기준 주파수 (Hz)",
              60.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=50.0,
              max_val=60.0,
              step=10.0,
              container=f_c2,
          )
          freq_ratio = ac_inv_freq / max(ac_base_freq, 1.0)
        else:
          freq_ratio = 1.0

        w_c1, w_c2 = st.columns(2)
        weighing_cv_length = ui_float(
            "w_len",
            "🟦 단위/계량 구간 길이 Lcv (mm)",
            350.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=20.0,
            step=10.0,
            container=w_c1,
        )
        total_cv_length = ui_float(
            "tot_len",
            "🟦 전체 컨베이어 총길이 (mm)",
            1000.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=50.0,
            step=50.0,
            container=w_c2,
        )

        pr_c1, pr_c2 = st.columns(2)
        product_length = ui_float(
            "p_len",
            "🟦 제품 길이 Lp (mm)",
            120.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=10.0,
            step=10.0,
            container=pr_c1,
        )
        product_gap = ui_float(
            "p_gap",
            "🟦 제품 간 간격 Gp (mm)",
            250.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=0.0,
            step=10.0,
            container=pr_c2,
        )

        cv_bed_type = ui_select(
            "cv_bed",
            "벨트 하부 지지 방식 (마찰계수 μc)",
            [
                "슬라이딩 철판/수지 베드 지지 (μc = 0.30)",
                "베어링 프리롤러 지지 (μc = 0.08)",
            ],
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )
        mu_conveyor = 0.30 if "슬라이딩" in cv_bed_type else 0.08
        cv_belt_mass_kg = 4.0

        eff_roller_dia_mm = ac_roller_dia + ac_belt_thick
        conv_speed_m_min = (
            (ac_rpm / max(ac_gear_ratio, 1.0))
            * (math.pi * eff_roller_dia_mm / 1000.0)
            * pulley_ratio
            * freq_ratio
        )
        conv_speed_mm_s = (conv_speed_m_min * 1000.0) / 60.0

        product_pitch_mm = max(product_length + product_gap, 1.0)
        q_actual_ea_min = (conv_speed_m_min * 1000.0) / product_pitch_mm
        q_weigh_max_ea_min = (conv_speed_m_min * 1000.0) / max(
            weighing_cv_length, 1.0
        )

        t_weigh_sec = (
            max(0.0, (weighing_cv_length - product_length) / conv_speed_mm_s)
            if conv_speed_mm_s > 0
            else 0.0
        )
        t_pass_sec = (
            (weighing_cv_length + product_length) / conv_speed_mm_s
            if conv_speed_mm_s > 0
            else 0.0
        )

        items_on_belt = int(
            max(1, math.ceil(total_cv_length / product_pitch_mm))
        )
        total_belt_load_kg = items_on_belt * work_weight_kg
        f_belt_n = (
            (total_belt_load_kg + cv_belt_mass_kg)
            * G_ACCEL
            * (mu_conveyor * math.cos(theta_rad) + math.sin(theta_rad))
        )
        eta_ac_total = 0.75 * (0.95 if use_pulley else 1.0)
        ac_safety_factor = 1.8
        p_req_w = (
            (f_belt_n * conv_speed_m_min) / (60.0 * eta_ac_total)
        ) * ac_safety_factor

        matched_ac_w, matched_inv = AC_MOTOR_LINEUP[-1]
        for std_w, inv_desc in AC_MOTOR_LINEUP:
          if std_w >= p_req_w:
            matched_ac_w, matched_inv = std_w, inv_desc
            break

        stroke_mm = total_cv_length

      elif is_rotary_mode:
        # [서보 - 4. 인덱스 테이블 (회전축) 제원 및 각속도 프로파일 입력]
        st.caption("💡 원판 회전 관성(1/8·M·D²)과 다중 치구·워크 편심 관성(평행축 정리) 합산")
        rt_c1, rt_c2, rt_c3 = st.columns(3)
        table_dia_mm = ui_float(
            "rt_dia",
            "원판 외경 ØDt (mm)",
            500.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=80.0,
            step=10.0,
            container=rt_c1,
        )
        table_thick_mm = ui_float(
            "rt_thk",
            "원판 두께 Ht (mm)",
            20.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=5.0,
            step=2.0,
            container=rt_c2,
        )
        table_mat = ui_select(
            "rt_mat",
            "원판 재질",
            ["알루미늄 (A6061)", "스틸 (S45C)"],
            saved_inputs,
            key_prefix,
            recorded_inputs,
            container=rt_c3,
        )

        rt_c4, rt_c5, rt_c6 = st.columns(3)
        num_stations = ui_int(
            "rt_nst",
            "장착 스테이션 수 (ea)",
            4,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=1,
            max_val=36,
            step=1,
            container=rt_c4,
        )
        station_pcd_mm = ui_float(
            "rt_pcd",
            "장착 피치반경 Rpcd (mm)",
            180.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=10.0,
            step=10.0,
            help_txt="테이블 회전 중심에서 워크/지그 무게중심까지의 반경 거리",
            container=rt_c5,
        )
        work_radius_mm = ui_float(
            "rt_rw",
            "워크 외곽반경 rw (mm)",
            50.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=5.0,
            step=5.0,
            help_txt="워크·지그 자체 회전관성(1/2·m·r²) 반영용 대표 반경",
            container=rt_c6,
        )

        rt_c7, rt_c8 = st.columns(2)
        step_angle_deg = ui_float(
            "rt_ang",
            "1회 인덱싱 분할 각도 θ (°)",
            90.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=5.0,
            max_val=360.0,
            step=15.0,
            help_txt="예: 4분할=90°, 6분할=60°, 8분할=45°, 12분할=30°, 반전=180°",
            container=rt_c7,
        )
        sub_gear_ratio = ui_float(
            "rt_sub",
            "보조 외접기어/벨트 비 isub (직결=1)",
            1.0,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=1.0,
            max_val=10.0,
            step=0.5,
            help_txt="감속기 출력축을 테이블에 직결하면 1.0, 외접 기어/풀리로 2차 감속하면 해당 감속비 입력",
            container=rt_c8,
        )

        st.markdown("**🔄 인덱싱 동작 시간 및 가감속 설정**")
        rot_speed_mode = ui_radio(
            "rsmode",
            "인덱싱 주기 입력 기준",
            [
                "1스텝 인덱싱 회전시간 tm 직접 지정 (권장)",
                "분당 인덱싱 횟수 CPM 지정",
            ],
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )
        is_direct_time_mode = "직접 지정" in rot_speed_mode

        rt_auto_ta = ui_check(
            "rt_auto_ta",
            "⚡ 최적 가감속 시간(ta) 자동 산정 (1/3 법칙: ta = tm/3, 발열·실효토크 최소)",
            True,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            help_txt="회전 할당 시간(tm)을 가속 1/3 : 등속 1/3 : 감속 1/3으로 배분하여 모터 발열과 실효토크(Trms)를 최소화합니다.",
        )

        if is_direct_time_mode:
          rsp_c1, rsp_c2, rsp_c3 = st.columns(3)
          t_index_sec = ui_float(
              "rt_tm",
              "1스텝 회전시간 tm (s)",
              0.60,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.05,
              step=0.05,
              container=rsp_c1,
          )
          t_dwell_sec = ui_float(
              "rt_td1",
              "정지 공정대기 td (s)",
              1.00,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.10,
              container=rsp_c2,
          )
          if rt_auto_ta:
            t_accel_sec = max(t_index_sec, 0.04) / 3.0
            rt_disp_key1 = f"rt_ta1_autodisp_{key_prefix}"
            st.session_state[rt_disp_key1] = round(t_accel_sec, 3)
            rsp_c3.number_input(
                "최적 가감속 ta (s) [자동]",
                min_value=0.001,
                max_value=300.0,
                step=0.005,
                format="%.3f",
                disabled=True,
                key=rt_disp_key1,
            )
          else:
            t_accel_sec = ui_float(
                "rt_ta1",
                "가감속 시간 ta (s)",
                0.20,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=0.02,
                max_val=10.0,
                step=0.05,
                container=rsp_c3,
            )
          cpm_val = 30.0
        else:
          rsp_c1, rsp_c2, rsp_c3 = st.columns(3)
          cpm_val = ui_float(
              "rt_cpm",
              "분당 인덱싱 (CPM)",
              30.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.5,
              step=1.0,
              container=rsp_c1,
          )
          t_dwell_sec = ui_float(
              "rt_td2",
              "사이클 내 대기 td (s)",
              1.20,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.10,
              container=rsp_c2,
          )
          t_cycle_rt_prev = 60.0 / max(cpm_val, 0.1)
          t_dwell_rt_eff = (
              t_cycle_rt_prev * 0.85
              if t_dwell_sec >= t_cycle_rt_prev * 0.92
              else t_dwell_sec
          )
          t_m_rt_prev = max(t_cycle_rt_prev - t_dwell_rt_eff, 0.04)

          if rt_auto_ta:
            t_accel_sec = t_m_rt_prev / 3.0
            rt_disp_key2 = f"rt_ta2_autodisp_{key_prefix}"
            st.session_state[rt_disp_key2] = round(t_accel_sec, 3)
            rsp_c3.number_input(
                "최적 가감속 ta (s) [자동]",
                min_value=0.001,
                max_value=300.0,
                step=0.005,
                format="%.3f",
                disabled=True,
                key=rt_disp_key2,
            )
          else:
            t_accel_sec = ui_float(
                "rt_ta2",
                "가감속 시간 ta (s)",
                0.20,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=0.02,
                max_val=10.0,
                step=0.05,
                container=rsp_c3,
            )
          t_index_sec = 0.60

        rot_prev = calc_rotary_kinematics_profile(
            step_angle_deg=step_angle_deg,
            is_direct_time_mode=is_direct_time_mode,
            t_index_sec=t_index_sec,
            cpm=cpm_val,
            t_dwell=t_dwell_sec,
            t_accel=t_accel_sec,
        )
        st.caption(
            f"⏱️ **회전 프로파일 요약:** 1스텝 주기 `{rot_prev['t_step_total']:.3f}s` "
            f"→ 유효 회전 `tm = {rot_prev['t_m']:.3f}s` "
            f"(가속 `{rot_prev['t_a']:.3f}s` + 등속 `{rot_prev['t_c']:.3f}s` + 감속 `{rot_prev['t_a']:.3f}s`) | "
            f"테이블 최고 `{rot_prev['n_table_max_rpm']:.1f} RPM`"
        )

        with st.expander("⚙️ 회전축 고급 파라미터 (베어링 마찰·편심하중·허용관성비·수명)"):
          radv_c1, radv_c2 = st.columns(2)
          mu_bearing = ui_float(
              "rt_mu",
              "크로스롤러 베어링 마찰계수 μb",
              0.005,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.002,
              max_val=0.050,
              step=0.001,
              fmt="%.3f",
              container=radv_c1,
          )
          ext_force_n = ui_float(
              "rt_fext",
              "외부 접선/공정 저항력 Fext (N)",
              0.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=10.0,
              container=radv_c2,
          )
          radv_c3, radv_c4 = st.columns(2)
          allow_inertia_ratio = ui_float(
              "rt_air",
              "허용 관성비 상한 (JL/JM)",
              15.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=1.0,
              max_val=50.0,
              step=1.0,
              container=radv_c3,
          )
          target_life_hr = ui_float(
              "rt_life",
              "베어링 목표 정격수명 (hr)",
              20000.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=3000.0,
              step=1000.0,
              container=radv_c4,
          )
          default_unbal = float(work_weight_kg) if incline_deg > 0.0 else 0.0
          unbal_mass_kg = ui_float(
              "rt_unb",
              "편심 불평형 질량 munbal (kg, 대칭 균형 시 0)",
              default_unbal,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.5,
              help_txt="수직·경사 설치에서 한쪽에만 워크가 실려 중력 불평형 토크가 발생할 때 입력합니다.",
          )

        stroke_mm = table_dia_mm

      else:
        # [서보 - 직선 3대 기구: 1. 볼스크류 / 2. 타이밍 벨트 / 3. 랙앤피니언]
        default_stroke = 1500.0 if "랙앤피니언" in drive_mechanism else 500.0
        stroke_mm = ui_float(
            "stroke",
            "유효 행정 스트로크 S (mm)",
            default_stroke,
            saved_inputs,
            key_prefix,
            recorded_inputs,
            min_val=5.0,
            step=10.0,
        )

        is_tb_auto = True
        tb_auto_family = "전체 규격 중 최적 선정 (AT / HTD-S 통합)"
        tb_profile_choice = list(TIMING_BELT_SPECS.keys())[2]
        tb_teeth = 30
        tb_width_mm = 25
        pulley_mat = "알루미늄 (A6061)"

        if "볼스크류" in drive_mechanism:
          bs_c1, bs_c2 = st.columns(2)
          bs_lead_mm = ui_float(
              "bs_lead",
              "볼스크류 리드 PB (mm/rev)",
              10.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=1.0,
              step=1.0,
              help_txt="표준 규격 예: 5, 10, 16, 20, 25, 32 mm",
              container=bs_c1,
          )
          bs_grade_choice = ui_select(
              "bs_grd",
              "위치결정 정밀도 등급",
              [
                  "전조 C7급 (일반 반송 ±0.05mm)",
                  "연삭 C5급 (정밀 위치결정 ±0.01mm)",
                  "정밀연삭 C3급 (초정밀 ±0.005mm)",
              ],
              saved_inputs,
              key_prefix,
              recorded_inputs,
              container=bs_c2,
          )
          bs_support_choice = ui_select(
              "bs_sup",
              "볼스크류 베어링 지지 방식",
              list(BS_SUPPORT_FACTORS.keys()),
              saved_inputs,
              key_prefix,
              recorded_inputs,
              default_idx=0,
          )
          l_rev_m = bs_lead_mm / 1000.0
          eta_mech = 0.90
          t_preload = 0.08

        elif "타이밍 벨트" in drive_mechanism:
          tb_mode = ui_radio(
              "tb_mode",
              "타이밍 벨트 · 풀리 규격 결정 방식",
              [
                  "자동 최적 규격 추천 (하중·속도 기반 치형·벨트폭 자동 선정)",
                  "표준 규격 직접 선택 (S3M / S5M / AT5 / S8M / AT10)",
              ],
              saved_inputs,
              key_prefix,
              recorded_inputs,
              default_idx=0,
          )
          is_tb_auto = "자동" in tb_mode

          if is_tb_auto:
            tba_c1, tba_c2 = st.columns([1.6, 1.0])
            tb_auto_family = ui_select(
                "tb_fam",
                "선호 벨트 치형 계열",
                [
                    "전체 규격 중 최적 선정 (AT / HTD-S 통합)",
                    "AT 계열 우선 (AT5 · AT10 고강성 PU 스틸코드)",
                    "HTD-S 계열 우선 (S3M · S5M · S8M 저소음 원호치형)",
                ],
                saved_inputs,
                key_prefix,
                recorded_inputs,
                default_idx=0,
                container=tba_c1,
            )
            pulley_mat = ui_select(
                "p_mat",
                "풀리 재질",
                ["알루미늄 (A6061)", "스틸 (S45C)"],
                saved_inputs,
                key_prefix,
                recorded_inputs,
                container=tba_c2,
            )
          else:
            tb_profile_choice = ui_select(
                "tb_prof",
                "벨트 표준 치형 규격",
                list(TIMING_BELT_SPECS.keys()),
                saved_inputs,
                key_prefix,
                recorded_inputs,
                default_idx=2,
            )
            cur_tb_spec = TIMING_BELT_SPECS[tb_profile_choice]
            tbm_c1, tbm_c2, tbm_c3 = st.columns(3)
            def_z_idx = (
                cur_tb_spec["std_teeth"].index(30)
                if 30 in cur_tb_spec["std_teeth"]
                else 2
            )
            tb_teeth = ui_select(
                "tb_z",
                "풀리 표준 잇수 Z (T)",
                cur_tb_spec["std_teeth"],
                saved_inputs,
                key_prefix,
                recorded_inputs,
                default_idx=def_z_idx,
                container=tbm_c1,
            )
            def_w_idx = min(1, len(cur_tb_spec["std_widths"]) - 1)
            tb_width_mm = ui_select(
                "tb_w",
                "표준 벨트 폭 b (mm)",
                cur_tb_spec["std_widths"],
                saved_inputs,
                key_prefix,
                recorded_inputs,
                default_idx=def_w_idx,
                container=tbm_c2,
            )
            pulley_mat = ui_select(
                "p_mat",
                "풀리 재질",
                ["알루미늄 (A6061)", "스틸 (S45C)"],
                saved_inputs,
                key_prefix,
                recorded_inputs,
                container=tbm_c3,
            )
            preview_lrev = cur_tb_spec["pitch_mm"] * int(tb_teeth)
            preview_dp = preview_lrev / math.pi
            st.caption(
                f"📐 규격 치수: 피치원 직경 `Dp = {preview_dp:.2f} mm` | "
                f"1회전 이송량 `Lrev = {preview_lrev:.0f} mm/rev` (정수 피치) | "
                f"맞물림 잇수 `{int(tb_teeth) // 2}T`"
            )

          l_rev_m = 0.15
          eta_mech = 0.95
          t_preload = 0.03

        else:
          rp_c1, rp_c2, rp_c3 = st.columns(3)
          rack_module_mm = ui_select(
              "rp_mod",
              "랙·피니언 모듈 m",
              STANDARD_RACK_MODULES,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              default_idx=1,
              container=rp_c1,
          )
          pinion_teeth = ui_int(
              "rp_z",
              "피니언 잇수 Zp (ea)",
              25,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=14,
              max_val=60,
              step=1,
              container=rp_c2,
          )
          rack_face_width_mm = ui_float(
              "rp_bw",
              "치폭 bp (mm)",
              25.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=10.0,
              step=5.0,
              container=rp_c3,
          )
          rp_c4, rp_c5 = st.columns(2)
          rack_tooth_type = ui_select(
              "rp_tt",
              "치형 방식",
              ["헬리컬 랙·피니언 (고강성·저소음)", "스퍼 평기어 랙·피니언 (표준형)"],
              saved_inputs,
              key_prefix,
              recorded_inputs,
              container=rp_c4,
          )
          rack_mat_choice = ui_select(
              "rp_mat",
              "재질 및 열처리 등급",
              list(RACK_MATERIAL_STRESS.keys()),
              saved_inputs,
              key_prefix,
              recorded_inputs,
              default_idx=0,
              container=rp_c5,
          )
          st.caption(
              f"📐 피니언 피치원 직경 `Dp = {rack_module_mm * pinion_teeth:.1f} mm` | "
              f"출력축 1회전 이송량 `Lrev = {math.pi * rack_module_mm * pinion_teeth:.1f} mm/rev`"
          )
          l_rev_m = (math.pi * rack_module_mm * pinion_teeth) / 1000.0
          eta_mech = 0.94
          t_preload = 0.05

        st.markdown("**🔄 동작 패턴 및 가감속 프로파일 설정**")
        speed_mode = ui_radio(
            "smode",
            "속도 입력 기준",
            [
                "목표 최고 선속도 직접 지정 (연속 왕복)",
                "분당 사이클 횟수 CPM 지정 (간헐적/정기 운전)",
            ],
            saved_inputs,
            key_prefix,
            recorded_inputs,
        )

        is_cpm_mode = "CPM" in speed_mode
        if not is_cpm_mode:
          sp_c1, sp_c2, sp_c3 = st.columns(3)
          default_v = 30.0 if "랙앤피니언" in drive_mechanism else 18.0
          target_v_m_min = ui_float(
              "tv",
              "목표 속도 (m/min)",
              default_v,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.5,
              step=1.0,
              container=sp_c1,
          )
          t_accel_sec = ui_float(
              "ta1",
              "가감속 시간 ta (s)",
              0.20 if "랙앤피니언" in drive_mechanism else 0.15,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.02,
              max_val=3.0,
              step=0.05,
              container=sp_c2,
          )
          t_dwell_sec = ui_float(
              "td1",
              "행정 끝 대기 td (s)",
              0.20,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.05,
              container=sp_c3,
          )
          cpm_val = 30.0
          is_reciprocating = True
        else:
          cpm_pattern = ui_select(
              "cpat",
              "1사이클 동작 구성",
              [
                  "왕복 1사이클 (전진 + 후진 완료 = 1회)",
                  "단방향 인덱싱 (1스트로크 전진 = 1회)",
              ],
              saved_inputs,
              key_prefix,
              recorded_inputs,
          )
          is_reciprocating = "왕복" in cpm_pattern

          auto_ta_cpm = ui_check(
              "auto_ta_cpm",
              "⚡ 최적 가감속 시간(ta) 자동 산정 (1/3 법칙: ta = tm/3, 발열·실효토크 최소)",
              True,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              help_txt=(
                  "유효 이동시간(tm)을 가속 1/3 : 등속 1/3 : 감속 1/3으로 자동 배분하여 "
                  "모터 연속 실효토크(Trms)와 발열을 최소화합니다. 해제 시 직접 입력할 수 있습니다."
              ),
          )

          # 실무 설계 순서: ① 운전 횟수(CPM) → ② 공정 고정 휴지시간(td) → ③ 최적/수동 가감속(ta)
          sp_c1, sp_c2, sp_c3 = st.columns(3)
          cpm_val = ui_float(
              "cpm",
              "운전 횟수 (CPM)",
              25.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.5,
              step=1.0,
              container=sp_c1,
          )
          t_dwell_sec = ui_float(
              "td2",
              "사이클 내 휴지 td (s)",
              0.40,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=0.05,
              help_txt="타 공정(실링·검사·클램핑 등)이 요구하는 1사이클 내 총 정지 대기 시간입니다.",
              container=sp_c2,
          )

          t_cycle_prev = 60.0 / max(cpm_val, 0.1)
          t_dwell_eff_prev = (
              t_cycle_prev * 0.85
              if t_dwell_sec >= t_cycle_prev * 0.92
              else t_dwell_sec
          )
          t_m_prev = (
              (t_cycle_prev - t_dwell_eff_prev) / 2.0
              if is_reciprocating
              else (t_cycle_prev - t_dwell_eff_prev)
          )
          t_m_prev = max(t_m_prev, 0.04)

          if auto_ta_cpm:
            t_accel_sec = t_m_prev / 3.0
            disp_ta_key = f"ta2_autodisp_{key_prefix}"
            st.session_state[disp_ta_key] = round(t_accel_sec, 3)
            sp_c3.number_input(
                "최적 가감속 ta (s) [자동]",
                min_value=0.001,
                max_value=300.0,
                step=0.005,
                format="%.3f",
                disabled=True,
                help="유효 이동시간(tm)의 1/3로 자동 산출된 최적 가감속 시간입니다.",
                key=disp_ta_key,
            )
          else:
            t_accel_sec = ui_float(
                "ta2",
                "가감속 시간 ta (s)",
                0.15,
                saved_inputs,
                key_prefix,
                recorded_inputs,
                min_val=0.02,
                max_val=10.0,
                step=0.05,
                container=sp_c3,
            )
          target_v_m_min = 18.0

        kin_prev = calc_kinematics_profile(
            stroke_m=stroke_mm / 1000.0,
            is_cpm_mode=is_cpm_mode,
            target_v_m_min=target_v_m_min,
            cpm=cpm_val,
            is_reciprocating=is_reciprocating,
            t_dwell=t_dwell_sec,
            t_accel=t_accel_sec,
        )
        if is_cpm_mode:
          t_c_full_disp = 60.0 / max(cpm_val, 0.1)
          st.caption(
              f"⏱️ **사이클 타임 분석:** 1주기 `Tc = {t_c_full_disp:.3f}s` → "
              f"1스트로크 이동 `tm = {kin_prev['t_m']:.3f}s` "
              f"(가속 `{kin_prev['t_a']:.3f}s` + 등속 `{kin_prev['t_c']:.3f}s` + 감속 `{kin_prev['t_a']:.3f}s`) | "
              f"최고속도 `{kin_prev['v_max_m_min']:.1f} m/min` | "
              f"가속도 `{kin_prev['accel_ms2']:.2f} m/s²` (`{kin_prev['accel_ms2'] / G_ACCEL:.2f} G`)"
          )
        else:
          st.caption(
              f"⏱️ **이송 프로파일 요약:** 1스트로크 이동 `tm = {kin_prev['t_m']:.3f}s` "
              f"(가속 `{kin_prev['t_a']:.3f}s` + 등속 `{kin_prev['t_c']:.3f}s` + 감속 `{kin_prev['t_a']:.3f}s`) | "
              f"환산 왕복 `{kin_prev['equiv_recip_cpm']:.1f} CPM` | "
              f"가속도 `{kin_prev['accel_ms2']:.2f} m/s²` (`{kin_prev['accel_ms2'] / G_ACCEL:.2f} G`)"
          )

        with st.expander("⚙️ 직선축 고급 파라미터 (마찰계수·외력·허용관성비·수명)"):
          adv_c1, adv_c2 = st.columns(2)
          mu_guide = ui_float(
              "mu",
              "LM 안내부 마찰계수 μ",
              0.015,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.002,
              max_val=0.30,
              step=0.005,
              fmt="%.3f",
              container=adv_c1,
          )
          ext_force_n = ui_float(
              "fext",
              "외부 공정 저항력 Fext (N)",
              0.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=0.0,
              step=10.0,
              container=adv_c2,
          )
          adv_c3, adv_c4 = st.columns(2)
          allow_inertia_ratio = ui_float(
              "air",
              "허용 관성비 상한 (JL/JM)",
              15.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=1.0,
              max_val=50.0,
              step=1.0,
              container=adv_c3,
          )
          target_life_hr = ui_float(
              "life",
              "기구부 목표 정격수명 (hr)",
              20000.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=3000.0,
              step=1000.0,
              container=adv_c4,
          )
          adv_c5, adv_c6 = st.columns(2)
          lm_span_mm = ui_float(
              "lmsp",
              "LM 전후 블록 중심 간격 (mm)",
              200.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=40.0,
              step=10.0,
              container=adv_c5,
          )
          cg_height_mm = ui_float(
              "hcg",
              "무게중심 높이/오프셋 hcg (mm)",
              80.0,
              saved_inputs,
              key_prefix,
              recorded_inputs,
              min_val=10.0,
              step=10.0,
              container=adv_c6,
          )

    # --------------------------------------------------------------------------
    # [1단계 하단] 구동원 타입별 정밀 연산 및 선정 결과 출력
    # --------------------------------------------------------------------------
    if "AC 인덕션" in motor_type:
      selected_motor_name = (
          f"SPG 표준 AC 인덕션 기어드 모터 ({matched_ac_w}W / 감속비 1/{int(ac_gear_ratio)})"
      )
      selected_reducer_model = f"AC 전용 기어드헤드 (1/{int(ac_gear_ratio)})"
      selected_ratio_label = f"1/{int(ac_gear_ratio)}"
      driver_name = matched_inv

      st.markdown("---")
      st.markdown(
          f"#### 🟩 [구동부] 선정 결과 ({axis_selection} - AC 컨베이어 & 중량선별)"
      )
      if product_length >= weighing_cv_length:
        st.error(
            f"⚠️ 제품 길이({product_length:.0f}mm)가 구간 길이({weighing_cv_length:.0f}mm) 이상이어서 "
            "단독 유효 계량 시간이 0초입니다 (중량선별 불가, 일반 반송만 가능)."
        )
      elif product_pitch_mm < weighing_cv_length:
        min_req_gap = weighing_cv_length - product_length
        st.warning(
            f"⚠️ 중량선별 주의: 투입 피치({product_pitch_mm:.0f}mm)가 계량 구간({weighing_cv_length:.0f}mm)보다 "
            f"짧아 2개 제품이 동시 진입합니다. 단독 계량 시 최소 간격 `{min_req_gap:.0f} mm` 이상 필요합니다."
        )
      elif t_weigh_sec < 0.30:
        st.warning(
            f"ℹ️ 유효 계량 시간(`{t_weigh_sec:.3f} sec`)이 0.30초 미만입니다. 로드셀 안정화 응답 시간을 확인하세요."
        )

      ac_r1, ac_r2, ac_r3, ac_r4 = st.columns(4)
      ac_r1.metric("컨베이어 선속도", f"{conv_speed_m_min:.2f} m/min")
      ac_r2.metric(
          "실제 투입 생산량",
          f"{q_actual_ea_min:.1f} ea/min",
          help=f"단독 계량 최대 한계 처리량: {q_weigh_max_ea_min:.1f} ea/min",
      )
      ac_r3.metric(
          "유효 계량 / 총 통과시간",
          f"{t_weigh_sec:.3f}s / {t_pass_sec:.3f}s",
      )
      ac_r4.metric(
          "소요 동력 → 추천 용량",
          f"{p_req_w:.1f}W → {matched_ac_w}W",
          help=f"벨트 위 동시 적재 {items_on_belt}개 (적재하중 {total_belt_load_kg:.2f}kg, 안전율 1.8 반영)",
      )
      st.success(
          f"⚡ **추천 구동 패키지:** `{selected_motor_name}` + `{driver_name}`"
      )

    else:
      bs_res = None
      tb_res = None
      rp_res = None
      lm_res = None
      crb_res = None

      if is_rotary_mode:
        rot_kin = calc_rotary_kinematics_profile(
            step_angle_deg=step_angle_deg,
            is_direct_time_mode=is_direct_time_mode,
            t_index_sec=t_index_sec,
            cpm=cpm_val,
            t_dwell=t_dwell_sec,
            t_accel=t_accel_sec,
        )
        for w_msg in rot_kin["warnings"]:
          st.warning(f"⚠️ {w_msg}")

        rho_table = 2700.0 if "알루미늄" in table_mat else STEEL_DENSITY
        d_t_m = table_dia_mm / 1000.0
        h_t_m = table_thick_mm / 1000.0
        m_disc_kg = rho_table * (math.pi * (d_t_m**2) / 4.0) * h_t_m
        j_disc = 0.125 * m_disc_kg * (d_t_m**2)

        m_station_kg = work_weight_kg + station_jig_kg
        r_pcd_m = station_pcd_mm / 1000.0
        r_w_m = work_radius_mm / 1000.0
        j_stations = (
            num_stations * m_station_kg * (0.5 * (r_w_m**2) + (r_pcd_m**2))
        )
        j_table_total = j_disc + j_stations
        m_rot_total_kg = m_disc_kg + (num_stations * m_station_kg)

        crb_res = select_and_verify_cross_roller_bearing(
            table_dia_mm=table_dia_mm,
            table_thick_mm=table_thick_mm,
            m_rot_total_kg=m_rot_total_kg,
            unbal_mass_kg=unbal_mass_kg,
            station_pcd_mm=station_pcd_mm,
            theta_rad=theta_rad,
            ext_force_n=ext_force_n,
            n_table_mean_rpm=rot_kin["n_table_mean_rpm"],
            target_life_hr=target_life_hr,
        )

        t_brg_friction = (
            mu_bearing * crb_res["p_stat_n"] * ((crb_res["dp_mm"] / 1000.0) / 2.0)
            + 0.15
        )
        t_gravity_unbal = (
            unbal_mass_kg * G_ACCEL * r_pcd_m * math.sin(theta_rad)
        )
        t_ext_load = ext_force_n * r_pcd_m
        t_table_load = t_brg_friction + t_gravity_unbal + t_ext_load

        eta_sub = 1.0 if sub_gear_ratio == 1.0 else 0.94
        n_out_max_rpm = rot_kin["n_table_max_rpm"] * sub_gear_ratio
        t_out_load = (t_table_load / (sub_gear_ratio * eta_sub)) + 0.05
        j_out_load = j_table_total / (sub_gear_ratio**2)
        kin_timing = rot_kin

        needs_brake_motor = incline_deg > 0.0
        needs_holding_torque = (incline_deg > 0.0) and (unbal_mass_kg > 0.0)
        safety_factor = 1.40 if not needs_brake_motor else 1.55

      else:
        kin = calc_kinematics_profile(
            stroke_m=stroke_mm / 1000.0,
            is_cpm_mode=is_cpm_mode,
            target_v_m_min=target_v_m_min,
            cpm=cpm_val,
            is_reciprocating=is_reciprocating,
            t_dwell=t_dwell_sec,
            t_accel=t_accel_sec,
        )
        for w_msg in kin["warnings"]:
          st.warning(f"⚠️ {w_msg}")

        lm_res = select_and_verify_lm_guide(
            m_total_kg=total_moving_mass_kg,
            theta_rad=theta_rad,
            kin=kin,
            h_cg_mm=cg_height_mm,
            l_span_mm=lm_span_mm,
            target_life_hr=target_life_hr,
        )

        if "볼스크류" in drive_mechanism:
          m_linear_eff = total_moving_mass_kg
          f_load_n = ext_force_n + m_linear_eff * G_ACCEL * (
              math.sin(theta_rad) + mu_guide * math.cos(theta_rad)
          )
          bs_res = select_and_verify_ball_screw(
              stroke_mm=stroke_mm,
              lead_mm=bs_lead_mm,
              support_key=bs_support_choice,
              f_load_n=f_load_n,
              m_total_kg=total_moving_mass_kg,
              kin=kin,
              target_life_hr=target_life_hr,
          )
          j_mech_rot = bs_res["j_screw"]

        elif "타이밍 벨트" in drive_mechanism:
          tb_res = select_and_verify_timing_belt(
              is_auto=is_tb_auto,
              auto_family_pref=tb_auto_family,
              manual_profile_key=tb_profile_choice,
              manual_teeth=int(tb_teeth),
              manual_width_mm=int(tb_width_mm),
              pulley_mat=pulley_mat,
              stroke_mm=stroke_mm,
              lm_span_mm=lm_span_mm,
              m_total_kg=total_moving_mass_kg,
              theta_rad=theta_rad,
              mu_guide=mu_guide,
              ext_force_n=ext_force_n,
              kin=kin,
              is_cpm_mode=is_cpm_mode,
          )
          l_rev_m = tb_res["l_rev_m"]
          m_linear_eff = tb_res["m_linear_eff_kg"]
          f_load_n = tb_res["f_load_n"]
          j_mech_rot = tb_res["j_pulleys_rot"]

        else:
          m_linear_eff = total_moving_mass_kg
          f_load_n = ext_force_n + m_linear_eff * G_ACCEL * (
              math.sin(theta_rad) + mu_guide * math.cos(theta_rad)
          )
          rp_res = verify_rack_and_pinion(
              module_mm=float(rack_module_mm),
              z_pinion=int(pinion_teeth),
              face_width_mm=rack_face_width_mm,
              rack_tooth_type=rack_tooth_type,
              rack_mat_key=rack_mat_choice,
              f_load_n=f_load_n,
              m_total_kg=total_moving_mass_kg,
              kin=kin,
              stroke_mm=stroke_mm,
              lm_span_mm=lm_span_mm,
          )
          j_mech_rot = rp_res["j_pinion"]

        n_out_max_rpm = (kin["v_max_ms"] * 60.0) / max(l_rev_m, 1e-5)
        t_out_load = (f_load_n * l_rev_m) / (2.0 * math.pi * eta_mech) + t_preload
        j_out_load = (
            m_linear_eff * ((l_rev_m / (2.0 * math.pi)) ** 2) + j_mech_rot
        )
        kin_timing = kin

        needs_brake_motor = incline_deg > 0.0
        needs_holding_torque = incline_deg > 0.0
        safety_factor = 1.50 if needs_brake_motor else 1.25
        if is_cpm_mode:
          safety_factor += 0.15

      st.markdown("---")
      st.markdown(
          f"#### 📊 [구동부] 정밀 선정 결과 ({axis_selection} - {drive_mechanism})"
      )
      if is_rotary_mode:
        st.caption(
            f"🔄 회전부 총중량 `{m_rot_total_kg:.2f} kg` (원판 `{m_disc_kg:.2f} kg` + "
            f"{num_stations}스테이션 `{num_stations * m_station_kg:.2f} kg`) | "
            f"테이블 총 관성모멘트 `Jtable = {j_table_total:.4f} kg·m²` "
            f"(원판 `{j_disc:.4f}` + 워크·지그 `{j_stations:.4f}`) | "
            f"테이블 최고 회전수 `{rot_kin['n_table_max_rpm']:.1f} RPM`"
        )
      elif tb_res is not None:
        st.caption(
            f"⚙️ 적용 타이밍 규격: **`{tb_res['code']}` (폭 `{tb_res['width_mm']}mm` / 풀리 `{tb_res['z_teeth']}T`, "
            f"PCD `Ø{tb_res['d_p_mm']:.2f}mm`)** | 1회전 이송량 `{tb_res['l_rev_mm']:.0f} mm/rev` | "
            f"자동 산출 벨트 자중 `{tb_res['m_belt_kg']:.3f} kg`"
        )

      ratio_options = [
          "자동 최적 감속비 추천",
          "직결 (1:1, 감속기 없음)",
          "1/3",
          "1/5",
          "1/10",
          "1/15",
          "1/20",
          "1/30",
          "1/50",
          "1/100",
      ]
      ratio_choice = ui_select(
          "r_sel",
          "감속기 구성 및 감속비 선택",
          ratio_options,
          saved_inputs,
          key_prefix,
          recorded_inputs,
          default_idx=0,
      )

      if "자동" in ratio_choice:
        test_ratios = [1.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0]
        best_by_model_mode = {}
        all_diags = []
        for r_i in test_ratios:
          p_list, d_list = evaluate_servo_for_ratio(
              ratio_i=r_i,
              n_out_max_rpm=n_out_max_rpm,
              t_out_load=t_out_load,
              j_out_load=j_out_load,
              kin_timing=kin_timing,
              safety_factor=safety_factor,
              allow_inertia_ratio=allow_inertia_ratio,
              needs_holding_torque=needs_holding_torque,
              is_rotary_table=is_rotary_mode,
          )
          all_diags.extend(d_list)
          for rec in p_list:
            mode_tag = "direct" if r_i == 1.0 else "geared"
            group_key = (rec["servo"]["model"], mode_tag)
            if group_key not in best_by_model_mode:
              best_by_model_mode[group_key] = rec
            else:
              prev = best_by_model_mode[group_key]
              if (
                  prev["inertia_ratio"] > allow_inertia_ratio * 0.65
                  and rec["inertia_ratio"] < prev["inertia_ratio"]
              ):
                best_by_model_mode[group_key] = rec

        unique_passed = list(best_by_model_mode.values())
        unique_passed.sort(
            key=lambda x: (
                x["servo"]["power_w"],
                0 if x["ratio_i"] == 1.0 else 1,
                x["ratio_i"],
                x["inertia_ratio"],
            )
        )
        candidates = unique_passed[:3]
        fallback_diags = all_diags
      else:
        manual_i = (
            1.0
            if "직결" in ratio_choice
            else float(ratio_choice.split("/")[1])
        )
        p_list, d_list = evaluate_servo_for_ratio(
            ratio_i=manual_i,
            n_out_max_rpm=n_out_max_rpm,
            t_out_load=t_out_load,
            j_out_load=j_out_load,
            kin_timing=kin_timing,
            safety_factor=safety_factor,
            allow_inertia_ratio=allow_inertia_ratio,
            needs_holding_torque=needs_holding_torque,
            is_rotary_table=is_rotary_mode,
        )
        candidates = p_list[:3]
        fallback_diags = d_list

      if not candidates:
        candidates = [fallback_diags[-1]]
        rec0 = candidates[0]
        fail_reasons = []
        if not rec0["rpm_ok"]:
          fail_reasons.append(
              f"요구 회전수({rec0['n_motor_rpm']:.0f} RPM) > 정격({rec0['servo']['rated_rpm']} RPM)"
          )
        if not rec0["peak_ok"]:
          fail_reasons.append(
              f"최대 토크({rec0['t_peak_sf']:.2f} N·m) > 0.8×Tmax({0.8 * rec0['servo']['max_torque']:.2f} N·m)"
          )
        if not rec0["rms_ok"]:
          fail_reasons.append(
              f"실효 토크({rec0['t_rms_sf']:.2f} N·m) > 정격({rec0['servo']['rated_torque']:.2f} N·m)"
          )
        if not rec0["inertia_ok"]:
          fail_reasons.append(
              f"관성비({rec0['inertia_ratio']:.1f}배) > 허용({allow_inertia_ratio:.1f}배)"
          )
        if not rec0["reducer_ok"]:
          fail_reasons.append(
              f"감속기 출력토크(Peak {rec0['out_peak_torque']:.0f} / RMS {rec0['out_rms_torque']:.0f} N·m) 초과"
          )
        st.error(
            "⚠️ 현재 조건에서 5.0kW 이하 표준 조건 불충족 ("
            + " / ".join(fail_reasons)
            + "). 감속비를 '자동 최적 감속비 추천'으로 두거나 휴지 시간(td)·가감속 시간(ta)을 조정하세요."
        )

      candidate_labels = []
      for c in candidates:
        s_info = c["servo"]
        m_code = (
            s_info["brake_model"] if needs_brake_motor else s_info["model"]
        )
        r_txt = (
            "직결(1:1)"
            if c["ratio_i"] == 1.0
            else f"감속비 1/{int(c['ratio_i'])}"
        )
        candidate_labels.append(
            f"{m_code} ({s_info['power_w']}W | {r_txt} | 관성비 {c['inertia_ratio']:.1f}배)"
        )

      chosen_label = ui_select(
          "cand_sel",
          "추천 서보모터 · 감속비 후보군 (상위 3개 최적 조합)",
          candidate_labels,
          saved_inputs,
          key_prefix,
          recorded_inputs,
          default_idx=0,
      )
      chosen_rec = candidates[candidate_labels.index(chosen_label)]
      chosen_srv = chosen_rec["servo"]
      chosen_i = chosen_rec["ratio_i"]

      m1, m2, m3, m4 = st.columns(4)
      m1.metric(
          "최대 토크 (안전율 포함)",
          f"{chosen_rec['t_peak_sf']:.3f} N·m",
          help=f"모터 허용 순시토크(0.8×Tmax): {0.8 * chosen_srv['max_torque']:.2f} N·m",
      )
      m2.metric(
          "연속 실효토크 (RMS×SF)",
          f"{chosen_rec['t_rms_sf']:.3f} N·m",
          help=(
              f"모터 정격토크: {chosen_srv['rated_torque']:.2f} N·m "
              f"(정속부하 {chosen_rec['t_load']:.3f} + 가속 {chosen_rec['t_accel']:.3f} N·m)"
          ),
      )
      speed_help_txt = (
          f"테이블 최고 {rot_kin['n_table_max_rpm']:.1f} RPM (정격 {chosen_srv['rated_rpm']} RPM)"
          if is_rotary_mode
          else f"최고 선속도 {kin['v_max_m_min']:.2f} m/min (정격 {chosen_srv['rated_rpm']} RPM)"
      )
      m3.metric(
          "모터 최고 회전수",
          f"{chosen_rec['n_motor_rpm']:.0f} RPM",
          help=speed_help_txt,
      )
      m4.metric(
          "부하 관성비 (JL/JM)",
          f"{chosen_rec['inertia_ratio']:.2f} 배",
          help=f"허용 기준: {allow_inertia_ratio:.1f}배 이하",
      )

      final_m_code = (
          chosen_srv["brake_model"] if needs_brake_motor else chosen_srv["model"]
      )
      selected_motor_name = (
          f"{final_m_code} ({chosen_srv['power_w']}W, {chosen_srv['flange']})"
      )
      driver_name = chosen_srv["driver"]

      if chosen_i == 1.0:
        selected_ratio_label = "직결 (1:1)"
        selected_reducer_model = (
            f"고강성 서보 디스크 커플링 ({chosen_srv['flange']} 모터축 직결용)"
        )
      else:
        selected_ratio_label = f"1/{int(chosen_i)}"
        selected_reducer_model = (
            f"{chosen_rec['reducer_series']}-{int(chosen_i)} "
            f"(정격 {chosen_rec['reducer_allow_rated']:.0f} / 최대가속 {chosen_rec['reducer_allow_peak']:.0f}N·m)"
        )

  # ----------------------------------------------------------------------------
  # [2단계] 안내·이송 섹션 (모터 및 4대 서보 기구별 자동 분기)
  # ----------------------------------------------------------------------------
  with st.expander(
      f"▶ 2단계: 안내·이송 [{axis_selection}] (기구 방식별 자동 검증·선정)",
      expanded=True,
  ):
    if "AC 인덕션" in motor_type:
      guide_item_1 = (
          f"컨베이어 구동/종동 롤러 세트 (Ø{ac_roller_dia:.1f}mm) + 필로우블록 베어링 유닛"
      )
      guide_item_2 = (
          f"산업용 컨베이어 벨트 (두께 {ac_belt_thick:.1f}mm / 총장 {total_cv_length:.0f}mm 대응)"
      )
      st.success(f"🛞 **컨베이어 롤러·베어링 유닛:** `{guide_item_1}`")
      st.success(f"ベルト **컨베이어 벨트 사양:** `{guide_item_2}`")

    elif is_rotary_mode and crb_res is not None:
      if crb_res["is_fallback"]:
        st.warning(
            "⚠️ 테이블 직경 또는 전복 모멘트가 매우 커서 최대 규격(THK-RU445)이 선택되었습니다. "
            "대형 선회 베어링(Slewing Ring) 적용을 함께 검토하세요."
        )
      selected_crb_spec = (
          f"{crb_res['model']} 일체형 크로스롤러 베어링 "
          f"(롤러피치원 Ø{crb_res['dp_mm']:.0f}mm / 테이블 Ø{table_dia_mm:.0f}mm 지지용)"
      )
      st.success(
          f"🔄 **추천 회전 테이블 지지 베어링:** `{selected_crb_spec}`\n\n"
          f"   - 하중·안전율 검증: 동등가하중 `{crb_res['p_dyn_n']:.1f} N` | "
          f"정적안전율 `fs = {crb_res['f_s']:.1f}` (기준 3.0 이상) | "
          f"예상 정격수명 `{crb_res['life_hr']:,.0f} hr`"
      )
      if sub_gear_ratio > 1.0:
        selected_sub_gear = (
            f"외접 스퍼기어 / 타이밍 풀리 세트 (보조 감속비 {sub_gear_ratio:.2f}:1)"
        )
        st.info(f"⚙️ **보조 2차 감속 기구:** `{selected_sub_gear}`")
      else:
        selected_sub_gear = None

    else:
      if lm_res["is_fallback"]:
        st.warning(
            "⚠️ 하중/모멘트가 매우 커서 최대 규격(THK-SHS45V)이 선택되었습니다. 블록 간격을 넓히거나 3레일/6블록 구성을 검토하세요."
        )
      st.success(
          f"📏 **추천 LM 가이드 (2레일 4블록):** `{lm_res['model']}` / 레일 길이 `{stroke_mm + lm_span_mm + 80:.0f} mm` "
          f"(블록 최대하중 `{lm_res['p_max_n']:.1f} N` | 정적안전율 `fs={lm_res['f_s']:.1f}` | 예상수명 `{lm_res['life_hr']:,.0f} hr`)"
      )

      if "볼스크류" in drive_mechanism and bs_res is not None:
        grade_code = bs_grade_choice.split(" ")[1]
        if bs_res["is_fallback"]:
          st.error(
              f"⚠️ Ø40 규격에서도 한계 초과 항목이 있습니다 "
              f"(운전 {bs_res['n_screw_max']:.0f} RPM vs 허용 {bs_res['n_allow']:.0f} RPM / "
              f"최대축하중 {bs_res['f_max_n']:.0f} N vs 허용좌굴 {bs_res['p_buckling_allow_n']:.0f} N). "
              "장거리 행정일 경우 '랙앤피니언' 또는 '타이밍 벨트(AT10/S8M)' 구동을 권장합니다."
          )
        selected_ball_screw = (
            f"THK 볼스크류 Ø{bs_res['d_nom']} / 리드 {bs_lead_mm:.0f}mm ({grade_code}) / "
            f"유효축장 {bs_res['l_b_mm']:.0f}mm + {bs_res['support_unit']}"
        )
        st.success(
            f"🔩 **검증 완료 볼스크류:** `{selected_ball_screw}`\n\n"
            f"   - 회전수 검증: 운전 `{bs_res['n_screw_max']:.0f} RPM` ≤ 허용 `{bs_res['n_allow']:.0f} RPM` "
            f"(위험속도 `{bs_res['n_crit_allow']:.0f}` / DmN한계 `{bs_res['n_dmn_allow']:.0f}` RPM)\n"
            f"   - 좌굴·수명 검증: 최대축하중 `{bs_res['f_max_n']:.1f} N` ≤ 허용좌굴 `{bs_res['p_buckling_allow_n']:,.0f} N` "
            f"| 예상 피로수명 `{bs_res['life_hr']:,.0f} hr`"
        )

      elif "타이밍 벨트" in drive_mechanism and tb_res is not None:
        p_mat_short = pulley_mat.split(" ")[0]
        if not tb_res["tension_ok"]:
          st.error(
              f"⚠️ 벨트 허용 장력 초과: 설계 유효장력(`{tb_res['f_design_n']:.1f} N`)이 "
              f"`{tb_res['code']}` (폭 `{tb_res['width_mm']}mm`) 허용장력(`{tb_res['f_allow_n']:.0f} N`)을 초과합니다. "
              f"👉 **권장 상향 규격:** `{tb_res['rec_upgrade_txt']}`"
          )
        if not tb_res["speed_ok"]:
          st.warning(
              f"⚠️ 벨트 선속도(`{kin['v_max_ms']:.2f} m/s`)가 오픈엔드 직선 구동 권장 상한(10.0 m/s)을 초과합니다."
          )

        selected_pulley_spec = (
            f"미스미/표준 {tb_res['code']} 타이밍 풀리 {tb_res['z_teeth']}T "
            f"(벨트폭 {tb_res['width_mm']}mm용, PCD Ø{tb_res['d_p_mm']:.2f}mm, {p_mat_short})"
        )
        selected_open_belt_spec = (
            f"{tb_res['code']} 오픈엔드 타이밍 벨트 (폭 {tb_res['width_mm']}mm, "
            f"{tb_res['cord_desc']}, 발주길이 {tb_res['l_belt_order_mm']}mm) + 벨트 클램프 플레이트 2세트"
        )
        st.success(
            f"⚙️ **검증 완료 타이밍 벨트 · 풀리 세트 ({'자동 추천' if is_tb_auto else '직접 선택'}):**\n\n"
            f"   - **타이밍 풀리 (구동·종동 2EA):** `{selected_pulley_spec}` (1회전 이송 `{tb_res['l_rev_mm']:.0f} mm/rev`)\n"
            f"   - **오픈엔드 벨트 & 클램프:** `{selected_open_belt_spec}` (소요계산 `{tb_res['l_belt_calc_mm']:.0f}mm` / 자중 `{tb_res['m_belt_kg']:.3f}kg`)\n"
            f"   - **벨트 장력 검증:** 설계장력 `{tb_res['f_design_n']:.1f} N` (최대유효장력 `{tb_res['f_eff_max_n']:.1f} N` × 하중계수 `{tb_res['k_s']:.2f}`) "
            f"≤ 허용장력 `{tb_res['f_allow_n']:,.0f} N` (실효 안전율 `{tb_res['belt_sf']:.2f}배`)"
        )

      elif "랙앤피니언" in drive_mechanism and rp_res is not None:
        tooth_short = "헬리컬" if "헬리컬" in rack_tooth_type else "스퍼(평기어)"
        mat_short = rack_mat_choice.split(" (")[0]
        if not rp_res["passed"]:
          st.error(
              f"⚠️ 치형 굽힘 강도 초과: 최대 접선하중(`{rp_res['f_t_max_n']:.0f} N`)이 "
              f"현재 모듈 {rack_module_mm} 허용 접선력(`{rp_res['f_t_allow_n']:.0f} N`)을 초과합니다. "
              f"**모듈 `m = {rp_res['rec_module']}` 이상** 또는 치폭 확대를 권장합니다."
          )
        selected_rack_spec = (
            f"정밀 {tooth_short} 랙 기어 (모듈 m={rack_module_mm}, 치폭 {rack_face_width_mm:.0f}mm, "
            f"{mat_short}, 1000mm 표준품 × {rp_res['rack_seg_qty']}개 연결 / 요구길이 {rp_res['rack_req_len_mm']:.0f}mm)"
        )
        selected_pinion_spec = (
            f"정밀 {tooth_short} 피니언 기어 (모듈 m={rack_module_mm}, 잇수 {pinion_teeth}T, "
            f"PCD Ø{rp_res['d_p_mm']:.1f}mm, 치폭 {rack_face_width_mm:.0f}mm)"
        )
        st.success(
            f"🦷 **검증 완료 랙 & 피니언 세트:**\n\n"
            f"   - **랙 기어:** `{selected_rack_spec}`\n"
            f"   - **피니언:** `{selected_pinion_spec}`\n"
            f"   - **루이스 치형 강도 검증:** 최대 접선력 `{rp_res['f_t_max_n']:.1f} N` ≤ "
            f"허용 접선력 `{rp_res['f_t_allow_n']:,.0f} N` (치형 안전율 `{rp_res['tooth_sf']:.2f}`)"
        )

  # ----------------------------------------------------------------------------
  # [3단계] 센서·검출 섹션
  # ----------------------------------------------------------------------------
  with st.expander(
      f"▶ 3단계: 센서·검출 [{axis_selection}] (근접센서 & 포토센서)",
      expanded=False,
  ):
    if "AC 인덕션" in motor_type:
      sensor_spec = "Omron 투수광/미러반사 포토센서 (E3Z-T61 / E3Z-R61 - 입출구 제품 감지용)"
      sensor_qty = 2
    elif is_rotary_mode:
      sensor_spec = (
          "Omron 회전 원점 슬롯형 포토센서(EE-SX671 1EA) + 인덱싱 분할 정위치 확인 근접센서(E2E-X3D1 1EA)"
      )
      sensor_qty = 2
    else:
      sensor_spec = "Omron 슬롯형 포토 마이크로센서 (EE-SX671 - 원점/양단 오버트래블 리미트 3점 세트)"
      sensor_qty = 3
    st.success(f"🔍 **추천 검출 센서 ({sensor_qty}EA):** `{sensor_spec}`")

  # ----------------------------------------------------------------------------
  # [4단계] 제어·전장 섹션
  # ----------------------------------------------------------------------------
  with st.expander(
      f"▶ 4단계: 제어·전장 [{axis_selection}] (서보앰프/인버터 & PLC)",
      expanded=False,
  ):
    plc_model = "Mitsubishi MELSEC iQ-R/iQ-F 또는 Keyence KV-8000 고속 위치결정 모듈"
    st.success(f"🔌 **매칭 구동 드라이버/인버터:** `{driver_name}`")
    st.success(f"🎛️ **상위 제어기:** `{plc_model}`")

  # ----------------------------------------------------------------------------
  # [5단계] 공압 섹션
  # ----------------------------------------------------------------------------
  with st.expander(
      f"▶ 5단계: 공압 [{axis_selection}] (에어실린더 내경 자동 산정 & 솔레노이드)",
      expanded=False,
  ):
    use_pneumatic = ui_check(
        "pneu_use",
        "해당 축에 공압 실린더(인덱스 샷핀/스토퍼/클램프/보조리프트) 추가 및 BOM 반영",
        False,
        saved_inputs,
        key_prefix,
        recorded_inputs,
    )
    if use_pneumatic:
      pn_c1, pn_c2, pn_c3 = st.columns(3)
      p_air_mpa = ui_float(
          "pair",
          "공급 공기압 Pair (MPa)",
          0.5,
          saved_inputs,
          key_prefix,
          recorded_inputs,
          min_val=0.2,
          max_val=0.8,
          step=0.05,
          container=pn_c1,
      )
      pneu_duty = ui_select(
          "pduty",
          "실린더 동작 특성 (부하율 η)",
          [
              "클램핑 / 인덱스 위치결정 핀 (부하율 0.7)",
              "일반 수평/수직 이송 (부하율 0.5)",
              "고속 실린더 동작 (부하율 0.3)",
          ],
          saved_inputs,
          key_prefix,
          recorded_inputs,
          default_idx=0 if is_rotary_mode else 1,
          container=pn_c2,
      )
      default_f_req = max(round(work_weight_kg * G_ACCEL, 1), 30.0)
      f_pneu_req_n = ui_float(
          "pfreq",
          "필요 실린더 추력 Freq (N)",
          float(default_f_req),
          saved_inputs,
          key_prefix,
          recorded_inputs,
          min_val=5.0,
          step=10.0,
          container=pn_c3,
      )

      eta_load = (
          0.7 if "0.7" in pneu_duty else (0.5 if "0.5" in pneu_duty else 0.3)
      )
      d_req_mm = math.sqrt(
          (4.0 * f_pneu_req_n) / (math.pi * p_air_mpa * eta_load)
      )
      matched_bore = next(
          (b for b in CYLINDER_BORES_MM if b >= d_req_mm), CYLINDER_BORES_MM[-1]
      )
      theo_thrust_n = (math.pi / 4.0) * (matched_bore**2) * p_air_mpa
      pneumatic_item = (
          f"SMC 박형 에어실린더 CQ2B{matched_bore} (내경 Ø{matched_bore}mm / "
          f"이론추력 {theo_thrust_n:.0f}N) + 5포트 솔레노이드 밸브(SY3120)"
      )
      st.success(
          f"💨 **산출 최소 내경 `{d_req_mm:.1f} mm` → 추천 공압 사양:** `{pneumatic_item}`"
      )
    else:
      pneumatic_item = None
      st.caption(
          "체크박스를 켜면 필요 추력 기반 에어실린더 보어 직경(Ø)이 자동 계산되어 BOM에 추가됩니다."
      )

# ==============================================================================
# 6. 현재 축 BOM 구성, 세션 반영 및 로컬 JSON 디스크 자동 저장 실행
# ==============================================================================
axis_bom_rows = []

if "AC 인덕션" in motor_type:
  axis_bom_rows.extend([
      {
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "구동부",
          "구분": "AC 기어드 모터",
          "부품명 / 규격": selected_motor_name,
          "수량": 1,
          "선정 근거": f"소요동력 {p_req_w:.1f}W (SF 1.8), 선속도 {conv_speed_m_min:.1f}m/min",
      },
      {
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "안내·이송",
          "구분": "컨베이어 롤러·베어링",
          "부품명 / 규격": guide_item_1,
          "수량": 1,
          "선정 근거": f"롤러 Ø{ac_roller_dia:.1f}mm + 벨트두께 {ac_belt_thick:.1f}mm",
      },
      {
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "안내·이송",
          "구분": "컨베이어 벨트",
          "부품명 / 규격": guide_item_2,
          "수량": 1,
          "선정 근거": f"동시적재 {items_on_belt}개 ({total_belt_load_kg:.1f}kg)",
      },
  ])
else:
  axis_bom_rows.extend([
      {
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "구동부",
          "구분": "파나소닉 서보모터",
          "부품명 / 규격": selected_motor_name,
          "수량": 1,
          "선정 근거": (
              f"Tpeak {chosen_rec['t_peak_sf']:.2f}N·m, Trms {chosen_rec['t_rms_sf']:.2f}N·m, "
              f"관성비 {chosen_rec['inertia_ratio']:.1f}배"
          ),
      },
      {
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "구동부",
          "구분": (
              "직결 커플링"
              if chosen_i == 1.0
              else f"Shimpo 감속기 ({selected_ratio_label})"
          ),
          "부품명 / 규격": selected_reducer_model,
          "수량": 1,
          "선정 근거": f"모터 최고 {chosen_rec['n_motor_rpm']:.0f} RPM 연동",
      },
  ])

  if is_rotary_mode and crb_res is not None:
    axis_bom_rows.append({
        "프로젝트": selected_project,
        "축": axis_selection,
        "분류": "안내·회전지지",
        "구분": "크로스롤러 베어링",
        "부품명 / 규격": selected_crb_spec,
        "수량": 1,
        "선정 근거": (
            f"Jtable {j_table_total:.3f}kg·m², fs={crb_res['f_s']:.1f}, 수명 {crb_res['life_hr']:,.0f}hr"
        ),
    })
    if selected_sub_gear:
      axis_bom_rows.append({
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "안내·회전지지",
          "구분": "보조 2차 감속기구",
          "부품명 / 규격": selected_sub_gear,
          "수량": 1,
          "선정 근거": f"{step_angle_deg:.0f}° 분할 인덱싱 보조 감속",
      })
  else:
    axis_bom_rows.append({
        "프로젝트": selected_project,
        "축": axis_selection,
        "분류": "안내·이송",
        "구분": "LM 가이드 (2레일 4블록)",
        "부품명 / 규격": f"{lm_res['model']} (레일 {stroke_mm + lm_span_mm + 80:.0f}mm)",
        "수량": 2,
        "선정 근거": f"Pmax {lm_res['p_max_n']:.0f}N, fs={lm_res['f_s']:.1f}, 수명 {lm_res['life_hr']:,.0f}hr",
    })

    if "볼스크류" in drive_mechanism and bs_res is not None:
      axis_bom_rows.append({
          "프로젝트": selected_project,
          "축": axis_selection,
          "분류": "안내·이송",
          "구분": "볼스크류 & 서포트유닛",
          "부품명 / 규격": selected_ball_screw,
          "수량": 1,
          "선정 근거": (
              f"허용 {bs_res['n_allow']:.0f}RPM, 좌굴 {bs_res['p_buckling_allow_n']:,.0f}N"
          ),
      })
    elif "타이밍 벨트" in drive_mechanism and tb_res is not None:
      axis_bom_rows.extend([
          {
              "프로젝트": selected_project,
              "축": axis_selection,
              "분류": "안내·이송",
              "구분": "타이밍 풀리 (구동/종동)",
              "부품명 / 규격": selected_pulley_spec,
              "수량": 2,
              "선정 근거": (
                  f"1회전 이송량 {tb_res['l_rev_mm']:.0f}mm/rev (맞물림 {tb_res['z_mesh']}T)"
              ),
          },
          {
              "프로젝트": selected_project,
              "축": axis_selection,
              "분류": "안내·이송",
              "구분": "오픈엔드 타이밍 벨트 & 클램프",
              "부품명 / 규격": selected_open_belt_spec,
              "수량": 1,
              "선정 근거": (
                  f"설계장력 {tb_res['f_design_n']:.0f}N ≤ 허용 {tb_res['f_allow_n']:,.0f}N"
              ),
          },
      ])
    elif "랙앤피니언" in drive_mechanism and rp_res is not None:
      axis_bom_rows.extend([
          {
              "프로젝트": selected_project,
              "축": axis_selection,
              "분류": "안내·이송",
              "구분": "정밀 랙 기어 (1000mm 단위)",
              "부품명 / 규격": selected_rack_spec,
              "수량": int(rp_res["rack_seg_qty"]),
              "선정 근거": (
                  f"최대접선력 {rp_res['f_t_max_n']:.0f}N ≤ 허용 {rp_res['f_t_allow_n']:,.0f}N"
              ),
          },
          {
              "프로젝트": selected_project,
              "축": axis_selection,
              "분류": "안내·이송",
              "구분": "정밀 피니언 기어",
              "부품명 / 규격": selected_pinion_spec,
              "수량": 1,
              "선정 근거": f"1회전 이송량 {rp_res['l_rev_m'] * 1000.0:.1f}mm/rev",
          },
      ])

axis_bom_rows.append({
    "프로젝트": selected_project,
    "축": axis_selection,
    "분류": "센서·검출",
    "구분": "원점/감지 센서",
    "부품명 / 규격": sensor_spec,
    "수량": int(sensor_qty),
    "선정 근거": "원점·정위치 및 오버트래블 검출",
})
axis_bom_rows.append({
    "프로젝트": selected_project,
    "축": axis_selection,
    "분류": "제어·전장",
    "구분": "서보드라이버 / 인버터",
    "부품명 / 규격": driver_name,
    "수량": 1,
    "선정 근거": "선정 구동 모터 용량 1:1 매칭",
})
if pneumatic_item:
  axis_bom_rows.append({
      "프로젝트": selected_project,
      "축": axis_selection,
      "분류": "공압",
      "구분": "에어실린더 & 밸브",
      "부품명 / 규격": pneumatic_item,
      "수량": 1,
      "선정 근거": f"필요추력 {f_pneu_req_n:.0f}N ({p_air_mpa:.2f}MPa, η={eta_load})",
  })

current_proj_data["axis_data"][axis_selection] = {
    "include_in_bom": include_axis_in_bom,
    "inputs": recorded_inputs,
    "bom_rows": axis_bom_rows,
}
save_db_to_disk(selected_project, axis_selection)

# ==============================================================================
# 7. 우측 패널: 실시간 BOM 조회 (현재 축 vs 프로젝트 전 축 통합) 및 엑셀 다운로드
# ==============================================================================
with bom_col:
  st.subheader(f"🛒 실시간 BOM [{selected_project}]")
  st.caption(
      f"💾 자동 저장 상태: `{st.session_state.get('_last_saved_time', '-')}`"
  )
  bom_view_mode = st.radio(
      "BOM 표시 범위",
      [
          f"현재 축만 보기 ({axis_selection})",
          "프로젝트 전체 축 통합 보기 (X+Y+Z+Θ)",
      ],
      horizontal=True,
      key=f"bom_view_{selected_project}",
  )

  current_axis_df = pd.DataFrame(axis_bom_rows)

  all_axes_rows = []
  included_axes_names = []
  for ax_name in DEFAULT_AXES:
    ax_dict = current_proj_data["axis_data"].get(ax_name, {})
    if ax_dict.get("include_in_bom", True) and "bom_rows" in ax_dict:
      all_axes_rows.extend(ax_dict["bom_rows"])
      included_axes_names.append(ax_name.split(" ")[0])

  integrated_proj_df = (
      pd.DataFrame(all_axes_rows) if all_axes_rows else current_axis_df
  )

  if "현재 축" in bom_view_mode:
    display_df = current_axis_df[
        ["분류", "구분", "부품명 / 규격", "수량", "선정 근거"]
    ]
  else:
    display_df = integrated_proj_df[
        ["축", "분류", "구분", "부품명 / 규격", "수량", "선정 근거"]
    ]
    joined_axes = ", ".join(included_axes_names) if included_axes_names else "없음"
    st.caption(
        f"📌 현재 통합 BOM 반영 축: **{joined_axes}** "
        "(미사용 축은 상단 체크박스로 제외 가능)"
    )

  st.dataframe(display_df, use_container_width=True, height=530)

  def export_bom_to_excel(cur_df: pd.DataFrame, all_df: pd.DataFrame) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
      cur_df.to_excel(writer, index=False, sheet_name="현재축_BOM")
      all_df.to_excel(writer, index=False, sheet_name="프로젝트_전축통합_BOM")
    return output.getvalue()

  excel_bytes = export_bom_to_excel(current_axis_df, integrated_proj_df)
  st.download_button(
      label="📥 프로젝트 설계 근거 포함 BOM 엑셀 다운로드 (.xlsx)",
      data=excel_bytes,
      file_name=f"FA_BOM_{selected_project.replace(' ', '_')}.xlsx",
      mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      use_container_width=True,
  )
