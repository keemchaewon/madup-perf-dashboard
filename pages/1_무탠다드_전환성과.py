"""무탠다드 상시/여성/홈/키즈세일즈 전환성과 대시보드.

데이터 소스: (MADUP)무탠다드 Total Report_*.xlsb 의 '1. 매체별 성과' 표
(extract_musinsa.py 로 musinsa_media_performance.csv 로 추출됨)

새 리포트 파일이 오면:
    python extract_musinsa.py
만 다시 실행하면 CSV가 갱신되고, 이 페이지도 새로고침 시 자동 반영됨.
"""

import os

import altair as alt
import pandas as pd

import streamlit as st

st.set_page_config(page_title="무탠다드 전환성과", page_icon="🍮", layout="wide")

st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #FCE9B4;
        border: 2px solid #8B5A2B;
        border-radius: 16px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricLabel"] { color: #5C3A1E; }
    section[data-testid="stSidebar"] { background-color: #FCE9B4; }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "musinsa_media_performance.csv")

BASIS_OPTIONS = {
    "MT_BZ(GMV)": ("구매수_MT_GMV", "매출_MT_GMV", "ROAS_MT_GMV"),
    "MT_BZ(GGMV)": ("구매수_MT_GGMV", "매출_MT_GGMV", "ROAS_MT_GGMV"),
    "M_BZ(GMV)": ("구매수_M_GMV", "매출_M_GMV", "ROAS_M_GMV"),
}


@st.cache_data
def load_data(mtime: float):
    return pd.read_csv(CSV_PATH)


if not os.path.exists(CSV_PATH):
    st.error(f"{CSV_PATH} 가 없습니다. 먼저 `python extract_musinsa.py` 를 실행해주세요.")
    st.stop()

df = load_data(os.path.getmtime(CSV_PATH))

st.title("🍮 무탠다드 상시/여성/홈/키즈세일즈 전환성과")
st.caption("MUSINSA STANDARD Total Report 기준 매체별 성과 — 전환 집계 기준을 바꿔가며 비교해보세요.")

st.sidebar.header(":material/filter_alt: 필터")
campaigns = sorted(df["캠페인"].unique())
selected_campaigns = st.sidebar.multiselect("캠페인", campaigns, default=campaigns)
basis_label = st.sidebar.radio("전환성과 기준", list(BASIS_OPTIONS.keys()), index=0)
purchase_col, revenue_col, roas_col = BASIS_OPTIONS[basis_label]

f = df[df["캠페인"].isin(selected_campaigns)].copy()

# ---------------------------------------------------------------------------
# KPI
# ---------------------------------------------------------------------------
total_spend = f["지출금액"].sum()
total_revenue = f[revenue_col].sum()
total_purchase = f[purchase_col].sum()
blended_roas = total_revenue / total_spend if total_spend else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("총 지출금액", f"{total_spend:,.0f}원")
c2.metric(f"매출 ({basis_label})", f"{total_revenue:,.0f}원")
c3.metric(f"구매 수 ({basis_label})", f"{total_purchase:,.0f}건")
c4.metric(f"ROAS ({basis_label})", f"{blended_roas:.2f}")

st.divider()

col1, col2 = st.columns(2)

with col1:
    st.subheader("캠페인별 지출 & 매출")
    by_campaign = f.groupby("캠페인", as_index=False).agg(지출금액=("지출금액", "sum"), 매출=(revenue_col, "sum"))
    by_campaign_long = by_campaign.melt("캠페인", var_name="지표", value_name="값")
    chart1 = (
        alt.Chart(by_campaign_long)
        .mark_bar()
        .encode(
            x=alt.X("캠페인:N", title=None),
            y=alt.Y("값:Q", title=None),
            color="지표:N",
            xOffset="지표:N",
            tooltip=["캠페인:N", "지표:N", "값:Q"],
        )
        .properties(height=320)
    )
    st.altair_chart(chart1, width="stretch")

with col2:
    st.subheader("캠페인별 ROAS")
    by_campaign_roas = f.groupby("캠페인").apply(
        lambda g: g["지출금액"].sum() and g[revenue_col].sum() / g["지출금액"].sum() or 0,
        include_groups=False,
    ).reset_index(name="ROAS")
    chart2 = (
        alt.Chart(by_campaign_roas)
        .mark_bar()
        .encode(
            x=alt.X("캠페인:N", title=None),
            y=alt.Y("ROAS:Q"),
            color=alt.value("#8B5A2B"),
            tooltip=["캠페인:N", "ROAS:Q"],
        )
        .properties(height=320)
    )
    st.altair_chart(chart2, width="stretch")

st.subheader("매체별 성과 (캠페인 통합)")
by_media = f.groupby("매체", as_index=False).agg(
    지출금액=("지출금액", "sum"), 노출=("노출", "sum"), 링크클릭=("링크클릭", "sum"),
    구매수=(purchase_col, "sum"), 매출=(revenue_col, "sum"),
)
by_media["ROAS"] = (by_media["매출"] / by_media["지출금액"]).round(2)
by_media["CTR(%)"] = (by_media["링크클릭"] / by_media["노출"] * 100).round(2)
st.dataframe(by_media.sort_values("매출", ascending=False), width="stretch", hide_index=True)

chart3 = (
    alt.Chart(by_media)
    .mark_bar()
    .encode(
        x=alt.X("매출:Q"),
        y=alt.Y("매체:N", sort="-x"),
        tooltip=["매체:N", "지출금액:Q", "매출:Q", "ROAS:Q"],
    )
    .properties(height=300)
)
st.altair_chart(chart3, width="stretch")

st.subheader("캠페인 x 매체 상세")
detail_cols = ["캠페인", "매체", "지출금액", "노출", "링크클릭", "CPM", "CTR", "CPC", purchase_col, revenue_col, roas_col]
st.dataframe(f[detail_cols], width="stretch", hide_index=True)
