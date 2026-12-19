# ParkNear — 24-hour ranking simulation

A reproducible experiment comparing ParkNear's multi-factor driveway ranking with a simple nearest-first baseline under identical synthetic hospital-parking demand.

## Problem
Does ranking by more than distance reduce failed parking bookings over a full day, and what trade-off does it create in walking time and price paid?

## Method
- **Supply:** the five City General Hospital hosts and 12 total bays represented in the supplied ParkNear prototype (2, 1, 3, 5 and 1 bays).
- **Demand:** 1,000 independent synthetic 24-hour runs. Hourly request volume follows the prototype's morning/evening demand-peak shape. Each booking request lasts 1–2 hours.
- **Baseline:** select the closest driveway with an unoccupied bay.
- **ParkNear:** select the highest normal-mode prototype score: 40% distance, 30% conservative availability (`pFree − confidence interval`), 20% host rating and 10% capped-price preference.
- **Availability and pricing:** reuse the prototype's availability hazard and ₹20–₹40/hour price-cap formulas. Both strategies receive the same request stream and the same request/driveway-specific availability random draw (common random numbers).
- **Booking mechanics:** a successful request occupies one bay for its duration. If the selected driveway fails its availability draw, that request is counted as failed. The simulation does not retry another driveway.
- **Walk-time proxy:** straight-line driveway-to-gate distance divided by 80 metres/minute, matching the prototype's rough walk-time convention.
- **Price metric:** mean amount paid per successful booking, including the 1–2 hour requested duration.

## Results

| Metric | Nearest-first | ParkNear |
|---|---:|---:|
| Average walk time (successful bookings) | 1.68 min | 1.78 min |
| Failed bookings | 9,268 | 8,499 |
| Failure rate | 18.40% | 16.87% |
| Average price per successful booking | ₹33.63 | ₹33.67 |
| Successful bookings | 41,103 | 41,872 |

Across 50,371 requests, ParkNear records **769 fewer failed bookings** (about 8.3% fewer than the baseline), but average walk time is **0.10 minutes longer** and average price is **₹0.04 higher**. In this experiment, ParkNear trades a small increase in walk time and price for fewer failed bookings. These are simulated results, not measured user outcomes.

`hourly_failures.csv` contains the 24-hour failed-booking totals aggregated across all 1,000 replications. `results.json` contains the full metrics and experiment settings.

## Reproduce

Requires Python 3.10+; no third-party packages are needed.

```bash
python simulation.py
```

The command regenerates `results.json` and `hourly_failures.csv` using seeds 1–1,000.

## Limitations
1. All demand, host inventory, availability outcomes and prices are synthetic; no outside data or field observations are used.
2. The experiment models one hospital and a small fixed supply snapshot, not a city-wide marketplace.
3. The availability probability is a heuristic inherited from the prototype and has not been calibrated against real occupancy data.
4. A strategy commits to its top-ranked candidate. It does not retry or offer a fallback if that candidate is unavailable.
5. Walking time uses straight-line distance and a constant 80 m/minute speed; actual pedestrian routes, crossings, accessibility and individual mobility are not represented.
6. Each request is 1–2 hours and only the selected bay's occupancy is modelled; cancellations, no-shows, traffic, host behaviour, vehicle-specific constraints and emergencies are omitted.
7. Both strategies use the same pricing rule; differences in average price arise only from the hosts selected and their simulated utilisation.
8. The comparison uses normal-mode ranking weights, not the prototype's emergency-mode weights.
9. The outcome is sensitive to the synthetic demand profile, availability heuristic, booking duration and fixed seed range. It should not be presented as proof of real-world impact.
