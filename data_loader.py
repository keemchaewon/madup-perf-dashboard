"""채널/앱스플라이어 데이터 로딩 + 조인 공용 로직.

streamlit_app.py 와 pages/ 아래 페이지들이 공유해서 쓴다.
컬럼 스키마·채널명 매핑·조인 규칙은 CLAUDE.md 의 "Performance marketing data pipeline" 섹션을 따른다.
"""

import glob
import os

import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHANNEL_DIR = os.path.join(BASE_DIR, "data", "channel")
APPSFLYER_DIR = os.path.join(BASE_DIR, "data", "appsflyer")
JOIN_KEYS = ["날짜", "캠페인", "그룹", "소재"]
MEDIA_SOURCE_MAP = {
    "googleadwords_int": "구글",
    "Facebook Ads": "메타",
    "naver_search": "네이버",
}


def files_signature(directory: str, pattern: str) -> tuple:
    files = sorted(glob.glob(os.path.join(directory, pattern)))
    return tuple((f, os.path.getmtime(f)) for f in files)


def load_raw(channel_sig: tuple, af_sig: tuple):
    channel_files = [f for f, _ in channel_sig]
    af_files = [f for f, _ in af_sig]

    channel_df = pd.concat((pd.read_csv(f) for f in channel_files), ignore_index=True)
    channel_df = channel_df.rename(columns={"일": "날짜"})
    channel_df["날짜"] = pd.to_datetime(channel_df["날짜"])

    af_df = pd.concat((pd.read_csv(f) for f in af_files), ignore_index=True)
    af_df = af_df.rename(columns={"일": "날짜"})
    af_df["날짜"] = pd.to_datetime(af_df["날짜"])
    af_df["채널"] = af_df["미디어소스"].map(MEDIA_SOURCE_MAP).fillna(af_df["미디어소스"])

    return channel_df, af_df


def build_merged(channel_df: pd.DataFrame, af_df: pd.DataFrame) -> pd.DataFrame:
    right = af_df[JOIN_KEYS + ["클릭", "회원가입", "구매", "구매매출"]].rename(
        columns={"클릭": "af_클릭", "회원가입": "af_회원가입", "구매": "af_구매", "구매매출": "af_구매매출"}
    )
    merged = channel_df.merge(right, on=JOIN_KEYS, how="outer", indicator=True)
    for m in ["클릭", "회원가입", "구매", "구매매출"]:
        merged[f"{m}_diff_pct"] = (
            (merged[f"af_{m}"] - merged[m]) / merged[m].replace(0, pd.NA) * 100
        )
    return merged


def load_all():
    """(channel_df, af_df, merged_df) 를 반환. 파일 목록/수정시각이 바뀌지 않으면 캐시된 결과."""
    channel_sig = files_signature(CHANNEL_DIR, "*_channel.csv")
    af_sig = files_signature(APPSFLYER_DIR, "*_appsflyer.csv")
    if not channel_sig or not af_sig:
        return None, None, None
    channel_df, af_df = load_raw(channel_sig, af_sig)
    merged = build_merged(channel_df, af_df)
    return channel_df, af_df, merged
