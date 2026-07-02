"""무탠다드 Total Report(.xlsb)에서 상시/여성/홈/키즈세일즈 시트의
'1. 매체별 성과' 표를 추출해 하나의 CSV로 합친다.

사용법:
    python extract_musinsa.py

출력:
    musinsa_media_performance.csv (wide format, campaign 컬럼 포함)
"""

import glob
import os

import pandas as pd
from python_calamine import CalamineWorkbook

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAMPAIGN_SHEETS = ["상시세일즈", "여성세일즈", "키즈세일즈", "홈세일즈"]

COLUMNS = [
    "매체", "지출금액", "노출", "링크클릭", "CPM", "CTR", "CPC",
    "구매수_MT_GMV", "CVR_MT_GMV", "CPA_MT_GMV", "AOV_MT_GMV", "매출_MT_GMV", "ROAS_MT_GMV",
    "구매수_MT_GGMV", "매출_MT_GGMV", "ROAS_MT_GGMV",
    "구매수_M_GMV", "매출_M_GMV", "ROAS_M_GMV",
]


def find_xlsb():
    files = glob.glob(os.path.join(BASE_DIR, "*.xlsb"))
    if not files:
        raise FileNotFoundError("*.xlsb 파일을 찾을 수 없습니다.")
    return max(files, key=os.path.getmtime)


def extract_media_table(rows, campaign_name):
    header_rows = [i for i, r in enumerate(rows) if r and r[0] == "매체"]
    if len(header_rows) < 2:
        raise ValueError(f"'{campaign_name}' 시트에서 매체별 성과 표를 찾을 수 없습니다.")
    header_idx = header_rows[1]

    data_rows = []
    for r in rows[header_idx + 1:]:
        if not r or r[0] in ("", None):
            break
        row_vals = list(r[: len(COLUMNS)])
        row_vals += [None] * (len(COLUMNS) - len(row_vals))
        data_rows.append(row_vals)
        if r[0] == "총합계":
            break

    df = pd.DataFrame(data_rows, columns=COLUMNS)
    df.insert(0, "캠페인", campaign_name)
    return df


def main():
    path = find_xlsb()
    wb = CalamineWorkbook.from_path(path)

    frames = []
    for sheet in CAMPAIGN_SHEETS:
        ws = wb.get_sheet_by_name(sheet)
        rows = ws.to_python()
        frames.append(extract_media_table(rows, sheet))

    combined = pd.concat(frames, ignore_index=True)
    combined = combined[combined["매체"] != "총합계"]

    out_path = os.path.join(BASE_DIR, "musinsa_media_performance.csv")
    combined.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(combined)} rows to {out_path}")
    print(combined.head(10).to_string())


if __name__ == "__main__":
    main()
