SIGN_NAMES = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
SIGN_SYMBOLS = {
    name: symbol + "\N{VARIATION SELECTOR-15}"
    for name, symbol in zip(SIGN_NAMES, "♈♉♊♋♌♍♎♏♐♑♒♓", strict=True)
}


def format_sign_degree(degree: float) -> str:
    seconds_total = min(round(degree * 3600), 30 * 3600 - 1)
    degrees, remainder = divmod(seconds_total, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{degrees}°{minutes:02d}′{seconds:02d}″"
