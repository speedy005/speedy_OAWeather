from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS
import gettext

__version__ = "2.4.1"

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
