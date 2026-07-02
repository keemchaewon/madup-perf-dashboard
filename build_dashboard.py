"""
채널 리포팅 데이터 vs 앱스플라이어(실제 전환) 데이터를 비교하는 대시보드 생성기.

사용법:
    python build_dashboard.py

동작:
    - 이 스크립트가 있는 폴더에서 "*_channel.csv", "*_appsflyer.csv" 패턴의 파일을
      모두 찾아 날짜별로 합친다 (파일이 늘어나도 재실행만 하면 전부 반영됨).
    - 날짜/캠페인/그룹/소재 기준으로 두 데이터를 조인한다.
    - 채널(매체) 리포팅 지표와 앱스플라이어 실전환 지표의 차이(%)를 계산한다.
    - dashboard.html 하나로 결과를 출력한다 (더블클릭으로 브라우저에서 확인).
"""

import glob
import os

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHANNEL_DIR = os.path.join(BASE_DIR, "data", "channel")
APPSFLYER_DIR = os.path.join(BASE_DIR, "data", "appsflyer")

JOIN_KEYS = ["날짜", "캠페인", "그룹", "소재"]

# 앱스플라이어의 "미디어소스" 값 -> 채널데이터의 "채널" 값 매핑
MEDIA_SOURCE_MAP = {
    "googleadwords_int": "구글",
    "Facebook Ads": "메타",
    "naver_search": "네이버",
}


def load_channel_data():
    files = sorted(glob.glob(os.path.join(CHANNEL_DIR, "*_channel.csv")))
    if not files:
        raise FileNotFoundError("*_channel.csv 파일을 찾을 수 없습니다.")
    df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    df = df.rename(columns={"일": "날짜"})
    return df


def load_appsflyer_data():
    files = sorted(glob.glob(os.path.join(APPSFLYER_DIR, "*_appsflyer.csv")))
    if not files:
        raise FileNotFoundError("*_appsflyer.csv 파일을 찾을 수 없습니다.")
    df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    df = df.rename(columns={"일": "날짜"})
    df["채널"] = df["미디어소스"].map(MEDIA_SOURCE_MAP).fillna(df["미디어소스"])
    return df


def build_merged(channel_df, af_df):
    left = channel_df.copy()
    right = af_df[JOIN_KEYS + ["클릭", "회원가입", "구매", "구매매출"]].copy()
    right = right.rename(columns={
        "클릭": "af_클릭",
        "회원가입": "af_회원가입",
        "구매": "af_구매",
        "구매매출": "af_구매매출",
    })
    merged = left.merge(right, on=JOIN_KEYS, how="outer", indicator=True)

    for metric in ["클릭", "회원가입", "구매", "구매매출"]:
        merged[f"{metric}_diff_pct"] = (
            (merged[f"af_{metric}"] - merged[metric]) / merged[metric].replace(0, pd.NA)
        ) * 100

    return merged


def make_dashboard(channel_df, af_df, merged):
    daily = channel_df.groupby("날짜", as_index=False).agg(
        노출=("노출", "sum"), 클릭=("클릭", "sum"), 비용=("비용", "sum"),
        회원가입=("회원가입", "sum"), 구매=("구매", "sum"), 구매매출=("구매매출", "sum"),
    )
    daily_af = af_df.groupby("날짜", as_index=False).agg(
        af_클릭=("클릭", "sum"), af_회원가입=("회원가입", "sum"),
        af_구매=("구매", "sum"), af_구매매출=("구매매출", "sum"),
    )
    daily = daily.merge(daily_af, on="날짜", how="outer").sort_values("날짜")

    by_channel = channel_df.groupby("채널", as_index=False).agg(
        노출=("노출", "sum"), 클릭=("클릭", "sum"), 비용=("비용", "sum"),
        구매=("구매", "sum"), 구매매출=("구매매출", "sum"),
    )
    by_channel_af = af_df.groupby("채널", as_index=False).agg(af_구매=("구매", "sum"))
    by_channel = by_channel.merge(by_channel_af, on="채널", how="left")
    by_channel["ROAS"] = (by_channel["구매매출"] / by_channel["비용"]).round(2)
    by_channel["구매_diff_pct"] = (
        (by_channel["af_구매"] - by_channel["구매"]) / by_channel["구매"] * 100
    ).round(1)

    top_diff = (
        merged.dropna(subset=["구매매출_diff_pct"])
        .reindex(merged["구매매출_diff_pct"].abs().sort_values(ascending=False).index)
        .loc[:, JOIN_KEYS + ["채널", "구매매출", "af_구매매출", "구매매출_diff_pct"]]
        .head(15)
    )

    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=[
            "일별 비용 vs 구매매출 (채널 리포팅)",
            "일별 구매 건수: 채널 리포팅 vs 앱스플라이어(실전환)",
            "채널별 비용 / 구매매출",
            "채널별 ROAS",
            "채널별 구매 건수 차이 (%)",
            "소재별 구매매출 상위 10",
        ],
        specs=[[{}, {}], [{}, {}], [{}, {"type": "table"}]],
        row_heights=[0.32, 0.32, 0.36],
    )

    fig.add_trace(go.Bar(x=daily["날짜"], y=daily["비용"], name="비용"), row=1, col=1)
    fig.add_trace(go.Scatter(x=daily["날짜"], y=daily["구매매출"], name="구매매출", mode="lines+markers", yaxis="y2"), row=1, col=1)

    fig.add_trace(go.Scatter(x=daily["날짜"], y=daily["구매"], name="구매(채널)", mode="lines+markers"), row=1, col=2)
    fig.add_trace(go.Scatter(x=daily["날짜"], y=daily["af_구매"], name="구매(AF실전환)", mode="lines+markers"), row=1, col=2)

    fig.add_trace(go.Bar(x=by_channel["채널"], y=by_channel["비용"], name="비용(채널)"), row=2, col=1)
    fig.add_trace(go.Bar(x=by_channel["채널"], y=by_channel["구매매출"], name="구매매출(채널)"), row=2, col=1)

    fig.add_trace(go.Bar(x=by_channel["채널"], y=by_channel["ROAS"], name="ROAS", showlegend=False), row=2, col=2)

    fig.add_trace(go.Bar(x=by_channel["채널"], y=by_channel["구매_diff_pct"], name="구매건수 차이%", showlegend=False), row=3, col=1)

    top_creative = channel_df.groupby("소재", as_index=False)["구매매출"].sum().sort_values("구매매출", ascending=False).head(10)
    fig.add_trace(
        go.Table(
            header=dict(values=["소재", "구매매출"]),
            cells=dict(values=[top_creative["소재"], top_creative["구매매출"]]),
        ),
        row=3, col=2,
    )

    fig.update_layout(
        height=1100, width=1300,
        title_text="채널 리포팅 vs 앱스플라이어 실전환 대시보드",
        barmode="group",
        showlegend=True,
    )

    diff_table_html = top_diff.to_html(index=False, border=0, justify="left")

    html_path = os.path.join(BASE_DIR, "dashboard.html")
    fig_html = fig.to_html(include_plotlyjs="cdn", full_html=False)

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html>
<html><head><meta charset="utf-8"><title>채널 vs 앱스플라이어 대시보드</title>
<style>
body {{ font-family: -apple-system, "Malgun Gothic", sans-serif; margin: 24px; background:#0f1115; color:#e6e6e6; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ padding: 6px 10px; border-bottom: 1px solid #333; text-align: right; }}
th {{ text-align: right; color:#9aa0a6; }}
h2 {{ margin-top: 40px; }}
.note {{ color:#9aa0a6; font-size: 13px; }}
</style>
</head><body>
<h1>채널 리포팅 vs 앱스플라이어 실전환 비교</h1>
<p class="note">데이터 폴더 내 *_channel.csv / *_appsflyer.csv 전체를 합산한 결과입니다. 스크립트를 재실행하면 새 파일이 자동 반영됩니다.</p>
{fig_html}
<h2>구매매출 차이(%) 상위 15건 (날짜·캠페인·그룹·소재 기준)</h2>
{diff_table_html}
</body></html>""")

    return html_path


def main():
    channel_df = load_channel_data()
    af_df = load_appsflyer_data()
    merged = build_merged(channel_df, af_df)
    path = make_dashboard(channel_df, af_df, merged)
    print(f"Dashboard written to: {path}")
    print(f"Rows - channel: {len(channel_df)}, appsflyer: {len(af_df)}, merged: {len(merged)}")
    unmatched = merged[merged["_merge"] != "both"]
    if len(unmatched):
        print(f"WARNING: {len(unmatched)} rows did not match on both sides (check join keys / channel names).")


if __name__ == "__main__":
    main()
