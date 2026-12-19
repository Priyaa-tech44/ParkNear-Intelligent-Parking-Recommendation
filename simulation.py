"""Reproducible synthetic 24-hour ParkNear ranking experiment (stdlib only)."""
import csv, json, math, random, statistics
from pathlib import Path

REPLICATIONS = 1000
SEED_START = 1
ACUITY = 1.25
# Synthetic City General Hospital host inventory from the ParkNear prototype.
SPOTS = [
    {"host": "Mr. Sharma", "dx": 65, "dy": 55, "slots": 2, "rating": 4.85, "obs": 142, "base": 2000},
    {"host": "Mrs. Khan", "dx": -110, "dy": 105, "slots": 1, "rating": 4.92, "obs": 98, "base": 2000},
    {"host": "R. Verma", "dx": 165, "dy": -160, "slots": 3, "rating": 4.55, "obs": 64, "base": 2000},
    {"host": "Singh Residency", "dx": -270, "dy": -110, "slots": 5, "rating": 4.35, "obs": 210, "base": 2000},
    {"host": "Mr. Gupta (New Host)", "dx": 130, "dy": 95, "slots": 1, "rating": 4.60, "obs": 4, "base": 2000},
]
for spot in SPOTS:
    spot["distance"] = math.hypot(spot["dx"] - 18, spot["dy"] + 18)


def demand_intensity(hour):
    morning = math.exp(-((hour - 10.5) / 2.2) ** 2)
    evening = 0.85 * math.exp(-((hour - 17.5) / 2.0) ** 2)
    return round((0.35 + 1.15 * max(morning, evening)) * ACUITY, 2)


def poisson(lam, rng):
    limit, count, product = math.exp(-lam), 0, 1.0
    while product > limit:
        count += 1
        product *= rng.random()
    return count - 1


def simulate_one_day(seed):
    rng = random.Random(seed)
    requests = []
    for hour in range(24):
        # Synthetic demand calibrated only to the prototype's peak shape.
        hourly_mean = 0.75 + 3.0 * (demand_intensity(hour) / 1.875)
        for _ in range(poisson(hourly_mean, rng)):
            requests.append((hour + rng.random(), rng.randint(1, 2)))
    requests.sort(key=lambda item: item[0])

    results = {
        policy: {"walk": [], "paid": [], "failed": 0, "requests": 0,
                 "hourly_failed": [0] * 24}
        for policy in ("nearest", "parknear")
    }

    # Each policy gets identical demand and request/spot availability draws.
    for policy, metrics in results.items():
        busy_until = {s["host"]: [-1.0] * s["slots"] for s in SPOTS}
        for request_index, (time, duration) in enumerate(requests):
            hour = int(time)
            lam = demand_intensity(hour)
            candidates = []
            for spot_index, spot in enumerate(SPOTS):
                free_slots = sum(end <= time for end in busy_until[spot["host"]])
                if free_slots == 0:
                    continue
                utilisation = 1 - free_slots / spot["slots"]
                hazard = (0.18 * lam * (1 + 1.4 * utilisation)) / max(1, free_slots)
                p_free = max(0.12, min(0.98, math.exp(-hazard)))
                ci_half = min(0.24, 0.45 / math.sqrt(spot["obs"] + 2))
                raw_price = round(spot["base"] * (1 + 0.55 * max(0, lam - 0.8) * (0.5 + utilisation)))
                price_paise = min(4000, max(2000, raw_price))
                availability_draw = random.Random(seed * 1_000_003 + request_index * 97 + spot_index * 7_919).random()
                candidates.append((spot, p_free, ci_half, price_paise, availability_draw))

            metrics["requests"] += 1
            if not candidates:
                metrics["failed"] += 1
                metrics["hourly_failed"][hour] += 1
                continue

            if policy == "nearest":
                candidates.sort(key=lambda x: x[0]["distance"])
            else:
                def parknear_score(candidate):
                    spot, p_free, ci_half, price, _ = candidate
                    return (
                        0.40 * max(0, 1 - spot["distance"] / 500)
                        + 0.30 * max(0.05, p_free - ci_half)
                        + 0.20 * spot["rating"] / 5
                        + 0.10 * (1 - (price - 2000) / 2000)
                    )
                candidates.sort(key=parknear_score, reverse=True)

            spot, p_free, _, price_paise, draw = candidates[0]
            if draw > p_free:
                metrics["failed"] += 1
                metrics["hourly_failed"][hour] += 1
                continue

            slot_index = next(i for i, end in enumerate(busy_until[spot["host"]]) if end <= time)
            busy_until[spot["host"]][slot_index] = time + duration
            metrics["walk"].append(spot["distance"] / 80.0)
            metrics["paid"].append(price_paise / 100 * duration)

    return results, len(requests)


def run_experiment(replications=REPLICATIONS):
    combined = {
        policy: {"walk": [], "paid": [], "failed": 0, "requests": 0,
                 "successes": 0, "hourly_failed": [0] * 24}
        for policy in ("nearest", "parknear")
    }
    total_requests = 0
    for seed in range(SEED_START, SEED_START + replications):
        daily, request_count = simulate_one_day(seed)
        total_requests += request_count
        for policy, metric in daily.items():
            target = combined[policy]
            target["walk"].extend(metric["walk"])
            target["paid"].extend(metric["paid"])
            target["failed"] += metric["failed"]
            target["requests"] += metric["requests"]
            target["successes"] += len(metric["walk"])
            target["hourly_failed"] = [a + b for a, b in zip(target["hourly_failed"], metric["hourly_failed"])]

    output = {"replications": replications, "total_requests": total_requests}
    for policy, metric in combined.items():
        output[policy] = {
            "average_walk_minutes": round(statistics.mean(metric["walk"]), 2),
            "average_price_per_successful_booking_inr": round(statistics.mean(metric["paid"]), 2),
            "failed_bookings": metric["failed"],
            "requests": metric["requests"],
            "successes": metric["successes"],
            "failure_rate_pct": round(100 * metric["failed"] / metric["requests"], 2),
            "hourly_failed_bookings_across_replications": metric["hourly_failed"],
        }
    return output


if __name__ == "__main__":
    output = run_experiment()
    folder = Path(__file__).resolve().parent
    (folder / "results.json").write_text(json.dumps(output, indent=2) + "\n")
    with (folder / "hourly_failures.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["hour", "nearest_first_failed_bookings_1000_runs", "parknear_failed_bookings_1000_runs"])
        for hour in range(24):
            writer.writerow([
                f"{hour:02d}:00",
                output["nearest"]["hourly_failed_bookings_across_replications"][hour],
                output["parknear"]["hourly_failed_bookings_across_replications"][hour],
            ])
    print(json.dumps(output, indent=2))
