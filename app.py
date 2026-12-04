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
    cmd = [sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__),
           "--server.showEmailPrompt=false"]
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)  # Windows: 새 창에서 실행
    subprocess.Popen(cmd, creationflags=flags,
                     cwd=os.path.dirname(os.path.abspath(__file__)))
    print("Streamlit 서버를 시작했습니다. 잠시 후 브라우저가 열립니다.")
    print("열리지 않으면 http://localhost:8501 로 접속하세요.")
    print("종료하려면 새로 열린 검은 창을 닫으세요.")


# ─────────────────────────────────────────────────────────────
# 1. 장소 목록 (실시간 도시데이터 매뉴얼 V8.5, 121곳)
# ─────────────────────────────────────────────────────────────
def split(text):
    return [name.strip() for name in text.split("|") if name.strip()]


PLACES = {
    "고궁·문화유산": split("경복궁|광화문·덕수궁|보신각|서울 암사동 유적|창덕궁·종묘"),
    "관광특구": split(
        "강남 MICE 관광특구|동대문 관광특구|명동 관광특구|이태원 관광특구|"
        "잠실 관광특구|종로·청계 관광특구|홍대 관광특구"),
    "공원": split(
        "강서한강공원|고척돔|광나루한강공원|광화문광장|국립중앙박물관·용산가족공원|"
        "난지한강공원|남산공원|노들섬|뚝섬한강공원|망원한강공원|반포한강공원|보라매공원|"
        "북서울꿈의숲|서대문독립공원|서리풀공원·몽마르뜨공원|서울대공원|서울숲공원|"
        "송현녹지광장|아차산|안양천|양화한강공원|어린이대공원|여의도한강공원|여의서로|"
        "올림픽공원|월드컵공원|응봉산|이촌한강공원|잠실종합운동장|잠실한강공원|"
        "잠원한강공원|청계산|홍제폭포"),
    "발달상권": split(
        "가락시장|가로수길|광장(전통)시장|김포공항|남대문시장|노량진|덕수궁길·정동길|"
        "북창동 먹자골목|북촌한옥마을|서촌|성수카페거리|송리단길·호수단길|신촌 스타광장|"
        "압구정로데오거리|여의도|연남동|영등포 타임스퀘어|용리단길|이태원 앤틱가구거리|"
        "익선동|인사동|잠실롯데타워·석촌호수|창동 신경제 중심지|청담동 명품거리|"
        "청량리 제기동 일대 전통시장|해방촌·경리단길|DDP(동대문디자인플라자)|"
        "DMC(디지털미디어시티)"),
    "인구밀집지역": split(
        "가산디지털단지역|강남역|건대입구역|고덕역|고속터미널역|교대역|구로디지털단지역
