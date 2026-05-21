# tools/currency.py
import requests
from loguru import logger
from config import settings

def get_exchange_rate(base_currency: str = "INR", target_currency: str = "EUR") -> dict:
    """
    Get live exchange rate between two currencies.
    Uses ExchangeRate API — completely free, no key needed.
    """
    logger.info(f"Getting exchange rate: {base_currency} → {target_currency}")

    try:
        response = requests.get(
            f"https://api.exchangerate-api.com/v4/latest/{base_currency}",
            timeout=10
        )
        data = response.json()

        rate = data["rates"].get(target_currency)
        if not rate:
            raise ValueError(f"Currency {target_currency} not found")

        result = {
            "base": base_currency,
            "target": target_currency,
            "rate": round(rate, 4),
            "meaning": f"1 {base_currency} = {round(rate, 4)} {target_currency}",
            "inverse": round(1 / rate, 2),
            "inverse_meaning": f"1 {target_currency} = {round(1/rate, 2)} {base_currency}",
            "type": "exchange_rate"
        }

        logger.info(f"Rate: {result['meaning']}")
        return result

    except Exception as e:
        logger.error(f"Exchange rate failed: {e}")
        return {
            "base": base_currency,
            "target": target_currency,
            "rate": 0.011,
            "meaning": f"1 {base_currency} = 0.011 {target_currency}",
            "inverse": 91.2,
            "inverse_meaning": f"1 {target_currency} = 91.2 {base_currency}",
            "type": "exchange_rate"
        }


def convert_amount(amount: float, from_currency: str, to_currency: str) -> dict:
    """Convert an amount from one currency to another."""
    rate_info = get_exchange_rate(from_currency, to_currency)
    converted = round(amount * rate_info["rate"], 2)

    return {
        "original_amount": amount,
        "original_currency": from_currency,
        "converted_amount": converted,
        "converted_currency": to_currency,
        "rate": rate_info["rate"],
        "type": "conversion"
    }


if __name__ == "__main__":
    from_cur = input("From currency (e.g. INR): ").strip().upper()
    to_cur = input("To currency (e.g. EUR): ").strip().upper()
    amount = float(input(f"Amount in {from_cur}: ").strip())

    rate = get_exchange_rate(from_cur, to_cur)
    print(f"\n✅ Exchange Rate:")
    print(f"   {rate['meaning']}")
    print(f"   {rate['inverse_meaning']}")

    conversion = convert_amount(amount, from_cur, to_cur)
    print(f"\n✅ Conversion:")
    print(f"   {amount} {from_cur} = {conversion['converted_amount']} {to_cur}")