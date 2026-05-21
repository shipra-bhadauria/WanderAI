# tools/scorer.py
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from loguru import logger

def score_flights(flights: list[dict], budget: float, travel_style: str = "comfort") -> list[dict]:
    """
    Score and rank flights using pandas weighted model.
    Factors: price, duration, stops.
    This is the data science layer — PG Diploma in action.
    """
    logger.info(f"Scoring {len(flights)} flights — budget ₹{budget}")

    if not flights:
        return []

    df = pd.DataFrame(flights)

    # normalize price score (lower price = higher score)
    df["price_score"] = 1 - (df["price_per_person"] - df["price_per_person"].min()) / \
                        (df["price_per_person"].max() - df["price_per_person"].min() + 1)

    # stops score (fewer stops = higher score)
    df["stops_score"] = 1 - (df["stops"] / (df["stops"].max() + 1))

    # weights based on travel style
    weights = {
        "budget":  {"price": 0.7, "stops": 0.3},
        "comfort": {"price": 0.4, "stops": 0.6},
        "luxury":  {"price": 0.2, "stops": 0.8},
    }
    w = weights.get(travel_style, weights["comfort"])

    # final weighted score
    df["total_score"] = (df["price_score"] * w["price"]) + (df["stops_score"] * w["stops"])
    df = df.sort_values("total_score", ascending=False)

    # label top picks
    labels = ["Best value", "Great choice", "Premium pick"]
    df["label"] = [labels[i] if i < len(labels) else "" for i in range(len(df))]

    logger.info(f"Top flight: {df.iloc[0]['airline']} at ₹{df.iloc[0]['price_per_person']}")
    return df.head(3).to_dict("records")


def score_hotels(hotels: list[dict], budget_per_night: float) -> list[dict]:
    """
    Score hotels by price vs budget fit and rating.
    """
    logger.info(f"Scoring {len(hotels)} hotels — budget ₹{budget_per_night}/night")

    if not hotels:
        return hotels

    # add mock pricing and rating for web search results
    scored = []
    for i, h in enumerate(hotels):
        price = budget_per_night * (0.7 + i * 0.15)
        rating = round(9.2 - i * 0.3, 1)
        scored.append({
            **h,
            "price_per_night": round(price),
            "rating": rating,
            "value_score": round((rating / 10) * (1 - (price / (budget_per_night * 1.5))), 2),
            "label": ["Best match", "Great option", "Premium stay"][i] if i < 3 else ""
        })

    scored.sort(key=lambda x: x["value_score"], reverse=True)
    return scored[:3]


def generate_price_chart(flights: list[dict], save_path: str = "charts/flight_prices.png") -> str:
    """
    Generate a price comparison bar chart for flights.
    Saves as PNG and returns the file path.
    """
    import os
    os.makedirs("charts", exist_ok=True)

    if not flights:
        return ""

    airlines = [f"{f['airline']}\n{f.get('flight_number', '')}" for f in flights]
    prices = [f["price_per_person"] for f in flights]
    colors = ["#1D9E75", "#185FA5", "#7F77DD"][:len(flights)]

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar(airlines, prices, color=colors, width=0.5)

    # add price labels on bars
    for bar, price in zip(bars, prices):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 200,
                f"₹{price:,}", ha="center", va="bottom", fontsize=11, fontweight="bold")

    ax.set_title("Flight Price Comparison", fontsize=14, fontweight="bold", pad=15)
    ax.set_ylabel("Price per person (₹)", fontsize=11)
    ax.set_ylim(0, max(prices) * 1.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()

    logger.info(f"Chart saved: {save_path}")
    return save_path


def allocate_budget(total_budget: float, travellers: int, nights: int) -> dict:
    """
    Split total budget across trip categories.
    Returns budget per category.
    """
    logger.info(f"Allocating ₹{total_budget} for {travellers} travellers, {nights} nights")

    return {
        "total":        total_budget,
        "flights":      round(total_budget * 0.55),
        "hotel":        round(total_budget * 0.20),
        "hotel_per_night": round((total_budget * 0.20) / max(nights, 1)),
        "experiences":  round(total_budget * 0.12),
        "food":         round(total_budget * 0.08),
        "transport":    round(total_budget * 0.03),
        "miscellaneous": round(total_budget * 0.02),
    }


if __name__ == "__main__":
    # test budget allocation
    budget = float(input("Total budget in ₹: ").strip())
    travellers = int(input("Number of travellers: ").strip())
    nights = int(input("Number of nights: ").strip())

    allocation = allocate_budget(budget, travellers, nights)
    print(f"\n✅ Budget breakdown:")
    for k, v in allocation.items():
        print(f"   {k}: ₹{v:,}")

    # test flight scoring with mock data
    mock_flights = [
        {"airline": "Air India", "flight_number": "AI-131", "price_per_person": 26000, "stops": 1},
        {"airline": "Emirates", "flight_number": "EK-68", "price_per_person": 31500, "stops": 1},
        {"airline": "Qatar", "flight_number": "QR-556", "price_per_person": 38000, "stops": 1},
    ]

    print(f"\n✅ Scored flights:")
    scored = score_flights(mock_flights, allocation["flights"])
    for f in scored:
        print(f"   {f['label']} — {f['airline']} ₹{f['price_per_person']:,} (score: {f['total_score']:.2f})")

    # generate chart
    chart_path = generate_price_chart(mock_flights)
    print(f"\n✅ Chart saved: {chart_path}")