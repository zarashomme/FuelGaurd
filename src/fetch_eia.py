"""Download EIA price history (weekly retail by state/region, daily futures) as tidy CSVs."""
import urllib.request, io, os, sys
import pandas as pd
SERIES = {
    # weekly retail, $/gal
    "diesel_us":  ("EMD_EPD2D_PTE_NUS_DPG", "W"),
    "diesel_ca":  ("EMD_EPD2D_PTE_SCA_DPG", "W"),
    "diesel_gulf":("EMD_EPD2D_PTE_R30_DPG", "W"),
    "diesel_rocky":("EMD_EPD2D_PTE_R40_DPG", "W"),
    "diesel_midwest":("EMD_EPD2D_PTE_R20_DPG", "W"),
    "diesel_east":("EMD_EPD2D_PTE_R10_DPG", "W"),
    "diesel_westexca":("EMD_EPD2D_PTE_R5XCA_DPG", "W"),
    "gas_us":     ("EMM_EPMR_PTE_NUS_DPG", "W"),
    "gas_ca":     ("EMM_EPMR_PTE_SCA_DPG", "W"),
    "gas_tx":     ("EMM_EPMR_PTE_STX_DPG", "W"),
    "gas_ny":     ("EMM_EPMR_PTE_SNY_DPG", "W"),
    "gas_fl":     ("EMM_EPMR_PTE_SFL_DPG", "W"),
    # daily NYMEX front-month futures, $/gal
    "fut_ulsd":   ("EER_EPD2F_PE1_Y35NY_DPG", "D"),
    "fut_rbob":   ("EER_EPMRR_PE1_Y35NY_DPG", "D"),
    # daily NY Harbor spot, $/gal (data.py's wholesale series)
    "spot_ulsd_nyh": ("EER_EPD2DXL0_PF4_Y35NY_DPG", "D"),
    "spot_gasoline_nyh": ("EER_EPMRU_PF4_Y35NY_DPG", "D"),
}
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
os.makedirs(os.path.join(RAW, "eia"), exist_ok=True)
for name, (sid, f) in SERIES.items():
    url = f"https://www.eia.gov/dnav/pet/hist_xls/{sid}{f.lower()}.xls"
    raw = urllib.request.urlopen(url, timeout=60).read()
    open(os.path.join(RAW, f"{sid}{f.lower()}.xls"), "wb").write(raw)   # the files data.py reads
    df = pd.read_excel(io.BytesIO(raw), sheet_name="Data 1", skiprows=2)
    df = df.iloc[:, :2]; df.columns = ["date", "price"]
    df = df.dropna(); df["date"] = pd.to_datetime(df["date"])
    df.to_csv(os.path.join(RAW, "eia", f"{name}.csv"), index=False)
    print(f"{name:16s} {len(df):6d} rows  {df.date.min().date()} -> {df.date.max().date()}  last ${df.price.iloc[-1]:.3f}")
