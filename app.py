import io
import math
import os
import pandas as pd
import streamlit as st

# 1. 앱 기본 설정 (Wide 레이아웃)
st.set_page_config(
    page_title="FA 자동화 종합 설계·선정 툴", page_icon="⚙️", layout="wide"
)

st.title(
    "⚙️ FA 자동화 종합 설계·선정 / 구매품 툴 (연동형 조건 산정 버전)"
)
st.write(
    "구동부, 안내·이송부, 센서·검출, 제어·전장 및 다축 확장과 조건 상호"
    " 연동 기능이 통합된 스마트 설계 툴입니다."
)

# 상단 프로젝트 관리 및 다축 선택 바
top_col1, top_col2, top_col3, top_col4 = st.columns([1.5, 1.5, 1, 1])
with top_col1:
  project_type = st.selectbox(
      "프로젝트 분류", ["기본 프로젝트", "라인 A", "라인 B"]
  )
with top_col2:
  project_name = st.text_input("새 프로젝트명", value="자동화 장비 1호기")
with top_col3:
  axis_selection = st.selectbox(
      "설계 축 선택", ["X축 (메인 이송)", "Y축 (서브 이송)", "Z축 (리프트)"]
  )
with top_col4:
  st.write("")
  st.button("➕ 축 추가", use_container_width=True)

st.markdown("---")

# 4. 화면 좌우 분할 레이아웃 구성
main_col, bom_col = st.columns([1.5, 1])

with main_col:
  # [1단계] 구동부 섹션
  with st.expander(
      f"▶ 1단계: 구동부 [{axis_selection}] (서보모터 / AC 인덕션 & 감속기)",
      expanded=True,
  ):
    col_a, col_b = st.columns(2)

    with col_a:
      st.subheader("🛠️ 모터 및 구동 조건")
      motor_type = st.selectbox(
          f"구동원 타입 ({axis_selection})",
          ["파나소닉 서보 + Nidec Shimpo 감속기", "AC 모터 (Induction)"],
          key=f"m_type_{axis_selection}",
      )
      transport_dir = st.selectbox(
          "이송 방향",
          ["수평 이송 (Horizontal)", "수직 리프트 (Vertical)"],
          key=f"dir_{axis_selection}",
      )

      # [재질별 조립체 중량 계산 모듈 통합]
      st.markdown("---")
      st.markdown("📦 **[이송물 중량 결정 방식]**")
      weight_mode = st.radio(
          "중량 입력 방법 선택",
          ["직접 입력 (검색/알고 있는 값)", "재질별 조립체 부피·밀도 계산"],
          key=f"w_mode_{axis_selection}",
      )

      if "재질별" in weight_mode:
        st.caption(
            "💡 조립되는 각 부품의 재질과 치수를 입력하여 총 무게를"
            " 산정합니다."
        )

        material_densities = {
            "알루미늄 (Aluminum, A6061)": 2.70,
            "스틸 / 철 (Steel, SS400)": 7.85,
            "스테인리스 (SUS304)": 7.93,
            "황동 (Brass)": 8.50,
            "엔지니어링 플라스틱 (POM / 델린)": 1.41,
            "아크릴 (Acrylic)": 1.19,
            "우레탄 (Urethane)": 1.20,
        }

        selected_material = st.selectbox(
            "부품 재질 선택",
            list(material_densities.keys()),
            key=f"mat_{axis_selection}",
        )
        density_g_cm3 = material_densities[selected_material]

        m_shape = st.selectbox(
            "형상 선택",
            ["직육면체 (판재/블록)", "원기둥 (축/롤러)"],
            key=f"shape_{axis_selection}",
        )

        if "직육면체" in m_shape:
          col_dim1, col_dim2, col_dim3 = st.columns(3)
          dim_l = col_dim1.number_input(
              "가로 길이 (mm)",
              min_value=1.0,
              value=100.0,
              key=f"dl_{axis_selection}",
          )
          dim_w = col_dim2.number_input(
              "세로 길이 (mm)",
              min_value=1.0,
              value=100.0,
              key=f"dw_{axis_selection}",
          )
          dim_h = col_dim3.number_input(
              "두께/높이 (mm)",
              min_value=0.1,
              value=10.0,
              key=f"dh_{axis_selection}",
          )
          volume_cm3 = (dim_l * dim_w * dim_h) / 1000.0
        else:
          col_dim1, col_dim2 = st.columns(2)
          dim_r = col_dim1.number_input(
              "반지름 (mm)",
              min_value=0.5,
              value=25.0,
              key=f"dr_{axis_selection}",
          )
          dim_h = col_dim2.number_input(
              "길이/높이 (mm)",
              min_value=1.0,
              value=100.0,
              key=f"dch_{axis_selection}",
          )
          volume_cm3 = (3.14159 * (dim_r**2) * dim_h) / 1000.0

        part_qty = st.number_input(
            "동일 부품 수량 (ea)",
            min_value=1,
            value=1,
            key=f"pqty_{axis_selection}",
        )
        calculated_weight_kg = (
            volume_cm3 * density_g_cm3 * part_qty
        ) / 1000.0
        weight_kg = calculated_weight_kg

        st.info(
            f"⚖️ **산정된 부품 무게:** `{weight_kg:.3f} kg` (재질:"
            f" {selected_material})"
        )

      else:
        if "AC 모터" in motor_type:
          use_ac_weight = st.checkbox(
              "🟦 이송물 무게 적용 여부 (선택)",
              value=True,
              key=f"ac_w_chk_{axis_selection}",
          )
          if use_ac_weight:
            weight_unit = st.selectbox(
                "🟦 무게 단위", ["kg", "g"], key=f"gb_unit_{axis_selection}"
            )
            raw_weight = st.number_input(
                "🟦 이송물 무게 입력",
                min_value=0.1,
                value=10.0,
                step=0.1,
                key=f"gb_w_{axis_selection}",
            )
            weight_kg = (
                raw_weight / 1000.0 if weight_unit == "g" else raw_weight
            )
          else:
            weight_kg = 0.0
        else:
          weight_unit = st.selectbox(
              "무게 단위", ["kg", "g"], key=f"gb_unit_{axis_selection}"
          )
          raw_weight = st.number_input(
              "이송물 무게",
              min_value=0.1,
              value=10.0,
              step=0.1,
              key=f"gb_w_{axis_selection}",
          )
          weight_kg = (
              raw_weight / 1000.0 if weight_unit == "g" else raw_weight
          )

      # [동작 조건 연동 제어] 서보 모터일 때 속도 입력 방식에 따라 패턴이 스마트하게 동기화되도록 배치
      if motor_type != "AC 모터 (Induction)":
        st.markdown("---")
        st.markdown("🔄 **[동작 조건 및 속도 방식 연동]**")
        speed_mode = st.radio(
            "속도 및 동작 입력 방식 선택",
            [
                "이동 피치 기반 (연속 왕복 이송)",
                "왕복 운동 횟수 CPM 기반 (간헐적/정기 이송)",
            ],
            key=f"smode_{axis_selection}",
        )

        if "이동 피치 기반" in speed_mode:
          motion_pattern = "왕복 이송 (Continuous Reciprocating)"
          st.caption(
              "💡 연속 피치 위치 제어 모드로 동작 패턴이 자동 적용됩니다."
          )
        else:
          motion_pattern = "간헐적 이송 (Intermittent Indexing)"
          st.caption(
              "💡 CPM 기반 주기적 인덱싱(간헐적) 모드로 동작 패턴이 자동"
              " 적용됩니다."
          )
      else:
        motion_pattern = "연속 정속 운전"

    with col_b:
      st.subheader("📏 운동 및 속도 조건 (🟦 파란색: 변경 가능)")

      if "AC 모터" in motor_type:
        st.caption("💡 AC 모터 속도 및 생산성 산정 조건")
        ac_rpm = st.number_input(
            "🟦 모터 회전수 (RPM)",
            value=1750.0,
            min_value=100.0,
            step=50.0,
            key=f"ac_rpm_{axis_selection}",
        )
        ac_gear_ratio = st.number_input(
            "🟦 감속비 (예: 3 또는 30)",
            value=3.0,
            min_value=1.0,
            step=1.0,
            key=f"ac_ratio_{axis_selection}",
        )
        ac_roller_dia = st.number_input(
            "🟦 로울러 직경 (mm)",
            value=24.5,
            min_value=1.0,
            step=0.5,
            key=f"ac_dia_{axis_selection}",
        )
        ac_pi = st.number_input(
            "🟦 원주율",
            value=3.14,
            min_value=3.0,
            max_value=3.1416,
            step=0.01,
            key=f"ac_pi_{axis_selection}",
        )

        use_pulley = st.checkbox(
            "🟦 풀리 비 적용 여부", value=False, key=f"pulley_{axis_selection}"
        )
        if use_pulley:
          ac_m_pulley = st.number_input(
              "🟦 모터풀리 잇수", value=33.0, key=f"mp_{axis_selection}"
          )
          ac_r_pulley = st.number_input(
              "🟦 로울러풀리 잇수", value=24.0, key=f"rp_{axis_selection}"
          )
          pulley_ratio = ac_m_pulley / ac_r_pulley
        else:
          pulley_ratio = 1.0

        use_inverter = st.checkbox(
            "🟦 인버터 주파수 적용 여부",
            value=False,
            key=f"inv_{axis_selection}",
        )
        if use_inverter:
          ac_inv_freq = st.number_input(
              "🟦 인버터주파수 (Hz)", value=50.0, key=f"if_{axis_selection}"
          )
          ac_base_freq = st.number_input(
              "🟦 기본주파수 (Hz)", value=60.0, key=f"bf_{axis_selection}"
          )
          freq_ratio = ac_inv_freq / ac_base_freq
        else:
          freq_ratio = 1.0

        calculated_conv_speed = (
            (ac_rpm / ac_gear_ratio)
            * (ac_roller_dia * ac_pi / 1000.0)
            * pulley_ratio
            * freq_ratio
        )
        req_speed = calculated_conv_speed

        weighing_cv_length = st.number_input(
            "🟦 이송 구간 길이 (mm)",
            value=250.0,
            min_value=10.0,
            step=10.0,
            key=f"w_len_{axis_selection}",
        )
        product_length = st.number_input(
            "🟦 피계량물 길이 (제품 길이, mm)",
            value=80.0,
            min_value=10.0,
            step=10.0,
            key=f"p_len_{axis_selection}",
        )

        use_gap = st.checkbox(
            "🟦 제품 간 간격 설정", value=True, key=f"gap_chk_{axis_selection}"
        )
        if use_gap:
          product_gap = st.number_input(
              "🟦 제품 간격 (mm)",
              value=100.0,
              min_value=0.0,
              step=10.0,
              key=f"p_gap_{axis_selection}",
          )
        else:
          product_gap = 0.0

        conv_speed_x_1000 = req_speed * 1000.0
        calc_production_speed = (
            (conv_speed_x_1000 / weighing_cv_length)
            if weighing_cv_length > 0
            else 0.0
        )
        speed_div_60 = conv_speed_x_1000 / 60.0
        calc_weighing_time = (
            (weighing_cv_length - product_length) / speed_div_60
            if speed_div_60 > 0
            else 0.0
        )

        stroke_mm = weighing_cv_length
        pitch_mm = product_length + product_gap
      else:
        stroke_mm = st.number_input(
            "스트로크 (총 이동 거리, mm)",
            value=500.0,
            min_value=1.0,
            step=10.0,
            key=f"stroke_{axis_selection}",
        )
        pitch_mm = st.number_input(
            "이송 피치 / 1회전 거리 (mm)",
            value=200.0,
            key=f"pitch_{axis_selection}",
        )

        # 서보 모터의 경우 위에서 선택한 속도 방식에 따라 분기 연산
        if "이동 피치 기반" in speed_mode:
          req_speed = 15.0
        else:
          cpm = st.number_input(
              "분당 왕복/동작 횟수 (회/분)",
              value=30.0,
              min_value=0.1,
              key=f"cpm_{axis_selection}",
          )
          factor = 1.0 if "왕복" in motion_pattern else 1.25
          req_speed = (pitch_mm * 2 * cpm * factor) / 1000.0

    # 구동원 타입별 결과 연산
    if "AC 모터" in motor_type:
      required_torque_with_sf = 0.0
      weight_str = f"하중: {weight_kg:.2f}kg"
      selected_motor_name = f"AC 인덕션 모터 ({weight_str})"
      selected_reducer_model = f"AC 기어드 헤드 (감속비 {int(ac_gear_ratio)}:1)"
      selected_ratio = f"1/{int(ac_gear_ratio)}"
      driver_name = "인버터 (Standard Inverter 0.4kW)"

      st.markdown("---")
      st.markdown(
          f"#### 🟩 [구동부] 선정 결과 ({axis_selection} - AC 모터 컨베이어)"
      )
      r_col1, r_col2, r_col3 = st.columns(3)
      r_col1.markdown(f"**🟩 컨베이어 속도**\n### **`{req_speed:.2f} m/min`**")
      r_col2.markdown(
          f"**🟩 생산 속도**\n### **`{calc_production_speed:.2f} ea/min`**"
      )
      r_col3.markdown(
          f"**🟩 이송 통과 시간**\n### **`{calc_weighing_time:.3f} sec`**"
      )

    else:
      safety_factor = 1.5 if "수직" in transport_dir else 1.2
      if "간헐적" in motion_pattern:
        safety_factor += 0.2

      calc_torque = (weight_kg * 9.8 * (pitch_mm / 1000.0) * req_speed) / 60.0
      required_torque_with_sf = calc_torque * safety_factor

      if required_torque_with_sf <= 0.32:
        calc_power, calc_m_model, flange = 100, "MHMF012L84N", "40각"
        driver_name = "파나소닉 서보드라이버 (MADLN15SG)"
      elif required_torque_with_sf <= 0.64:
        calc_power, calc_m_model, flange = 200, "MHMF022L84N", "60각"
        driver_name = "파나소닉 서보드라이버 (MBDLN25SG)"
      elif required_torque_with_sf <= 1.27:
        calc_power, calc_m_model, flange = 400, "MHMF042L84N", "60각"
        driver_name = "파나소닉 서보드라이버 (MCDLN35SG)"
      else:
        calc_power, calc_m_model, flange = 750, "MSMF082L1U6", "80각"
        driver_name = "파나소닉 서보드라이버 (MDDLN45SG)"

      candidate_options = [
          f"{calc_m_model} ({calc_power}W / {required_torque_with_sf:.3f} N·m)"
      ]

      st.markdown("---")
      st.markdown(f"#### 📊 [구동부] 선정 결과 ({axis_selection} - 서보)")

      r_col1, r_col2 = st.columns([1, 2])
      r_col1.metric(
          "필요 토크 (안전율 포함)", f"{required_torque_with_sf:.3f} N·m"
      )

      with r_col2:
        selected_option = st.selectbox(
            "추천 모터 품번 (이론 연산 추천)",
            candidate_options,
            key=f"m_sel_{axis_selection}",
        )

      gear_ratios = ["1/5", "1/10", "1/20", "1/30"]
      selected_ratio = st.selectbox(
          "추천 감속비 선택", gear_ratios, index=1, key=f"r_sel_{axis_selection}"
      )
      selected_reducer_model = f"SHIMPO-VRS-{flange}-{selected_ratio.replace('/', '-')}"
      selected_motor_name = f"{calc_m_model} ({calc_power}W)"

  # [2단계] 안내·이송 섹션
  with st.expander(
      f"▶ 2단계: 안내·이송 [{axis_selection}] (LM가이드 & 볼스크류)",
      expanded=True,
  ):
    bs_lead = pitch_mm
    if weight_kg <= 50:
      bs_diameter = "Φ15 (C7급)"
    elif weight_kg <= 150:
      bs_diameter = "Φ20 (C7급)"
    else:
      bs_diameter = "Φ25 이상 (C5급)"

    selected_ball_screw = f"볼스크류 {bs_diameter} / 스트로크 {stroke_mm}mm"

    if weight_kg <= 30:
      lm_model, lm_load = "THK-SR15W", 30
    elif weight_kg <= 70:
      lm_model, lm_load = "THK-SR20W", 70
    elif weight_kg <= 150:
      lm_model, lm_load = "THK-SR25W", 150
    else:
      lm_model, lm_load = "THK-SR35W", 300

    st.success(
        f"📏 추천 LM 가이드: **{lm_model}** (허용하중: {lm_load}kg 이상)"
    )
    st.success(f"🔩 연동 볼스크류: **{selected_ball_screw}**")

  # [3단계] 센서·검출 섹션
  with st.expander(
      f"▶ 3단계: 센서·검출 [{axis_selection}] (근접센서 & 포토센서)",
      expanded=False,
  ):
    sensor_prox = "Omron 근접센서 (E2B-M12 - 원점/행정감지용) 2개"
    sensor_photo = "Omron 포토센서 (E3Z-T61 - 이송물 통과 감지용) 1세트"
    st.success(f"🔍 추천 원점/행정 센서: **{sensor_prox}**")
    st.success(f"📡 추천 통과 감지 센서: **{sensor_photo}**")

  # [4단계] 제어·전장 섹션
  with st.expander(
      f"▶ 4단계: 제어·전장 [{axis_selection}] (드라이버/인버터 & PLC)",
      expanded=False,
  ):
    plc_model = "Mitsubishi / Keyence 소형 PLC CPU 모듈 (I/O 32점 내장)"
    st.success(f"🔌 추천 구동 전장품: **{driver_name}**")
    st.success(f"🎛️ 추천 제어기: **{plc_model}**")

  # [5단계] 공압 섹션
  with st.expander(
      f"▶ 5단계: 공압 [{axis_selection}] (에어실린더 & 솔레노이드)",
      expanded=False,
  ):
    pneumatic_item = (
        "SMC 표준 에어실린더 (CQ2 시리즈) + 5포트 솔레노이드 밸브 매니폴드"
    )
    st.success(f"💨 추천 공압 부품: **{pneumatic_item}**")

# 오른쪽 패널: 실시간 통합 구매품 목록 (BOM) - 다축 통합 관리
with bom_col:
  st.subheader(f"🛒 실시간 통합 구매품 (BOM) - [{axis_selection}]")
  st.caption("선택한 축 조건 및 각 단계 사양이 실시간 연동됩니다.")

  if "AC 모터" in motor_type:
    motor_category_name = f"AC 인덕션 모터 ({axis_selection})"
    reducer_category_name = f"AC 기어드헤드 ({selected_ratio})"
  else:
    motor_category_name = f"파나소닉 서보 ({axis_selection})"
    reducer_category_name = f"Shimpo 감속기 ({selected_ratio})"

  bom_data = {
      "분류": ["구동부", "구동부", "안내·이송", "안내·이송", "센서", "제어·전장"],
      "구분": [
          motor_category_name,
          reducer_category_name,
          "LM 가이드",
          "볼스크류",
          "근접/포토센서",
          "드라이버/PLC",
      ],
      "부품명": [
          selected_motor_name,
          (
              selected_reducer_model
              if "AC 모터" not in motor_type
              else "GEARBOX-STD"
          ),
          lm_model,
          str(selected_ball_screw),
          "Omron E2B / E3Z 세트",
          driver_name,
      ],
      "수량": [1, 1, 2, 1, 2, 1],
  }
  bom_df = pd.DataFrame(bom_data)
  st.dataframe(bom_df, use_container_width=True, height=450)


  def convert_df_to_excel(df):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
      df.to_excel(writer, index=False, sheet_name="BOM_List")
    return output.getvalue()


  excel_file = convert_df_to_excel(bom_df)
  st.download_button(
      label="📥 전체 BOM 엑셀 다운로드",
      data=excel_file,
      file_name=f"fa_design_bom_{axis_selection}.xlsx",
      mime=(
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
      ),
      use_container_width=True,
  )