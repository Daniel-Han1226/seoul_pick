"""
SEOUL PICK - 오늘 어디가 한산할까?

[Spyder에서 실행]  이 파일을 열고 F5 → Streamlit 서버가 켜지고 브라우저가 열립니다.
[터미널에서 실행]  streamlit run app.py
[배포]             GitHub에 올린 뒤 Streamlit Community Cloud에서 app.py 선택
[인증키]           이름 seoulkey (내 컴퓨터: .env / 배포: Streamlit Secrets)

데이터 출처: 서울 열린데이터광장 '서울시 실시간 도시데이터'
"""
import html
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import altair as alt
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit.runtime import exists as streamlit_is_running

# app.py와 같은 폴더의 .env 파일 읽기 (utf-8-sig: 메모장 BOM 대응)
load_dotenv(Path(__file__).with_name(".env"), encoding="utf-8-sig")


# ─────────────────────────────────────────────────────────────
# 0. Spyder(F5)로 실행하면 streamlit run 으로 다시 실행
# ─────────────────────────────────────────────────────────────
def launch_from_ide():
    cmd = [sys.executable, "-m", "streamlit", "run", os.path.abspath(__file
           "--server.showEmailPro"
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)  # Windows: 새 창에서 
    subprocess.Popen(cmd, creationflags=fl
                     cwd=os.path.dirname(os.pat
    print("Streamlit 서버를 시작했습니다. 잠시 후 브라우저가 열립니
    print("열리지 않으면 http://localhost:8501 로 접속하세
    print("종료하려면 새로 열린 검은 창을 닫으세


# ─────────────────────────────────────────────────────────────
# 1. 장소 목록 (실시간 도시데이터 매뉴얼 V8.5, 121곳)
# ─────────────────────────────────────────────────────────────
def split(text):
    return [name.strip() for name in text.split("|") if name.stri


PLACES = {
    "고궁·문화유산": split("경복궁|광화문·덕수궁|보신각|서울 암사동 유적|창덕궁·종
    "관광특구": sp
        "강남 MICE 관광특구|동대문 관광특구|명동 관광특구|이태원 관광
        "잠실 관광특구|종로·청계 관광특구|홍대 관광
    "공원": sp
        "강서한강공원|고척돔|광나루한강공원|광화문광장|국립중앙박물관·용산가족
        "난지한강공원|남산공원|노들섬|뚝섬한강공원|망원한강공원|반포한강공원|보라매
        "북서울꿈의숲|서대문독립공원|서리풀공원·몽마르뜨공원|서울대공원|서울숲
        "송현녹지광장|아차산|안양천|양화한강공원|어린이대공원|여의도한강공원|여의
        "올림픽공원|월드컵공원|응봉산|이촌한강공원|잠실종합운동장|잠실한강
        "잠원한강공원|청계산|홍제
    "발달상권": sp
        "가락시장|가로수길|광장(전통)시장|김포공항|남대문시장|노량진|덕수궁길·정
        "북창동 먹자골목|북촌한옥마을|서촌|성수카페거리|송리단길·호수단길|신촌 스타
        "압구정로데오거리|여의도|연남동|영등포 타임스퀘어|용리단길|이태원 앤틱가구
        "익선동|인사동|잠실롯데타워·석촌호수|창동 신경제 중심지|청담동 명품
        "청량리 제기동 일대 전통시장|해방촌·경리단길|DDP(동대문디자인플
        "DMC(디지털미디어
    "인구밀집지역": sp
        "가산디지털단지역|강남역|건대입구역|고덕역|고속터미널역|교대역|구로디지털단
        "구로역|군자역|대림역|동대문역|뚝섬역|미아사거리역|발산역|사당역|삼각
        "서울대입구역|서울식물원·마곡나루역|서울역|선릉역|성신여대입구역|수유역|숭
        "시의회 앞|신논현역·논현역|신도림역|신림역|신정네거리역|신촌·이대역|쌍
        "양재역|역삼역|연신내역|오목교역·목동운동장|왕십리역|용산역|이태원역|잠실새
        "잠실역|장지역|장한평역|천호역|총신대입구(이수)역|충정로역|합정역|혜
        "홍대입구역(2호선)|회
}
CATEGORY_OF = {name: cat for cat, names in PLACES.items() for name in names}

DEFAULT_PLACES = [
    "광화문·덕수궁", "경복궁", "창덕궁·종묘", "명동 관광특구", "홍대 관광특
    "남산공원", "서울숲공원", "여의도한강공원", "북촌한옥마을", "익선동", "성수카페거
    "국립중앙박물관·용산가족공원", "DDP(동대문디자인플라자)", "잠실롯데타워·석촌호
    "영등포 타임스퀘
]
# 실내에서 시간을 보낼 곳이 있는 장소 (직접 수정 가능한 자체 분류)
INDOOR_FRIENDLY = {
    "국립중앙박물관·용산가족공원", "DDP(동대문디자인플라자)", "잠실롯데타워·석촌호
    "영등포 타임스퀘어", "강남 MICE 관광특구", "광화문·덕수궁", "명동 관광특
    "홍대 관광특구", "잠실 관광특구", "이태원 관광특구", "강남역", "성수카페거리", "고척
}

# 혼잡도 단계: (순서, 점수, 색, 이모지)
LEVELS = {
    "여유": (1, 55, "#16a34a", "
    "보통": (2, 40, "#ca8a04", "
    "약간 붐빔": (3, 22, "#ea580c", "
    "붐빔": (4, 8, "#dc2626", "
}
UNKNOWN_LEVEL = (9, 20, "#64748b", "⚪")
KST = timezone(timedelta(hours=9))


# ─────────────────────────────────────────────────────────────
# 2. API 호출 및 XML 해석
# ─────────────────────────────────────────────────────────────
def to_float(value):
    
        return floa
    except (TypeError, ValueErr
        ret


def fields(element):
    """XML 요소의 바로 아래 값들을 dict로 변
    if element is N
        r
    return {c.tag: (c.text or "").strip() for c in element if len(c) =


def parse_citydata(xml_bytes):
    root = ET.fromstring(xml_by
    city = root.find(".//CITYDA
    if city is None:  # 인증키 오류, 장소명 오류
        code = root.findtext(".//RESULT.CODE") or root.findtext(".//CODE"
        msg = (root.findtext(".//RESULT.MESSAGE") or root.findtext(".//M
               or "데이터가 
        raise ValueError(f"{code} {msg.st

live = city.find("./LIVE_PPLTN_STTS/LIVE_PPLTN_STTS")
if live is None:
    raise ValueError("인구 데이터가 없습니

subway = []
for s in city.findall("./SUB_STTS/SUB_STTS"):
    label = f"{s.findtext('SUB_STN_NM', '')} ({s.findtext('SUB_STN_LINE', '')}호
    if s.findtext("SUB_STN_NM") and label not in sub
        subway.appen

return {
    "name": city.findtext("AREA_NM", 
    "live": fields(li
    "forecast": [fields(f) for f in live.findall("./FCST_PPLTN/FCST_PPLTN
    "weather": fields(city.find("./WEATHER_STTS/WEATHER_STTS
    "road": fields(city.find(".//AVG_ROAD_DATA
    "parking": [fields(p) for p in city.findall("./PRK_STTS/PRK_STTS
    "subway": sub
}


def fetch_place(api_key, place):
    url = (f"http://openapi.seoul.go.kr:8088/{quote(api_key, safe='
           f"/xml/citydata/1/5/{quote(place, 
    
        response = requests.get(url, tim
        response.raise_for_
        data = parse_citydata(response.
        data["name"]
        return place, da
    except requests.RequestException a
        # 예외 메시지에는 인증키가 포함된 URL이 있어 종류
        return place, None, f"통신 오류 ({type(e).__n
    except (ET.ParseError, ValueError) a
        return place, None, str(e).replace(api_key


@st.cache_data(ttl=300, show_spinner=False)  # 5분 동안 재사용
def fetch_many(api_key, places):
    with ThreadPoolExecutor(max_workers=8) as p
        results = list(pool.map(lambda p: fetch_place(api_key, p), 
    data = {p: d for p, d, _ in results i
    errors = {p: e for p, _, e in results i
    fetched_at = datetime.now(KST).strftime("%H:
    return data, errors, fetche


# ─────────────────────────────────────────────────────────────
# 3. 나들이 점수 (혼잡 55 + 강수 20 + 미세먼지 15 + 기온 10 = 100)
# ─────────────────────────────────────────────────────────────
def outing_score(level, w, indoor):
    crowd = LEVELS.get(level, UNKNOWN_LEVEL
    raining = w.get("PRECPT_TYPE", "") not in ("", "-", "없음", "정보없
    rain = 20 if not raining else (15 if indoor els
    bad_dust = 8 if indoor el
    dust = {"좋음": 15, "보통": 11, "나쁨": bad_dust, "매우나쁨": bad_dust}.
        w.get("PM10_INDEX", "").replace(" ",
    temp = to_float(w.get("TEM
    if temp is N
        com
    elif 10 <= temp <=
        comf
    elif 0 <= temp <=
        com
    e
        comfort = 5 if indoo
    return crowd + rain + dust + com


def parking_rows(parking):
    rows 
    for p in park
        total, parked = to_float(p.get("CPCTY")), to_float(p.get("CUR_PR
        fre
        if p.get("CUR_PRK_YN") == "Y" and total is not None and parked is n
            free = max(int(total - parked), 0)  # CUR_PRK_CNT = 주차된 차량 
        rows.
            "주차장": p.get("PR
            "전체 면수": None if total is None else
            "남은 면수(추
            "기본요금(원)": p.get("RAT
            "주소": p.get("ROAD_ADDR") or p.get("ADDRE
  
    return 


def build_table(data):
    rows 
    for name, d in data.item
        live, w = d["live"], d["w
        level = live.get("AREA_CONGEST_LVL", "정보
        indoor = name in INDOOR_
        low = to_float(live.get("AREA_PPLT
        high = to_float(live.get("AREA_PPLT
        free = [r["남은 면수(추정)"] for r in parking_rows(d["pa
                if r["남은 면수(추정
        rows.
            "
            "분류": CATEGORY_OF.get(name
            "실내가
            "혼잡
            "순서": LEVELS.get(level, UNKNOW
            "추정인구": None if low is None or high is None else int((low +
            "기온": to_float(w.g
            "강수": w.get("PRECPT_TY
            "미세먼지": w.get("PM10_IND
            "초미세먼지": w.get("PM25_IND
            "도로소통": d["road"].get("ROAD_TRAFFIC_I
            "주차가능": sum(free) if fre
            "추천점수": outing_score(level,
  
    table = pd.DataFrame(rows).astype({"추정인구": "Int64", "주차가능": "Int6
    return table.sort_values(["순서", "추정인구"], na_position="last").reset_index(drop=T


# ─────────────────────────────────────────────────────────────
# 4. 화면 디자인
# ─────────────────────────────────────────────────────────────
CSS = """
<style>
.block-container {max-width: 1120px; padding-top: 3.5rem;}
.hero {color: #fff; border-radius: 28px; padding: 40px 40px 34px; margin-bottom: 18px;
  background: radial-gradient(circle at 90% 0%,rgba(255,255,255,.22),transparent 40%
  linear-gradient(130deg,#064e3b 0%,#0f766e 40%,#2563eb 100%
  box-shadow: 0 16px 36px rgba(15,118,110,.28)
.hero .brand {font-size: 13px; letter-spacing: 5px; font-weight: 800; color: #a7f3d0;}
.hero .title {font-size: clamp(27px,4vw,42px); font-weight: 900; margin: 8px 0;}
.hero .chip {display: inline-block; margin: 16px 8px 0 0; padding: 6px 14px;
  border-radius: 999px; background: rgba(255,255,255,.16); font-size: 13px
.stats {display: grid; grid-template-columns: repeat(auto-fit,minmax(130px,1fr));
  gap: 12px; margin: 8px 0 18px
.stat {background: #fff; color: #0f172a; border-radius: 16px; padding: 14px 18px;
  border: 1px solid #e2e8f0; border-left: 6px solid var(--c)
.stat span {display: block; font-size: 13px; color: #64748b;}
.stat b {font-size: 24px;}
.card {background: #fff; color: #0f172a; border: 1px solid #e2e8f0; border-radius: 20px;
  border-top: 7px solid var(--c); padding: 20px; margin-bottom: 12p
  box-shadow: 0 8px 22px rgba(15,23,42,.07)
.card .rank {font-size: 13px; color: #64748b; font-weight: 700;}
.card .name {font-size: 20px; font-weight: 800; margin: 6px 0 10px; min-height: 56px;}
.card .score {font-size: 36px; font-weight: 900; margin-top: 8px; color: #0f766e;}
.bar {height: 8px; border-radius: 9px; background: #e2e8f0; margin: 4px 0 14px;}
.bar i {display: block; height: 8px; border-radius: 9px;
  background: linear-gradient(90deg,#10b981,#2563eb)
.memo {font-size: 13px; color: #475569; line-height: 1.8;}
.best {border-radius: 20px; padding: 22px 26px; margin-bottom: 16px; color: #064e3b;
  line-height: 1.9; background: linear-gradient(120deg,#d1fae5,#dbeafe)
.best .pick {font-size: 26px; font-weight: 900; margin-right: 8px;}
.badge {display: inline-block; color: #fff; border-radius: 999px; padding: 2px 12px;
  font-size: 13px; font-weight: 700; background: var(--c)
div[data-testid="stMetric"] {border: 1px solid rgba(148,163,184,.35);
  border-radius: 16px; padding: 12px 16px
</style>
"""


def color_of(level):
    return LEVELS.get(level, UNKNOWN_LEVEL


def badge(level):
    return f'<span class="badge" style="--c:{color_of(level)}">{html.escape(level)}</sp


def temp_text(value):
    return "-" if pd.isna(value) else f"{value:.1f}


def level_color():
    return alt.Color("혼잡도:N", legend=alt.Legend(orient="top"), scale=alt.Sc
        domain=list(LEVELS), range=[v[2] for v in LEVELS.val


def render_stats(table, fetched_at):
    items = [("조회한 장소", f"{len(table)}곳", "#2563e
    for level in LEV
        items.append((level, f"{(table['혼잡도'] == level).sum()}곳", color_of(
    items.append(("조회 시각", fetched_at, "#64748
    boxes = "".j
        f'<div class="stat" style="--c:{c}"><span>{k}</span><b>{v}</b
        for k, v, c i
    st.markdown(f'<div class="stats">{boxes}</div>', unsafe_allow_html=T


def render_top3(table):
    st.subheader("🌿 지금 추천하는 장소 TOP
    include_station = st.checkbox("역세권 등 인구밀집지역도 추천에 포함", value=Fa
    pool = table if include_station else table[table["분류"] != "인구밀집지
    if pool.em
        st.info("추천할 장소가 없습니다. 다른 장소를 더 선택해 보
      
    calm = pool[pool["혼잡도"].isin(["여유", "보통
    if calm.em
        st.warning("지금은 '여유·보통'인 곳이 없어, 점수가 높은 순서로 보여드립
        cal

top = calm.sort_values(["추천점수", "추정인구"], ascending=[False, True]).head(3)
columns = st.columns(3)
for i, (column, (_, row)) in enumerate(zip(columns, top.iterrows())):
    people = "-" if pd.isna(row["추정인구"]) else f"약 {row['추정인구']:,}
    parking = "정보 없음" if pd.isna(row["주차가능"]) else f"약 {row['주차가능']:,}
    column.markdown(
<div class="card" style="--c:{color_of(row['혼잡도'])}">
<div class="rank">{['🥇', '🥈', '🥉'][i]} {i + 1}순위 · {html.escape(row['분류'])}</div>
<div class="name">{html.escape(row['장소'])}</div>
{badge(row['혼잡도'])}
<div class="score">{row['추천점수']}<span style="font-size:14px"> / 100점</span></div>
<div class="bar"><i style="width:{row['추천점수']}%"></i></div>
<div class="memo">👥 {people}<br>
🌡️ {temp_text(row['기온'])} · 😷 {html.escape(row['미세먼지'])}<br>
🅿️ 주차 여유 {parking}</div>
</div>""", unsafe_allow_html=True)


def render_ranking(table):
    st.caption("혼잡도 단계가 낮은 순이며, 같은 단계에서는 추정 인구가 적은 순입니
               "혼잡도는 장소별 기준이 달라 인구수만으로 비교하면 
    view = table.co
    view.insert(0, "순위", range(1, len(view) +
    view["혼잡도"] = view["혼잡도"].
        lambda x: f"{LEVELS.get(x, UNKNOWN_LEVEL)[3
    st.datafr
        view[["순위", "장소", "분류", "혼잡도", "추정인구", "
              "미세먼지", "도로소통", "
        hide_index=True, width="s
        column_config={"기온": st.column_config.NumberColumn("기온(℃)", format="

chart_data = table.dropna(subset=["추정인구"])
chart = alt.Chart(chart_data).mark_bar(cornerRadiusEnd=6).encode(
    x=alt.X("추정인구:Q", title="추정 인구 (평균, 명
    y=alt.Y("장소:N", sort="x", title=None, axis=alt.Axis(labelLimit=22
    color=level_colo
    tooltip=["장소", "혼잡도", "추정인
).properties(height=max(220, 28 * len(chart_data)))
st.altair_chart(chart, width="stretch")


def render_outing(table):
    ranked = table.sort_values(["추천점수", "추정인구"], ascending=[False, Tr
    best = ranked.ilo
    if best["강수"] not in ("-", "없음", "정보없
        tip = "☔ 비·눈 소식이 있어요. 점수는 실내 활동이 가능한 곳의 감점을 줄였습
    elif "나쁨" in best["미세먼
        tip = "😷 미세먼지가 나빠요. 실내 활동이 가능한 곳을 권합
    elif pd.notna(best["기온"]) and best["기온"] <
        tip = "🧣 날이 쌀쌀해요. 따뜻하게 입고 나가
    e
        tip = "🚶 현재 날씨와 혼잡도를 확인하고 나들이를 즐겨보

st.markdown(f"""
<div class="best">오늘의 SEOUL PICK 1위<br>
<span class="pick">{html.escape(best['장소'])}</span>{badge(best['혼잡도'])}<br>
추천 점수 <b>{best['추천점수']}점</b> · {temp_text(best['기온'])}
· 미세먼지 {html.escape(best['미세먼지'])}<br>{tip}</div>""", unsafe_allow_html=True)

st.dataframe(
    ranked[["장소", "분류", "추천점수", "혼잡도", "기온", "강
            "미세먼지", "초미
    hide_index=True, width="stret
    column_conf
        "추천점수": st.column_config.Progres
            "추천점수", min_value=0, max_value=100, f
        "기온": st.column_config.NumberColumn("기온(℃)", format="
st.caption("점수 = 혼잡도(55) + 강수(20) + 미세먼지(15) + 기온(10). "
           "서울시 공식 지표가 아닌 이 앱의 자체 기준


def render_detail(data, table):
    place = st.selectbox("상세 정보를 확인할 장소", table["장소"].tolis
    d = data[pl
    live, w, road = d["live"], d["weather"], d["ro
    level = live.get("AREA_CONGEST_LVL", "정보없
    low = to_float(live.get("AREA_PPLTN_MI
    high = to_float(live.get("AREA_PPLTN_MA
    people = "-" if low is None or high is None else f"{low:,.0f}~{high:,.0f}

st.markdown(f"""
<div class="card" style="--c:{color_of(level)}">{badge(level)}
<div style="font-size:22px;font-weight:800;margin:10px 0">👥 {people}</div>
<div>{html.escape(live.get('AREA_CONGEST_MSG', ''))}</div>
<div class="memo">인구 기준시각 {html.escape(live.get('PPLTN_TIME', '-'))}</div></div>
""", unsafe_allow_html=True)
if live.get("REPLACE_YN") == "Y":
    st.warning("이 장소의 인구 데이터는 현재 대체 데이터입니

st.markdown("#### 🌤️ 날씨")
c = st.columns(4)
c[0].metric("기온", f"{w.get('TEMP') or '-'}℃")
c[1].metric("체감온도", f"{w.get('SENSIBLE_TEMP') or '-'}℃")
c[2].metric("미세먼지", w.get("PM10_INDEX") or "-")
c[3].metric("초미세먼지", w.get("PM25_INDEX") or "-")
if w.get("PCP_MSG"):
    st.info(w["PCP_MS

forecast = pd.DataFrame(d["forecast"])
if {"FCST_TIME", "FCST_CONGEST_LVL", "FCST_PPLTN_MAX"} <= set(forecast.columns):
    st.markdown("#### ⏰ 시간대별 혼잡 예
    forecast["시각"] = pd.to_datet
        forecast["FCST_TIME"], errors="coerce").dt.strftime("%d일
    forecast["예상인구"] = pd.to_numeric(forecast["FCST_PPLTN_MAX"], errors="coer
    forecast["혼잡도"] = forecast["FCST_CONGEST_L
    forecast = forecast.dropna(subset=["시각", "예상인
    if not forecast.em
        chart = alt.Chart(forecast).mark_bar(cornerRadiusEnd=5)
            x=alt.X("시각:N", sort=None, 
            y=alt.Y("예상인구:Q", title="예상 인구 (
            color=le
            tooltip=["시각", "혼잡도", "예
        ).properties(hei
        st.altair_chart(chart, width="s
        best = forecast
            순서=forecast["혼잡도"].map(lambda x: LEVELS.get(x, UNKNOW
        ).sort_values(["순서", "예상인구"])
        st.success(f"예측 구간 중 가장 한산한 시각: {best['시각']} ({best['혼잡

st.markdown("#### 🚗 교통 · 주차")
c = st.columns(2)
c[0].metric("주변 도로 소통", road.get("ROAD_TRAFFIC_IDX") or "-")
speed = road.get("ROAD_TRAFFIC_SPD")
c[1].metric("평균 속도", f"{speed} km/h" if speed else "-")
if road.get("ROAD_MSG"):
    st.caption(road["ROAD_MS
if d["subway"]:
    st.write("🚇 가까운 지하철역: " + ", ".join(d["subway

rows = parking_rows(d["parking"])
if rows:
    parking = pd.DataFrame(rows).ast
        {"전체 면수": "Int64", "남은 면수(추정)": "
    st.dataframe(parking, hide_index=True, width="stret
    st.caption("남은 면수는 '전체 면수 − 현재 주차 대수'로 계산했습니다. 빈칸은 실시간 미제공입니
else:
    st.info("이 장소는 제공되는 주차장 정보가 없습니


# ─────────────────────────────────────────────────────────────
# 5. 장소 선택
# ─────────────────────────────────────────────────────────────
def set_selection(mode):
    """빠른 선택 버튼: default(추천) / all(전체) / none(해제
    for category, names in PLACES.item
        if mode =
            picked =
        elif mode == "d
            picked = [p for p in names if p in DEF
     
           
        st.session_state[f"places_{category}"] 
    if mode != "no
        st.session_state["categories"] = list


def render_selector():
    if "categories" not in st.session_st
        set_selection("d
    # 숨긴 분류의 선택 상태도 
    for key in ["categories"] + [f"places_{c}" for c in PLAC
        if key in st.sessio
            st.session_state[key] = st.sessio

with st.expander("📍 비교할 장소 선택 (누르면 선택/해제)", expanded=True):
    b1, b2, b3 = st.column
    b1.button("⭐ 추천 장소", on_click=set_selection, args=("default",), width="stret
    b2.button("✅ 전체 선택", on_click=set_selection, args=("all",), width="stret
    b3.button("🧹 모두 해제", on_click=set_selection, args=("none",), width="stret

categories = st.pills("장소 분류", list(PLACES), selection_mode="multi",
                 
places = []
for category, names in PLACES.items():
    if category in categor
        places += st.pills(f"**{category}** ({len(names)}곳)"
                           selection_mode="multi"
st.caption(f"현재 {len(places)}곳 선택 (장소당 API 1회 호출)")
return places


# ─────────────────────────────────────────────────────────────
# 6. 메인 화면
# ─────────────────────────────────────────────────────────────
def get_api_key():
    """Streamlit Secrets → .env 순서. 이름은 seoulkey 또는 SEOUL_API_KE
    for name in ("seoulkey", "SEOUL_API_KE
    
            value = st.secrets.g
        except Exception:  # secrets.toml 파일이 없
          
        value = (value or os.getenv(name, ""))
        i
            
    retur


def main():
    st.set_page_config(page_title="SEOUL PICK – 오늘 어디가 한산할
                       page_icon
    st.markdown(CSS, unsafe_allow_html=T
    st.markdown
<div class="hero">
  <div class="brand">SEOUL PICK</di
  <div class="title">오늘 어디가 한산할까? 🌿</di
  <div>붐비는 곳은 피하고, 지금 여유로운 서울을 골라보세요.</di
  <span class="chip">👥 실시간 혼잡도</span><span class="chip">🌤️ 날씨·미세먼지</spa
  <span class="chip">🚗 교통·주차</span><span class="chip">⏰ 혼잡 예측</spa
</div>""", unsafe_allow_html=True)

with st.expander("📌 프로젝트 설명서 보기"):
    st.markdown
SEOUL PICK은 서울 열린데이터광장의 서울시 실시간 도시데이터 API로
서울 주요 관광지·번화가의 혼잡도, 날씨, 도로 소통, 주차 정보를 비교하는 서비스입니다.

- 실시간 혼잡도 조회: 추정 인구와 혼잡 단계(여유·보통·약간 붐빔·붐빔)
- 비교 및 순위: 선택한 명소를 한산한 순서로 정렬
- 나들이 추천: 혼잡도·강수·미세먼지·기온을 합산해 장소 제안
- 상세 조회: 시간대별 예측, 도로 소통, 지하철역, 주차장
- 사용 순서: 장소 선택 → TOP 3 확인 → 상세 탭에서 교통·주차 확인
""")

with st.sidebar:
    st.header("⚙️ 조회 설
    api_key = get_api_k
    if not api_
        api_key = st.text_input("서울 열린데이터광장 인증키", type="password")
    place_filter = st.radio("선호 나들이 유
                            ["전체 보기", "실내 가능 장소
    if st.button("🔄 실시간 데이터 새로고침", width="stretc
        fetch_many
    st.caption("조회 결과는 5분 동안 재사용됩니

if api_key:
    places = render_select
else:
    st.info("인증키가 없으면 샘플키로 '광화문·덕수궁'만 조회합니
    api_key, places = "sample", ["광화문·덕수

if not places:
    st.info("비교할 장소를 하나 이상 선택하세
    re

with st.spinner(f"{len(places)}곳의 실시간 데이터를 불러오는 중..."):
    data, errors, fetched_at = fetch_many(api_key, tuple(plac

if errors:
    with st.expander(f"⚠️ 불러오지 못한 장소 {len(errors)}
        for place, message in errors.
            st.write(f"- {place}:
if not data:
    st.error("데이터를 가져오지 못했습니다. 인증키와 네트워크를 확인한 뒤 새로고침하세
    re

table = build_table(data)
if place_filter == "실내 가능 장소만":
    table = table[table["실내가
elif place_filter == "야외/공원 위주":
    table = table[table["분류"].isin(["공원", "고궁·문화유산
if table.empty:
    st.info("선택한 유형에 맞는 장소가 없습니다. 유형이나 장소를 바꿔 보세
    re

render_stats(table, fetched_at)
render_top3(table)

tab1, tab2, tab3 = st.tabs(
    ["📊 혼잡도 비교·순위", "🌤️ 날씨 + 나들이 추천", "🔍 상세·교통·주
with tab1:
    render_ranking(ta
with tab2:
    render_outing(ta
with tab3:
    render_detail(data, ta

st.divider()
st.caption("출처: 서울 열린데이터광장 · 서울시 실시간 도시데이터 | "
           "인구는 통신 데이터 기반 추정치로 실제와 다를 수 있


if __name__ == "__main__":
    if streamlit_is_runnin
      
    e
        launch_fr
