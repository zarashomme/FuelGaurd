"""Load EIA price series into one weekly (Monday) table.

Retail series are EIA weekly retail prices (Monday survey). Wholesale series are
daily NY Harbor / Gulf Coast spot prices, sampled on the last trading day on or
before each Monday. They stand in for front-month NYMEX futures, which EIA
stopped publishing in April 2024.
"""
import os
import pandas as pd

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")

RETAIL = {
    "diesel_us": "EMD_EPD2D_PTE_NUS_DPGw",
    "diesel_ca": "EMD_EPD2D_PTE_SCA_DPGw",
    "diesel_gulf": "EMD_EPD2D_PTE_R30_DPGw",
    "diesel_east": "EMD_EPD2D_PTE_R10_DPGw",
    "gas_us": "EMM_EPMR_PTE_NUS_DPGw",
    "gas_ca": "EMM_EPMR_PTE_SCA_DPGw",
    "gas_tx": "EMM_EPMR_PTE_STX_DPGw",
    "gas_ny": "EMM_EPMR_PTE_SNY_DPGw",
    "gas_fl": "EMM_EPMR_PTE_SFL_DPGw",
}
WHOLESALE = {
    "ulsd_nyh": "EER_EPD2DXL0_PF4_Y35NY_DPGd",
    "gasoline_nyh": "EER_EPMRU_PF4_Y35NY_DPGd",
}


def _read(code):
    x = pd.read_excel(os.path.join(RAW, code + ".xls"), sheet_name="Data 1", skiprows=2)
    x.columns = ["date", "v"]
    x = x.dropna()
    return x.set_index(pd.to_datetime(x.date)).v.astype(float)


def weekly(start="2005-01-01"):
    r = pd.DataFrame({k: _read(v) for k, v in RETAIL.items()})
    r = r[r.index >= start]
    # Align all retail series on the national diesel Monday grid
    r = r.reindex(r["diesel_us"].dropna().index).ffill(limit=1)
    w = pd.DataFrame({k: _read(v) for k, v in WHOLESALE.items()}).sort_index().ffill()
    w = w.reindex(r.index, method="ffill")
    return pd.concat([r, w], axis=1)


def daily_wholesale():
    return pd.DataFrame({k: _read(v) for k, v in WHOLESALE.items()}).sort_index().ffill()


if __name__ == "__main__":
    df = weekly()
    print(df.tail())
    print(df.describe().T[["count", "min", "max"]])
