from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS
from pathlib import Path
import gettext
import re

# Snapshot at import. A running GUI must not claim to run newly installed code.
__version__ = Path(__file__).with_name("VERSION").read_text(encoding="ascii").strip()

PluginLanguageDomain = "speedy_OAWeather"
PluginLanguagePath = "Extensions/speedy_OAWeather/locale"


def localeInit():
	global _catalog
	path = resolveFilename(SCOPE_PLUGINS, PluginLanguagePath)
	gettext.bindtextdomain(PluginLanguageDomain, path)
	code = (language.getLanguage() or "en").replace("-", "_").split("_")[0].lower()
	_catalog = gettext.translation(PluginLanguageDomain, path, languages=["uk" if code == "ua" else code], fallback=True)
	_catalog.add_fallback(gettext.translation(gettext.textdomain(), fallback=True))


def _(txt):
	return _catalog.gettext(txt)


localeInit()
language.addCallback(localeInit)


# Accept numeric feeds and provider text such as "5° Grad" or "−2,5 °F".
_temperature = re.compile(
	r"([+−-]?\d+(?:[.,]\d+)?)\s*(?:°(?:\s*(?:Grad|degrees?)\b)?|(?:Grad|degrees?)\b)"
	r"(?:\s*([CF])(?:elsius|ahrenheit)?\b)?", re.IGNORECASE)


def temperatureUnit(unit):
	if str(unit).strip(" °").lower() in ("f", "fahrenheit"):
		return "°F"
	if str(unit).strip(" °").lower() in ("c", "celsius"):
		return "°C"
	from Components.config import config
	return "°F" if config.plugins.speedy_OAWeather.tempUnit.value == "Fahrenheit" else "°C"


def weatherText(text, unit=None):
	if not isinstance(text, str):
		return text
	return _temperature.sub(lambda m: m[1] + " " + temperatureUnit(m[2] or unit), text)


def temperature(value, unit):
	if value is None:
		return _("n/a")
	text = str(value).strip()
	if re.fullmatch(r"[+−-]?\d+(?:[.,]\d+)?", text):
		return text + " " + temperatureUnit(unit)
	return weatherText(text, unit)
