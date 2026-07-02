"""채널 리포팅 vs 앱스플라이어 실전환 Streamlit 대시보드.

실행:
    streamlit run streamlit_app.py

데이터:
    이 파일과 같은 폴더의 *_channel.csv, *_appsflyer.csv 를 전부 읽어 합산한다.
    (새 날짜 파일이 추가되면 새로고침만 하면 자동으로 반영됨 - 캐시는 파일 목록/수정시각 기준으로 무효화)
"""

import altair as alt
import pandas as pd

import streamlit as st
from data_loader import JOIN_KEYS, files_signature, load_raw, build_merged, CHANNEL_DIR, APPSFLYER_DIR

st.set_page_config(
    page_title="푸린이네 성과 대시보드",
    page_icon="🍮",
    layout="wide",
)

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
    div[data-baseweb="tab-list"] button { border-radius: 12px 12px 0 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

@st.cache_data
def load_data(channel_sig: tuple, af_sig: tuple):
    channel_df, af_df = load_raw(channel_sig, af_sig)
    merged = build_merged(channel_df, af_df)
    return channel_df, af_df, merged


channel_sig = files_signature(CHANNEL_DIR, "*_channel.csv")
af_sig = files_signature(APPSFLYER_DIR, "*_appsflyer.csv")

if not channel_sig or not af_sig:
    st.error("data/channel/*_channel.csv 또는 data/appsflyer/*_appsflyer.csv 파일을 찾을 수 없습니다.")
    st.stop()

channel_df, af_df, merged = load_data(channel_sig, af_sig)

# ---------------------------------------------------------------------------
# 사이드바 필터
# ---------------------------------------------------------------------------
st.sidebar.header(":material/filter_alt: 필터")

min_date, max_date = channel_df["날짜"].min().date(), channel_df["날짜"].max().date()
date_range = st.sidebar.date_input(
    "기간", value=(min_date, max_date), min_value=min_date, max_value=max_date
)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

channels = sorted(channel_df["채널"].unique())
selected_channels = st.sidebar.multiselect("채널", channels, default=channels)

campaigns = sorted(
    channel_df.loc[channel_df["채널"].isin(selected_channels), "캠페인"].unique()
)
selected_campaigns = st.sidebar.multiselect("캠페인", campaigns, default=campaigns)

mask = (
    (channel_df["날짜"].dt.date >= start_date)
    & (channel_df["날짜"].dt.date <= end_date)
    & (channel_df["채널"].isin(selected_channels))
    & (channel_df["캠페인"].isin(selected_campaigns))
)
f_channel = channel_df[mask]

af_mask = (
    (af_df["날짜"].dt.date >= start_date)
    & (af_df["날짜"].dt.date <= end_date)
    & (af_df["채널"].isin(selected_channels))
    & (af_df["캠페인"].isin(selected_campaigns))
)
f_af = af_df[af_mask]

merged_mask = (
    (merged["날짜"].dt.date >= start_date)
    & (merged["날짜"].dt.date <= end_date)
    & (merged["채널"].isin(selected_channels))
    & (merged["캠페인"].isin(selected_campaigns))
)
f_merged = merged[merged_mask]

# ---------------------------------------------------------------------------
# 헤더 + KPI
# ---------------------------------------------------------------------------
st.title("🍮 푸린이네 성과 대시보드")
st.caption("매체가 보고하는 성과(채널 데이터)와 앱스플라이어가 집계한 실제 전환을 푸린처럼 폭신하게 비교해봐요 🐾")

total_cost = f_channel["비용"].sum()
total_revenue = f_channel["구매매출"].sum()
total_purchase = f_channel["구매"].sum()
af_purchase = f_af["구매"].sum()
roas = total_revenue / total_cost if total_cost else 0
purchase_diff_pct = (af_purchase - total_purchase) / total_purchase * 100 if total_purchase else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("총 비용", f"{total_cost:,.0f}원")
c2.metric("총 구매매출 (채널)", f"{total_revenue:,.0f}원")
c3.metric("ROAS", f"{roas:.2f}")
c4.metric("구매 건수 (채널)", f"{total_purchase:,.0f}")
c5.metric("구매 건수 차이 (AF-채널)", f"{af_purchase - total_purchase:+,.0f}건", f"{purchase_diff_pct:+.1f}%")

st.divider()

# ---------------------------------------------------------------------------
# 탭
# ---------------------------------------------------------------------------
tab_overview, tab_compare, tab_creative, tab_raw = st.tabs(
    [":material/query_stats: 개요", ":material/compare_arrows: 채널 vs 실전환", ":material/palette: 소재 분석", ":material/table: 원본 데이터"]
)

with tab_overview:
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("일별 비용 & 구매매출")
        daily = f_channel.groupby("날짜", as_index=False).agg(비용=("비용", "sum"), 구매매출=("구매매출", "sum"))
        daily_long = daily.melt("날짜", var_name="지표", value_name="값")
        chart = (
            alt.Chart(daily_long)
            .mark_line(point=True)
            .encode(
                x="날짜:T",
                y=alt.Y("값:Q", title=None),
                color="지표:N",
                tooltip=["날짜:T", "지표:N", "값:Q"],
            )
            .properties(height=320)
        )
        st.altair_chart(chart, width="stretch")

    with col2:
        st.subheader("채널별 비용 / 구매매출")
        by_channel = f_channel.groupby("채널", as_index=False).agg(비용=("비용", "sum"), 구매매출=("구매매출", "sum"))
        by_channel_long = by_channel.melt("채널", var_name="지표", value_name="값")
        chart2 = (
            alt.Chart(by_channel_long)
            .mark_bar()
            .encode(
                x=alt.X("채널:N", title=None),
                y=alt.Y("값:Q", title=None),
                color="지표:N",
                xOffset="지표:N",
                tooltip=["채널:N", "지표:N", "값:Q"],
            )
            .properties(height=320)
        )
        st.altair_chart(chart2, width="stretch")

    st.subheader("캠페인별 성과")
    by_campaign = (
        f_channel.groupby(["채널", "캠페인"], as_index=False)
        .agg(노출=("노출", "sum"), 클릭=("클릭", "sum"), 비용=("비용", "sum"), 구매=("구매", "sum"), 구매매출=("구매매출", "sum"))
    )
    by_campaign["CTR"] = (by_campaign["클릭"] / by_campaign["노출"] * 100).round(2)
    by_campaign["ROAS"] = (by_campaign["구매매출"] / by_campaign["비용"]).round(2)
    st.dataframe(by_campaign, width="stretch", hide_index=True)

with tab_compare:
    st.subheader("일별 구매 건수: 채널 리포팅 vs 앱스플라이어 실전환")
    daily_cmp = f_merged.groupby("날짜", as_index=False).agg(
        구매_채널=("구매", "sum"), 구매_AF=("af_구매", "sum")
    ).rename(columns={"구매_채널": "구매(채널)", "구매_AF": "구매(AF 실전환)"})
    daily_cmp_long = daily_cmp.melt("날짜", var_name="구분", value_name="건수")
    chart3 = (
        alt.Chart(daily_cmp_long)
        .mark_line(point=True)
        .encode(x="날짜:T", y="건수:Q", color="구분:N", tooltip=["날짜:T", "구분:N", "건수:Q"])
        .properties(height=320)
    )
    st.altair_chart(chart3, width="stretch")

    st.subheader("채널별 구매 건수 차이 (%)")
    by_channel_cmp = f_merged.groupby("채널", as_index=False).agg(구매=("구매", "sum"), af_구매=("af_구매", "sum"))
    by_channel_cmp["차이(%)"] = ((by_channel_cmp["af_구매"] - by_channel_cmp["구매"]) / by_channel_cmp["구매"] * 100).round(1)
    chart4 = (
        alt.Chart(by_channel_cmp)
        .mark_bar()
        .encode(
            x=alt.X("채널:N", title=None),
            y=alt.Y("차이(%):Q"),
            color=alt.condition(alt.datum["차이(%)"] > 0, alt.value("#2ecc71"), alt.value("#e74c3c")),
            tooltip=["채널:N", "구매:Q", "af_구매:Q", "차이(%):Q"],
        )
        .properties(height=280)
    )
    st.altair_chart(chart4, width="stretch")

    st.subheader("구매매출 차이 상위 (날짜·캠페인·그룹·소재 기준)")
    diff_table = (
        f_merged.dropna(subset=["구매매출_diff_pct"])
        .assign(abs_diff=lambda d: d["구매매출_diff_pct"].abs())
        .sort_values("abs_diff", ascending=False)
        .loc[:, JOIN_KEYS + ["채널", "구매매출", "af_구매매출", "구매매출_diff_pct"]]
        .head(20)
    )
    st.dataframe(diff_table, width="stretch", hide_index=True)

    unmatched = f_merged[f_merged["_merge"] != "both"]
    if len(unmatched):
        st.warning(f"조인이 안 된 행 {len(unmatched)}건 있음 (채널명 매핑 또는 캠페인/그룹/소재 값 확인 필요)")

with tab_creative:
    st.subheader("소재별 구매매출 Top 15")
    by_creative = f_channel.groupby("소재", as_index=False).agg(
        노출=("노출", "sum"), 클릭=("클릭", "sum"), 비용=("비용", "sum"), 구매=("구매", "sum"), 구매매출=("구매매출", "sum")
    ).sort_values("구매매출", ascending=False).head(15)
    chart5 = (
        alt.Chart(by_creative)
        .mark_bar()
        .encode(x=alt.X("구매매출:Q"), y=alt.Y("소재:N", sort="-x"), tooltip=list(by_creative.columns))
        .properties(height=420)
    )
    st.altair_chart(chart5, width="stretch")

    st.subheader("그룹(타겟)별 성과")
    by_group = f_channel.groupby("그룹", as_index=False).agg(비용=("비용", "sum"), 구매매출=("구매매출", "sum"), 구매=("구매", "sum"))
    by_group["ROAS"] = (by_group["구매매출"] / by_group["비용"]).round(2)
    st.dataframe(by_group, width="stretch", hide_index=True)

with tab_raw:
    st.subheader("채널 데이터")
    st.dataframe(f_channel, width="stretch", hide_index=True)
    st.subheader("앱스플라이어 데이터")
    st.dataframe(f_af, width="stretch", hide_index=True)
