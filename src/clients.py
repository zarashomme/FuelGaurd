"""Client profiles and their weekly profit model.

CLIENTS     the four phase-1 screening profiles (placeholder cost levels).
TRUCKERS    the focus client and its surcharge benchmark, calibrated on published data
            (see TRUCKER_SOURCES). Phase 2 (study.py) uses these.

Weekly profit = revenue - non-fuel costs - gallons x pump price  (+ hedge payouts - premiums)

Revenue responds to fuel prices in three ways:
  surcharge   DOE-style fuel surcharge: (index price 2 weeks ago - $1.25) / 6 mpg per loaded mile
              (OPIS: surcharges lag pump prices by 1-2 weeks).
  spot catch-up  a share of a fuel rise reaches spot rates after 4 weeks (proposal: 3-4 weeks).
  none        gig platforms pay per trip; fuel is the driver's problem.
"""

CLIENTS = {
    "oo_surcharge": dict(
        label="Owner-operator, with fuel surcharge",
        short="Trucker + surcharge",
        fuel="diesel", index="diesel_us", gal_wk=400,
        miles_wk=2600, loaded_share=0.80,
        revenue_mode="surcharge", linehaul_per_mile=1.58,   # rate before surcharge
        nonfuel_wk=2470,                                     # ~$0.95/mi ex-driver pay (ATRI-style)
        pumps={"National avg": "diesel_us", "California": "diesel_ca", "Gulf Coast": "diesel_gulf",
               "East Coast": "diesel_east"},
    ),
    "oo_nosurcharge": dict(
        label="Owner-operator, no surcharge",
        short="Trucker, no surcharge",
        fuel="diesel", index="diesel_us", gal_wk=400,
        miles_wk=2600, revenue_mode="spot", allin_per_mile=1.97,
        catchup_share=0.40, catchup_lag=4, catchup_ref=3.70,
        nonfuel_wk=2470,
        pumps={"National avg": "diesel_us", "California": "diesel_ca", "Gulf Coast": "diesel_gulf",
               "East Coast": "diesel_east"},
    ),
    "gig_full": dict(
        label="Full-time gig driver (gasoline)",
        short="Full-time gig",
        fuel="gas", index="gas_tx", gal_wk=40,
        revenue_mode="none", gross_wk=1150, nonfuel_wk=300,
        pumps={"Texas": "gas_tx", "California": "gas_ca", "New York": "gas_ny", "Florida": "gas_fl"},
    ),
    "gig_part": dict(
        label="Part-time gig driver (hybrid)",
        short="Part-time hybrid",
        fuel="gas", index="gas_tx", gal_wk=9,
        revenue_mode="none", gross_wk=420, nonfuel_wk=110,
        pumps={"Texas": "gas_tx", "California": "gas_ca", "New York": "gas_ny", "Florida": "gas_fl"},
    ),
}


def weekly_profit(c, df, pump):
    """Unhedged weekly profit series for client c, buying fuel at retail series `pump`."""
    P = df[pump]
    idx = df[c["index"]]
    fuel = c["gal_wk"] * P
    if c["revenue_mode"] == "surcharge":
        loaded = c["miles_wk"] * c["loaded_share"]
        lag = 2 + c.get("pay_delay_wk", 0)          # index lag + invoice payment terms
        fsc = loaded * (idx.shift(lag) - 1.25).clip(lower=0) / 6.0
        rev = c["miles_wk"] * c["linehaul_per_mile"] + fsc
    elif c["revenue_mode"] == "spot":
        lag = c["catchup_lag"] + c.get("pay_delay_wk", 0)
        catch = c["catchup_share"] * (idx.shift(lag) - c["catchup_ref"]) * c["gal_wk"]
        rev = c["miles_wk"] * c["allin_per_mile"] + catch
    else:
        rev = c["gross_wk"] + 0 * P
    return (rev - c["nonfuel_wk"] - fuel).rename("profit"), fuel.rename("fuel")


# ---------------------------------------------------------------- phase 2: the focus client
# One owner-operator, calibrated so every level comes from a published figure.
MILES_WK = 2000            # OOIDA: owner-operators average ~101,000-109,000 miles a year
MPG = 6.5                  # UMTRI median heavy-duty fleet fuel economy
GAL_WK = round(MILES_WK / MPG)                 # 308 gal/week, ~16,000 gal/year
NONFUEL_PER_MILE = 0.826   # ATRI 2025: $1.854 non-fuel cost/mile less $1.028 driver wages+benefits
TAKEHOME_2025_WK = 64524 / 52                  # ATBS: average owner-operator net income 2025
P_2025 = 3.66              # EIA 2025 average on-highway diesel ($/gal), the calibration year
LOADED_SHARE = 0.80        # OOIDA 2024 member survey: ~20% of miles are deadhead
# all-in spot rate that reproduces 2025 take-home; ~= DAT 2025 van spot ($2.03-2.05/mile)
ALLIN_PER_MILE = (TAKEHOME_2025_WK + NONFUEL_PER_MILE * MILES_WK + GAL_WK * P_2025) / MILES_WK
# surcharge benchmark: linehaul rate that gives the same 2025 take-home once the DOE surcharge is added
FSC_2025 = MILES_WK * LOADED_SHARE * (P_2025 - 1.25) / 6.0
LINEHAUL_PER_MILE = ALLIN_PER_MILE - FSC_2025 / MILES_WK

TRUCKER_SOURCES = {
    "miles": "OOIDA Foundation fact sheet / Land Line: ~101-109k miles per year",
    "mpg": "UMTRI SWT-2016-12: median heavy-duty fleet fuel economy 6.5 mpg",
    "costs": "ATRI Operational Costs of Trucking, 2026 update: 2025 non-fuel $1.854/mi, driver wages $0.818 + benefits $0.210",
    "income": "ATBS: average owner-operator net income $64,524 (2025)",
    "rate": "DAT: van spot rate $2.03-2.05/mile in mid-2025",
    "deadhead": "OOIDA 2024 member survey: ~20% deadhead miles",
    "catchup": "AP/DAT: spot rates take 3-4 weeks to catch up with pump prices; share passed through is an assumption (tested 0-60%)",
    "surcharge": "DOE-style surcharge: (index - $1.25) / 6 mpg per loaded mile, reset weekly on a 2-week lag (OPIS: 1-2 weeks)",
}


def trucker(surcharge=False, gal_wk=GAL_WK, catchup_share=0.40, pay_delay_wk=0, pump_2025=P_2025):
    """The focus client. Without a surcharge, 40% of a fuel rise reaches spot rates after 4 weeks.

    pump_2025: the 2025 average price at the trucker's own pump. Rates are calibrated so every
    trucker, wherever they fill up, takes home the same ATBS average in 2025.
    """
    miles = gal_wk * MPG
    extra = gal_wk * (pump_2025 - P_2025) / miles      # rate premium that offsets a dearer pump
    base = dict(fuel="diesel", index="diesel_us", gal_wk=gal_wk, miles_wk=miles,
                nonfuel_wk=NONFUEL_PER_MILE * miles, pay_delay_wk=pay_delay_wk,
                pumps={"National average": "diesel_us", "California": "diesel_ca",
                       "Gulf Coast": "diesel_gulf", "East Coast": "diesel_east"})
    if surcharge:
        return dict(base, label="Owner-operator with a fuel surcharge", short="With surcharge",
                    revenue_mode="surcharge", loaded_share=LOADED_SHARE, linehaul_per_mile=LINEHAUL_PER_MILE + extra)
    return dict(base, label="Owner-operator without a fuel surcharge", short="No surcharge",
                revenue_mode="spot", allin_per_mile=ALLIN_PER_MILE + extra, catchup_share=catchup_share,
                catchup_lag=4, catchup_ref=P_2025)


TRUCKERS = {"trucker": trucker(), "trucker_surcharge": trucker(surcharge=True)}
