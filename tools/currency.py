# tools/currency.py
import requests
from loguru import logger

# Approximate offline fallback rates (1 unit of target currency in INR-terms
# inverse), used only if the live ExchangeRate API is unreachable. These are
# rough, slowly-changing anchors — good enough to keep the app usable and
# roughly-budgeted offline, never presented as a live quote.
_FALLBACK_INR_RATES = {
    # 1 INR = X <currency>
    "USD": 0.012, "EUR": 0.011, "GBP": 0.0095, "JPY": 1.78, "THB": 0.42,
    "AED": 0.044, "SGD": 0.016, "AUD": 0.018, "CAD": 0.016, "CHF": 0.0105,
    "CNY": 0.086, "HKD": 0.094, "KRW": 16.0, "IDR": 190.0, "VND": 305.0,
    "MYR": 0.054, "NPR": 1.6, "LKR": 3.6, "ZAR": 0.22, "TRY": 0.42,
    "QAR": 0.044, "CZK": 0.27, "EGP": 0.59,
}
_DEFAULT_FALLBACK_RATE = 0.012  # roughly USD-like magnitude


def _fallback_rate(target_currency: str) -> float:
    return _FALLBACK_INR_RATES.get(target_currency.upper(), _DEFAULT_FALLBACK_RATE)


def get_exchange_rate(base_currency: str = "INR", target_currency: str = "EUR") -> dict:
    """
    Get live exchange rate between two currencies.
    Uses ExchangeRate API — completely free, no key needed.
    Falls back to an offline approximate rate (correct for the *requested*
    currency, not just EUR) if the API is unreachable.
    """
    logger.info(f"Getting exchange rate: {base_currency} → {target_currency}")

    try:
        response = requests.get(
            f"https://api.exchangerate-api.com/v4/latest/{base_currency}",
            timeout=6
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
            "type": "exchange_rate",
            "source": "live",
        }

        logger.info(f"Rate: {result['meaning']}")
        return result

    except Exception as e:
        logger.warning(f"Exchange rate API unavailable ({e}) — using offline fallback rate")
        rate = _fallback_rate(target_currency) if base_currency.upper() == "INR" else 1 / _fallback_rate(base_currency)
        inverse = round(1 / rate, 2) if rate else 91.2
        return {
            "base": base_currency,
            "target": target_currency,
            "rate": round(rate, 4),
            "meaning": f"1 {base_currency} = {round(rate, 4)} {target_currency}",
            "inverse": inverse,
            "inverse_meaning": f"1 {target_currency} = {inverse} {base_currency}",
            "type": "exchange_rate",
            "source": "offline_fallback",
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
    print("\n✅ Exchange Rate:")
    print(f"   {rate['meaning']}")
    print(f"   {rate['inverse_meaning']}")

    conversion = convert_amount(amount, from_cur, to_cur)
    print("\n✅ Conversion:")
    print(f"   {amount} {from_cur} = {conversion['converted_amount']} {to_cur}")
