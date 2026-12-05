"""Client profiles and their weekly profit model.

All numbers are explicit, documented placeholders, to be recalibrated against ATRI and
gig-driver survey data. They only set the profit level; the hedge results depend mainly
on gallons, pass-through and lag, which are drawn from the proposal's sources.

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
        fsc = loaded * (idx.shift(2) - 1.25).clip(lower=0) / 6.0
        rev = c["miles_wk"] * c["linehaul_per_mile"] + fsc
    elif c["revenue_mode"] == "spot":
        catch = c["catchup_share"] * (idx.shift(c["catchup_lag"]) - c["catchup_ref"]) * c["gal_wk"]
        rev = c["miles_wk"] * c["allin_per_mile"] + catch
    else:
        rev = c["gross_wk"] + 0 * P
    return (rev - c["nonfuel_wk"] - fuel).rename("profit"), fuel.rename("fuel")
