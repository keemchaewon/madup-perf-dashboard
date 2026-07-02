"""월간 채널 리포팅 vs 앱스플라이어 실전환 신뢰도 리뷰.

대행사 월간 리뷰 미팅에서 "이번달 A매체 리포팅이 실전환보다 X% 과대/과소" 를
클라이언트에게 설명할 근거를 만드는 화면. 일별 화면(홈)과 달리 월 단위로 롤업한다.
"""

import altair as alt
import pandas as pd

import streamlit as st
from data_loader import load_all

st.set_page_config(page_title="월간 채널 신뢰도 리뷰", page_icon="🍮", layout="wide")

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

CAUTION_THRESHOLD_PCT = 15.0  # 이 값(절대 %) 넘으면 "설명 필요" 대상으로 표시


@st.cache_data
def _load():
    return load_all()


channel_df, af_df, merged = _load()

if channel_df is None:
    st.error("data/channel/*_channel.csv 또는 data/appsflyer/*_appsflyer.csv 파일을 찾을 수 없습니다.")
    st.stop()

st.title("🍮 월간 채널 신뢰도 리뷰")
st.caption("매체가 보고하는 성과와 앱스플라이어 실전환의 월간 괴리를 클라이언트 리뷰용으로 정리합니다.")

channel_df["월"] = channel_df["날짜"].dt.strftime("%Y-%m")
merged["월"] = merged["날짜"].dt.strftime("%Y-%m")

months = sorted(channel_df["월"].unique())
st.sidebar.header(":material/filter_alt: 필터")
selected_month = st.sidebar.selectbox("리뷰 대상 월", months, index=len(months) - 1)
threshold = st.sidebar.slider("설명 필요 기준 (|차이 %|)", 5, 50, int(CAUTION_THRESHOLD_PCT), step=5)

if len(months) == 1:
    st.info(f"현재 데이터가 {months[0]} 한 달치만 있습니다. 다음 달 데이터가 쌓이면 MoM 추이가 함께 표시됩니다.")

m = merged[merged["월"] == selected_month]

# ---------------------------------------------------------------------------
# 월간 KPI
# ---------------------------------------------------------------------------
total_purchase = m["구매"].sum()
af_purchase = m["af_구매"].sum()
total_revenue = m["구매매출"].sum()
af_revenue = m["af_구매매출"].sum()

purchase_gap_pct = (af_purchase - total_purchase) / total_purchase * 100 if total_purchase else 0
revenue_gap_pct = (af_revenue - total_revenue) / total_revenue * 100 if total_revenue else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("구매 (채널 리포팅)", f"{total_purchase:,.0f}건")
c2.metric("구매 (AF 실전환)", f"{af_purchase:,.0f}건", f"{purchase_gap_pct:+.1f}%")
c3.metric("구매매출 (채널 리포팅)", f"{total_revenue:,.0f}원")
c4.metric("구매매출 (AF 실전환)", f"{af_revenue:,.0f}원", f"{revenue_gap_pct:+.1f}%")

st.divider()

# ---------------------------------------------------------------------------
# 채널별 월간 괴리
# ---------------------------------------------------------------------------
st.subheader(f"{selected_month} 채널별 리포팅 vs 실전환 괴리")

by_channel = m.groupby("채널", as_index=False).agg(
    구매_채널=("구매", "sum"), 구매_AF=("af_구매", "sum"),
    매출_채널=("구매매출", "sum"), 매출_AF=("af_구매매출", "sum"),
)
by_channel["구매_차이(%)"] = (
    (by_channel["구매_AF"] - by_channel["구매_채널"]) / by_channel["구매_채널"].replace(0, pd.NA) * 100
).round(1)
by_channel["매출_차이(%)"] = (
    (by_channel["매출_AF"] - by_channel["매출_채널"]) / by_channel["매출_채널"].replace(0, pd.NA) * 100
).round(1)

col1, col2 = st.columns([2, 1])
with col1:
    chart = (
        alt.Chart(by_channel)
        .mark_bar()
        .encode(
            x=alt.X("채널:N", title=None),
            y=alt.Y("매출_차이(%):Q"),
            color=alt.condition(
                f"abs(datum['매출_차이(%)']) > {threshold}",
                alt.value("#e74c3c"),
                alt.value("#2ecc71"),
            ),
            tooltip=["채널:N", "매출_채널:Q", "매출_AF:Q", "매출_차이(%):Q"],
        )
        .properties(height=320, title="채널별 구매매출 차이(%) — 빨강 = 설명 필요 기준 초과")
    )
    st.altair_chart(chart, width="stretch")

with col2:
    st.markdown("**설명 필요 채널** (|차이| > 기준값)")
    caution = by_channel[by_channel["매출_차이(%)"].abs() > threshold]
    if len(caution):
        for _, row in caution.iterrows():
            direction = "과소보고" if row["매출_차이(%)"] > 0 else "과대보고"
            st.warning(f"**{row['채널']}**: 매출 {row['매출_차이(%)']:+.1f}% ({direction})")
    else:
        st.success("이번 달은 모든 채널이 기준 이내입니다.")

st.dataframe(by_channel, width="stretch", hide_index=True)

st.divider()

# ---------------------------------------------------------------------------
# 캠페인/그룹/소재 단위 상세 (클라이언트에게 근거 제시용)
# ---------------------------------------------------------------------------
st.subheader("괴리 상세 근거 (캠페인·그룹·소재 단위)")
detail = (
    m.dropna(subset=["구매매출_diff_pct"])
    .assign(abs_diff=lambda d: d["구매매출_diff_pct"].abs())
    .sort_values("abs_diff", ascending=False)
    .loc[:, ["날짜", "채널", "캠페인", "그룹", "소재", "구매매출", "af_구매매출", "구매매출_diff_pct"]]
    .head(30)
)
st.dataframe(detail, width="stretch", hide_index=True)

unmatched = m[m["_merge"] != "both"]
if len(unmatched):
    st.warning(
        f"이번 달 조인 실패 행 {len(unmatched)}건 — 채널명 매핑 또는 캠페인/그룹/소재 표기 확인 필요 "
        "(CLAUDE.md의 채널명 매핑 표 참고)"
    )
