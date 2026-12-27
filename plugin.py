# Copyright (C) 2025 jbleyel, Mr.Servo, Stein17
#
# speedy_OAWeather is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# speedy_OAWeather is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with speedy_OAWeather.  If not, see <http://www.gnu.org/licenses/>.

# Some parts are taken from MetrixHD skin and MSNWeather Plugin.

from datetime import datetime, timedelta
from os import listdir, remove
from os.path import exists, getmtime, isfile, join
from pickle import dump, load
from time import time
from xml.etree.ElementTree import parse, tostring
from twisted.internet.reactor import callInThread

from enigma import addFont, eTimer, getDesktop

from Components.ActionMap import ActionMap, HelpableActionMap
from Components.config import ConfigSelection, ConfigSelectionNumber, ConfigSubsection, ConfigText, ConfigYesNo, NoSave, config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Plugins.Plugin import PluginDescriptor
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.Setup import Setup
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.Directories import SCOPE_CONFIG, SCOPE_FONTS, SCOPE_PLUGINS, SCOPE_SKINS, resolveFilename
from Tools.LoadPixmap import LoadPixmap
from Tools.Weatherinfo import Weatherinfo

from . import PluginLanguageDomain as MODULE_NAME, _, __version__, temperature, weatherText


class speedy_OAWeatherHelper():
	def __init__(self):
		self.favoritefile = resolveFilename(SCOPE_CONFIG, "speedy_OAWeather_fav.dat")
		self.locationDefault = ("Hamburg, DE", 10.00065, 53.55034)
		self.favoriteList = []

	def readFavoriteList(self):
		if exists(self.favoritefile):
			with open(self.favoritefile, "rb") as file:
				favoriteList = load(file)
			self.setFavoriteList(favoriteList)
		else:
			self.setFavoriteList([self.locationDefault])
			with open(self.favoritefile, "wb") as fd:
				dump(self.favoriteList, fd, protocol=5)  # Force version 5 to be compatible with python < 3.13

	def setFavoriteList(self, favoriteList):
		self.favoriteList = favoriteList[:]

	def getFavoriteIndex(self, location):
		return self.favoriteList.index(location) if location in self.favoriteList else 0

	def reduceCityname(self, weathercity):
		components = list(dict.fromkeys(weathercity.split(', ')))  # remove duplicates from list
		len_components = len(components)
		if len_components > 2:
			return (f"{components[0]}, {components[1]}, {components[-1]}")
		return (f"{components[0]}, {components[1]}") if len_components == 2 else (f"{components[0]}")

	def isolateCityname(self, weathercity):
		return weathercity.split(",")[0]

	def isDifferentLocation(self, geodata1, geodata2):
		return ((geodata1[1] - geodata2[1])**2 + (geodata1[2] - geodata2[2])**2)**.5 > 0.02

	def convertOldLocation(self):  # deprecated: will be removed at end of 2025
		if config.plugins.speedy_OAWeather.owm_geocode.value and config.plugins.speedy_OAWeather.weathercity.value:
			if config.plugins.speedy_OAWeather.weatherlocation.value == config.plugins.speedy_OAWeather.weatherlocation.default:
				weathercity = config.plugins.speedy_OAWeather.weathercity.value
				lon, lat = eval(str(config.plugins.speedy_OAWeather.owm_geocode.value))
				config.plugins.speedy_OAWeather.weatherlocation.value = (weathercity, lon, lat)
				config.plugins.speedy_OAWeather.weatherlocation.save()
			# remove old entries from '/etc/enigma2/settings'
			config.plugins.speedy_OAWeather.owm_geocode.value = config.plugins.speedy_OAWeather.owm_geocode.default
			config.plugins.speedy_OAWeather.owm_geocode.save()
			config.plugins.speedy_OAWeather.weathercity.value = config.plugins.speedy_OAWeather.weathercity.default
			config.plugins.speedy_OAWeather.weathercity.save()

	def loadSkin(self, skinName=""):
		params = {"picpath": join(PLUGINPATH, "Images"), "iconpath": join(PLUGINPATH, "Icons")}
		skintext = ""
		desktop = getDesktop(0).size()
		filename = "skin_FHD.xml" if (desktop.width(), desktop.height()) == (1920, 1080) else "skin.xml"
		xml = parse(join(PLUGINPATH, filename)).getroot()
		for screen in xml.findall('screen'):
			if screen.get("name") == skinName:
				for element in screen.iter():
					for attribute in ("title", "text"):
						if attribute in element.attrib:
							element.set(attribute, _(element.get(attribute)))
				skintext = tostring(screen, encoding="unicode")
				for key in params.keys():
					try:
						skintext = skintext.replace('{%s}' % key, params[key])
					except Exception as e:
						print("%s@key=%s" % (str(e), key))
				break
		return skintext


weatherhelper = speedy_OAWeatherHelper()


config.plugins.speedy_OAWeather = ConfigSubsection()
ICONSETS = [("", _("Default"))]
ICONSETROOT = join(resolveFilename(SCOPE_SKINS), "WeatherIconSets")
if exists(ICONSETROOT):
	for iconset in listdir(ICONSETROOT):
		if isfile(join(ICONSETROOT, iconset, "0.png")):
			ICONSETS.append((iconset, iconset))
config.plugins.speedy_OAWeather.enabled = ConfigYesNo(default=True)
config.plugins.speedy_OAWeather.iconset = ConfigSelection(default="", choices=ICONSETS)
config.plugins.speedy_OAWeather.nighticons = ConfigYesNo(default=True)
config.plugins.speedy_OAWeather.cachedata = ConfigSelection(default=0, choices=[(0, _("Disabled"))] + [(x, _("%d Minutes") % x) for x in (30, 60, 120)])
config.plugins.speedy_OAWeather.refreshInterval = ConfigSelectionNumber(0, 1440, 30, default=120, wraparound=True)
config.plugins.speedy_OAWeather.apikey = ConfigText(default="", fixed_size=False)
config.plugins.speedy_OAWeather.weathercity = ConfigText(default="", visible_width=250, fixed_size=False)  # deprecated: will be removed at end of 2025
config.plugins.speedy_OAWeather.owm_geocode = ConfigText(default=(0, 0))  # deprecated: will be removed at end of 2025
weatherhelper.readFavoriteList()
choiceList = [(x, x[0]) for x in weatherhelper.favoriteList]
config.plugins.speedy_OAWeather.weatherlocation = ConfigSelection(choices=choiceList)
config.plugins.speedy_OAWeather.weatherlocation.save_forced = True  # The first favorite, and therefore the default, can change.
weatherhelper.convertOldLocation()  # deprecated: will be removed at end of 2025
config.plugins.speedy_OAWeather.detailLevel = ConfigSelection(default="default", choices=[("default", _("More Details / Smaller font")), ("reduced", _("Less details / Larger font"))])
config.plugins.speedy_OAWeather.tempUnit = ConfigSelection(default="Celsius", choices=[("Celsius", _("Celsius")), ("Fahrenheit", _("Fahrenheit"))])
config.plugins.speedy_OAWeather.windspeedMetricUnit = ConfigSelection(default="km/h", choices=[("km/h", _("km/h")), ("m/s", _("m/s"))])
config.plugins.speedy_OAWeather.trendarrows = ConfigSelection(default=1, choices=[(0, _("Disabled")), (1, "▲▼"), (2, "∆∇"), (3, "↑↓"), (4, "↥↧"), (5, "⇧⇩"), (6, "⇑⇓"), (7, "∧∨"), (8, "<>"), (9, "+-")])
config.plugins.speedy_OAWeather.weatherservice = ConfigSelection(default="MSN", choices=[("MSN", _("MSN weather")), ("OpenMeteo", _("Open-Meteo Wetter")), ("OpenWeather", _("OpenWeatherMap"))])
# Setup.addItem skips ConfigNothing. A non-persistent single choice stays selectable.
config.plugins.speedy_OAWeather.onlineUpdate = NoSave(ConfigSelection(default="open", choices=[("open", "OK")]))
config.plugins.speedy_OAWeather.debug = ConfigYesNo(default=False)

CACHEFILE = resolveFilename(SCOPE_CONFIG, "speedy_OAWeather.dat")
PLUGINPATH = join(resolveFilename(SCOPE_PLUGINS), 'Extensions/speedy_OAWeather')

fontFile = resolveFilename(SCOPE_FONTS, "fallback.font")
if isfile(fontFile):
	addFont(fontFile, "speedy_OAWeatherFont", 100, -1, 0)
elif config.plugins.speedy_OAWeather.debug.value:
	print("[%s] speedy_OAWeatherDetailview__init__: %s" % (MODULE_NAME, fontFile))


class speedy_OAWeatherSettingsView(Setup):
	def __init__(self, session):
		Setup.__init__(self, session, "speedy_OAWeatherSettings", plugin="Extensions/speedy_OAWeather", PluginLanguageDomain=MODULE_NAME)
		self.setTitle(f"{MODULE_NAME} – {_('Weather settings')}")
		self["key_blue"] = StaticText(_("Manage favorites"))
		self["key_yellow"] = StaticText(_("Defaults"))
		self["blueActions"] = HelpableActionMap(self, ["ColorActions"], {
			"yellow": (self.keyYellow, _("Set default values")),
			"blue": (self.keyBlue, _("Search for your city")),
			}, prio=0, description=_("Weather Settings Actions"))
		self.old_weatherservice = config.plugins.speedy_OAWeather.weatherservice.value
		self.old_weatherlocation = config.plugins.speedy_OAWeather.weatherlocation.value

	def keySelect(self):
		current = self["config"].getCurrent()
		if current and len(current) > 1 and current[1] is config.plugins.speedy_OAWeather.onlineUpdate:
			from .updater import menu
			menu(self.session)
			return
		if self.getCurrentItem() == config.plugins.speedy_OAWeather.weatherlocation.value:
			self.session.openWithCallback(self.returnKeySelect, speedy_OAWeatherFavorites)
		else:
			Setup.keySelect(self)

	def returnKeySelect(self, weatherLocation):
		if weatherLocation is not None and weatherLocation != self.old_weatherlocation:
			weatherhandler.reset()
		Setup.keySelect(self)

	def keySave(self):
		weatherLocation = config.plugins.speedy_OAWeather.weatherlocation.value
		if weatherLocation and len(weatherLocation[0]) < 3:
			self["footnote"].setText(_("The city name is too short. More than 2 characters are needed for search."))
			return
		if self.old_weatherservice != config.plugins.speedy_OAWeather.weatherservice.value:
			config.plugins.speedy_OAWeather.weatherservice.save()
			weatherhandler.reset()
		if self.old_weatherlocation != weatherLocation:
			config.plugins.speedy_OAWeather.weatherlocation.save()
			weatherhandler.reset(newLocation=weatherLocation)
		if config.plugins.speedy_OAWeather.trendarrows.isChanged():
			self.session.screen[MODULE_NAME].changed((1,))  # (1,) = refresh all source widgets
		Setup.keySave(self)

	def keyYellow(self, SAVE=False):
		for x in self["config"].list:
			if len(x) > 1 and x[1] is not config.plugins.speedy_OAWeather.onlineUpdate:
				self.setInputToDefault(x[1], SAVE)
		self.setInputToDefault(config.plugins.speedy_OAWeather.weatherlocation, SAVE)
		if self.session:
			Setup.createSetup(self)

	def keyBlue(self):
		self.session.open(speedy_OAWeatherFavorites)

	def setInputToDefault(self, configItem, SAVE):
		configItem.setValue(configItem.default)
		if SAVE:
			configItem.save()


class speedy_OAWeatherHandler():
	def __init__(self):
		self.session = None
		self.enabledebug = config.plugins.speedy_OAWeather.debug.value
		mode = {"MSN": "msn", "OpenMeteo": "omw", "OpenWeather": "owm"}.get(config.plugins.speedy_OAWeather.weatherservice.value, "msn")
		self.WI = Weatherinfo(mode, config.plugins.speedy_OAWeather.apikey.value)
		self.currCity = ""
		self.currLocation = config.plugins.speedy_OAWeather.weatherlocation.value
		self.trialcounter = 0
		self.currentWeatherDictValid = 3  # 0= green (data available), 1= yellow (still working), 2= red (no data available, wait on next refresh) 3=startup
		self.refreshTimer = eTimer()
		self.refreshTimer.callback.append(self.refreshWeatherData)
		self.weatherDict = {}
		self.fullWeatherDict = {}
		self.onUpdate = []
		self.refreshCallback = None
		self.skydirs = {"N": _("North"), "NE": _("Northeast"), "E": _("East"), "SE": _("Southeast"), "S": _("South"), "SW": _("Southwest"), "W": _("West"), "NW": _("Northwest")}

	def sessionStart(self, session):
		self.session = session
		self.debug("sessionStart")
		self.getCacheData()

	def writeData(self, data):
		self.debug("writeData")
		self.currentWeatherDictValid = 0
		self.weatherDict = data
		for callback in self.onUpdate:
			callback(data)
		seconds = int(config.plugins.speedy_OAWeather.refreshInterval.value * 60)
		self.refreshTimer.start(seconds * 1000, True)

	def getData(self):
		return self.weatherDict

	def getFulldata(self):
		return self.fullWeatherDict

	def getValid(self) -> int:
		return self.currentWeatherDictValid

	def getSkydirs(self) -> dict:
		return self.skydirs

	def getCacheData(self):
		if not self.currLocation:
			self.refreshWeatherData()
			return
		cacheminutes = config.plugins.speedy_OAWeather.cachedata.value
		if cacheminutes and isfile(CACHEFILE):
			timedelta = (time() - getmtime(CACHEFILE)) / 60
			if cacheminutes > timedelta:
				with open(CACHEFILE, "rb") as fd:
					cache_data = load(fd)
				self.writeData(cache_data)
				return
		self.refreshTimer.start(5000, True)

	def getCurrLocation(self):
		return self.currLocation

	def setCurrLocation(self, currLocation):
		self.currLocation = currLocation

	def refreshWeatherData(self, entry=None):
		self.debug("refreshWeatherData")
		self.refreshTimer.stop()
		if not self.currLocation:
			self.currCity = ""
			self.weatherDict = {}
			self.fullWeatherDict = {}
			self.currentWeatherDictValid = 2
			for callback in self.onUpdate:
				callback({})
			self.debug("No weather location configured")
			return
		if config.misc.firstrun.value:  # don't refresh on firstrun try again after 10 seconds
			self.debug("firstrun")
			self.refreshTimer.start(600000, True)
			return
		if config.plugins.speedy_OAWeather.enabled.value:
			self.currCity = weatherhelper.isolateCityname(self.currLocation[0])
			language = config.osd.language.value.replace("_", "-")
			unit = "imperial" if config.plugins.speedy_OAWeather.tempUnit.value == "Fahrenheit" else "metric"
			self.WI.start(geodata=self.currLocation, units=unit, scheme=language, reduced=True, callback=self.refreshWeatherDataCallback)

	def refreshWeatherDataCallback(self, data, error):
		self.debug("refreshWeatherDataCallback")
		if error or data is None:
			self.trialcounter += 1
			if self.trialcounter < 2:
				print("[%s] lookup for city '%s' paused, try again in 10 secs..." % (MODULE_NAME, self.currCity))
				self.currentWeatherDictValid = 1
				self.refreshTimer.start(10000, True)
			elif self.trialcounter > 5:
				print("[%s] lookup for city '%s' paused 1 h, to many errors..." % (MODULE_NAME, self.currCity))
				self.currentWeatherDictValid = 2
				self.refreshTimer.start(3600000, True)
			else:
				print("[%s] lookup for city '%s' paused 5 mins, to many errors..." % (MODULE_NAME, self.currCity))
				self.currentWeatherDictValid = 2
				self.refreshTimer.start(300000, True)
			return
		self.writeData(data)
		self.fullWeatherDict = self.WI.info
		# TODO write cache only on close
		if config.plugins.speedy_OAWeather.cachedata.value and self.currLocation == config.plugins.speedy_OAWeather.weatherlocation.value:
			with open(CACHEFILE, "wb") as fd:
				dump(data, fd, protocol=5)  # Force version 5 to be compatible with python < 3.13
		if self.refreshCallback:
			self.refreshCallback()
			self.refreshCallback = None

	def reset(self, newLocation=None, callback=None):
		self.refreshCallback = callback
		if newLocation is not None:
			self.currLocation = newLocation
		self.refreshTimer.stop()
		if isfile(CACHEFILE):
			remove(CACHEFILE)
		mode = {"MSN": "msn", "OpenMeteo": "omw", "OpenWeather": "owm"}.get(config.plugins.speedy_OAWeather.weatherservice.value, "msn")
		self.WI.set_mode(mode, config.plugins.speedy_OAWeather.apikey.value)
		if self.WI.error:
			print(self.WI.error)
			self.WI.set_mode()  # fallback to MSN
		if self.session:
			iconpath = config.plugins.speedy_OAWeather.iconset.value
			iconpath = join(ICONSETROOT, iconpath) if iconpath else join(PLUGINPATH, "Icons")
			self.session.screen[MODULE_NAME].iconpath = iconpath
		self.refreshWeatherData()

	def debug(self, text: str):
		if self.enabledebug:
			print("[%s] speedy_OAWeatherHandler DEBUG %s" % (MODULE_NAME, text))


def main(session, **kwargs):
	session.open(speedy_OAWeatherOverview)


def setup(session, **kwargs):
	session.open(speedy_OAWeatherSettingsView)


def sessionstart(session, **kwargs):
	from Components.Sources.speedy_OAWeather import speedy_OAWeather
	source = speedy_OAWeather()
	session.screen[MODULE_NAME] = source
	source.precipitationtext = _("Precipitation")
	source.humiditytext = _("Humidity")
	source.feelsliketext = _("Feels like")
	source.pluginpath = PLUGINPATH
	iconpath = config.plugins.speedy_OAWeather.iconset.value
	if iconpath:
		iconpath = join(ICONSETROOT, iconpath)
	else:
		iconpath = join(PLUGINPATH, "Icons")
	source.iconpath = iconpath
	weatherhandler.sessionStart(session)


def Plugins(**kwargs):
	from .updater import menu
	pluginList = [PluginDescriptor(name=MODULE_NAME + " – " + _("Update"), where=[PluginDescriptor.WHERE_EXTENSIONSMENU], fnc=menu)]
	pluginList.append(PluginDescriptor(name=MODULE_NAME, where=[PluginDescriptor.WHERE_SESSIONSTART], fnc=sessionstart, needsRestart=False))
	pluginList.append(PluginDescriptor(name=MODULE_NAME, description=_("Show Weather Forecast"), icon="plugin.png", where=[PluginDescriptor.WHERE_PLUGINMENU], fnc=main))
	return pluginList


class speedy_OAWeatherOverview(Screen):
	def __init__(self, session):
		self.session = session
		self.skin = weatherhelper.loadSkin("speedy_OAWeatherOverview")
		Screen.__init__(self, session)
		weatherLocation = config.plugins.speedy_OAWeather.weatherlocation.value
		if weatherLocation != weatherhandler.getCurrLocation():
			weatherhandler.setCurrLocation(weatherLocation)
			weatherhandler.refreshWeatherData()
		self.currFavIdx = weatherhelper.getFavoriteIndex(weatherLocation)
		self.data = {}
		self.na = _("n/a")
		self.title = f"{MODULE_NAME} – {_('Overview')}"
		self["version"] = StaticText(f"{MODULE_NAME} {__version__}")
		self["statustext"] = StaticText()
		self["update"] = Label(_("Updated"))
		self["current"] = Label(_("Current Weather"))
		self["today"] = StaticText(_("Today"))
		self["key_red"] = StaticText(_("Exit"))
		self["key_green"] = StaticText(_("Chose favorite"))
		self["key_yellow"] = StaticText(_("Previous favorite"))
		self["key_blue"] = StaticText(_("Next favorite"))
		self["key_ok"] = StaticText(_("View details"))
		self["key_menu"] = StaticText(_("Settings"))
		self["actions"] = ActionMap(["speedy_OAWeatherActions",
									"ColorActions",
									"InfoActions"], {
													"ok": self.keyOk,
													"cancel": self.close,
													"red": self.close,
													"yellow": self.favoriteUp,
													"blue": self.favoriteDown,
													"green": self.favoriteChoice,
													"menu": self.config,
													"info": self.keyOk
													}, -1)
		for idx in range(1, 6):
			self[f"weekday{idx}_temp"] = StaticText()
		self.onLayoutFinish.append(self.startRun)

	def startRun(self):
		self.data = weatherhandler.getData() or {}
		if self.data:
			self.getWeatherDataCallback()

	def clearFields(self):
		for idx in range(1, 6):
			self[f"weekday{idx}_temp"].text = ""

	def getVal(self, key: str):
		return self.data.get(key, self.na) if self.data else self.na

	def getCurrentVal(self, key: str, default: str = _("n/a")):
		value = default
		if self.data and "current" in self.data:
			current = self.data.get("current", {})
			if key in current:
				value = current.get(key, default)
		return value

	def getWeatherDataCallback(self):
		self["statustext"].text = ""
		forecast = self.data.get("forecast", {})
		tempunit = self.data.get("tempunit", self.na)
		for day in range(1, 6):
			item = forecast.get(day, {})
			lowTemp = item.get("minTemp", "")
			highTemp = item.get("maxTemp", "")
			text = item.get("text", "")
			self[f"weekday{day}_temp"].text = "%s | %s\n%s" % (temperature(highTemp, tempunit), temperature(lowTemp, tempunit), weatherText(text, tempunit))

	def keyOk(self):
		if weatherhelper.favoriteList and weatherhandler.WI.get_data_ready():
			self.session.open(speedy_OAWeatherDetailview, weatherhelper.favoriteList[self.currFavIdx])

	def favoriteUp(self):
		if weatherhelper.favoriteList:
			self.currFavIdx = (self.currFavIdx - 1) % len(weatherhelper.favoriteList)
			callInThread(weatherhandler.reset, weatherhelper.favoriteList[self.currFavIdx], self.configFinished)

	def favoriteDown(self):
		if weatherhelper.favoriteList:
			self.currFavIdx = (self.currFavIdx + 1) % len(weatherhelper.favoriteList)
			callInThread(weatherhandler.reset, weatherhelper.favoriteList[self.currFavIdx], self.configFinished)

	def favoriteChoice(self):
		choiceList = [(item[0], item) for item in weatherhelper.favoriteList]
		self.session.openWithCallback(self.returnFavoriteChoice, ChoiceBox, titlebartext=_("Select desired location"), title="", list=choiceList)

	def returnFavoriteChoice(self, favorite):
		if favorite is not None:
			self.currFavIdx = weatherhelper.getFavoriteIndex(favorite[1])
			callInThread(weatherhandler.reset, favorite[1], self.configFinished)

	def config(self):
		self.session.openWithCallback(self.configFinished, speedy_OAWeatherSettingsView)

	def configFinished(self, result=None):
		self.currFavIdx = weatherhelper.getFavoriteIndex(weatherhandler.getCurrLocation())
		self.clearFields()
		self.startRun()

	def error(self, errortext):
		self.clearFields()
		self["statustext"].text = errortext


class speedy_OAWeatherDetailFrame(Screen):
	def __init__(self, session):
		self.skin = weatherhelper.loadSkin("speedy_OAWeatherDetailFrame")
		Screen.__init__(self, session)
		self.widgets = ("time", "pressure", "temp", "feels", "humid", "precip", "windspeed",
							"winddir", "windgusts", "uvindex", "visibility", "shortdesc", "longdesc")
		for widget in self.widgets:
			self[widget] = StaticText()
		self["icon"] = Pixmap()

	def showFrame(self):
		self.show()

	def updateFrame(self, dataList):
		valueMax = len(self.widgets) - 3  # except shortdesc and longdesc
		for index, widget in enumerate(self.widgets):
			value = dataList[index]
			self[widget].setText(value if value or index > valueMax else _("n/a"))
		self["icon"].instance.setPixmap(dataList[13])
		self.showFrame()

	def hideFrame(self):
		self.hide()


class speedy_OAWeatherDetailview(Screen):
	YAHOOnightswitch = {
					"3": "47", "4": "47", "11": "45", "12": "45", "13": "46", "14": "46", "15": "46", "16": "46", "28": "27",
					"30": "29", "32": "31", "34": "33", "37": "47", "38": "47", "40": "45", "41": "46", "42": "46", "43": "46"
					}
	YAHOOdayswitch = {"27": "28", "29": "30", "31": "32", "33": "34", "45": "39", "46": "16", "47": "4"}

	def __init__(self, session, currlocation):
		self.skin = weatherhelper.loadSkin("speedy_OAWeatherDetailview")
		Screen.__init__(self, session)
		self.detailFrame = self.session.instantiateDialog(speedy_OAWeatherDetailFrame)
		self.detailFrameActive = False
		self.currFavIdx = weatherhelper.getFavoriteIndex(currlocation)
		self.old_weatherservice = config.plugins.speedy_OAWeather.weatherservice.value
		self.detailLevels = config.plugins.speedy_OAWeather.detailLevel.getChoices()
		self.detailLevelIdx = config.plugins.speedy_OAWeather.detailLevel.getIndex()
		self.currdatehour = datetime.today().replace(minute=0, second=0, microsecond=0)
		self.currdaydelta = 0
		self.skinList = []
		self.dayList = []
		self.sunList = []
		self.moonList = []
		self.na = _("n/a")
		self.title = f"{MODULE_NAME} – {_('Details')}"
		self["version"] = StaticText(f"{MODULE_NAME} {__version__}")
		self["detailList"] = List()
		self["update"] = Label(_("Updated"))
		self["currdatetime"] = Label(self.currdatehour.strftime("%a %d %b"))
		self["sunrise"] = StaticText(self.na)
		self["sunset"] = StaticText(self.na)
		self["moonrise"] = StaticText("")
		self["moonset"] = StaticText("")
		self["moonrisepix"] = Pixmap()
		self["moonsetpix"] = Pixmap()
		self["key_red"] = StaticText(_("Exit"))
		self["key_green"] = StaticText(_("Chose favorite"))
		self["key_yellow"] = StaticText(_("Previous favorite"))
		self["key_blue"] = StaticText(_("Next favorite"))
		self["key_channel"] = StaticText(_("Day +/-"))
		self["key_info"] = StaticText(_("Details +/-"))
		self["key_ok"] = StaticText(_("Glass"))
		self["actions"] = ActionMap(["speedy_OAWeatherActions",
									"DirectionActions",
									"ColorActions",
									"InfoActions"], {
													"ok": self.toggleDetailframe,
													"cancel": self.exit,
													"up": self.prevEntry,
													"down": self.nextEntry,
													"right": self.pageDown,
													"left": self.pageUp,
													"red": self.exit,
													"yellow": self.favoriteUp,
													"blue": self.favoriteDown,
													"green": self.favoriteChoice,
													"channeldown": self.prevDay,
													"channelup": self.nextDay,
													"info": self.toggleDetailLevel,
													"menu": self.config
													}, -1)
		self["statustext"] = StaticText()
		self.pressPix = self.getPixmap("barometer.png")
		self.tempPix = self.getPixmap("temp.png")
		self.feelPix = self.getPixmap("feels.png")
		self.humidPix = self.getPixmap("hygrometer.png")
		self.precipPix = self.getPixmap("umbrella.png")
		self.WindSpdPpix = self.getPixmap("wind.png")
		self.WindDirPix = self.getPixmap("compass.png")
		self.WindGustPix = self.getPixmap("windgust.png")
		self.uvIndexPix = self.getPixmap("uv_index.png")
		self.visiblePix = self.getPixmap("binoculars.png")
		self.onLayoutFinish.append(self.firstRun)

	def firstRun(self):
		moonrisepix = join(PLUGINPATH, "Images/moonrise.png")
		if exists(moonrisepix):
			self["moonrisepix"].instance.setPixmapFromFile(moonrisepix)
		self["moonrisepix"].hide()
		moonsetpix = join(PLUGINPATH, "Images/moonset.png")
		if exists(moonsetpix):
			self["moonsetpix"].instance.setPixmapFromFile(moonsetpix)
		self["detailList"].style = self.detailLevels[self.detailLevelIdx]
		self.startRun()

	def startRun(self):
		callInThread(self.parseData)

	def updateSkinList(self):
		weatherService = config.plugins.speedy_OAWeather.weatherservice.value
		todaydate = datetime.today().replace(hour=0, minute=0, second=0, microsecond=0)
		weekday = _("Today") if self.currdatehour.replace(hour=0) == todaydate else self.currdatehour.strftime("%a")
		self["currdatetime"].setText(f"{weekday} {self.currdatehour.strftime('%d %b')}")
		uvIndexPix = self.uvIndexPix if weatherService != "OpenWeather" else None  # OWM does not support UV-index at all
		iconpix = [self.pressPix, self.tempPix, self.feelPix, self.humidPix, self.precipPix, self.WindSpdPpix, self.WindDirPix, self.WindGustPix, uvIndexPix, self.visiblePix]
		if self.dayList:
			hourData = self.dayList[self.currdaydelta]
			skinList = []
			for hour in hourData:  # add set of icons to each hourly-entry
				skinList.append(tuple(hour[:11] + [weatherText(hour[11]), weatherText(hour[12])] + hour[13:] + iconpix))
			found, index = False, 0
			if weatherService == "OpenMeteo":  # remain at current index
				found, index = True, self["detailList"].index
			else:
				currdatehourtime = self.currdatehour.time()
				for index, hourData in enumerate(skinList):  # set index to current time
					if datetime.strptime(hourData[0][:5], "%H:%M").time() > currdatehourtime:
						found = True
						index -= 1
						break
			self["detailList"].updateList(skinList)
			self["detailList"].setIndex(index if found else 0)
		else:
			hourData = ["", "", "", "", "", "", "", "", "", "", "", _("No data available."), _("No data available for this period."), None]
			skinList = [tuple(hourData + iconpix)]
			self["detailList"].updateList(skinList)
		self.skinList = skinList
		self.updateDetailFrame()

	def updateDetailFrame(self):
		if self.detailFrameActive:
			current = self["detailList"].getCurrent()
			if current:
				self.detailFrame.updateFrame(list(current))
			else:
				self.detailFrame.hideFrame()

	def toggleDetailframe(self):
		if self.detailFrameActive:
			self.detailFrame.hideFrame()
		self.detailFrameActive = not self.detailFrameActive
		self.updateDetailFrame()

	def toggleDetailLevel(self):
		self.detailLevelIdx ^= 1
		self["detailList"].style = self.detailLevels[self.detailLevelIdx]
		self["detailList"].updateList(self.skinList)

	def updateMoonData(self):
		if self.moonList:
			self["moonrise"].setText(datetime.fromisoformat(self.moonList[self.currdaydelta][0]).strftime("%H:%M"))
			self["moonset"].setText(datetime.fromisoformat(self.moonList[self.currdaydelta][1]).strftime("%H:%M"))
			self["moonrisepix"].show()
			self["moonsetpix"].show()
		else:
			self["moonrise"].setText("")
			self["moonset"].setText("")
			self["moonrisepix"].hide()
			self["moonsetpix"].hide()
		if self.sunList:
			self["sunrise"].setText(datetime.fromisoformat(self.sunList[self.currdaydelta][0]).strftime("%H:%M"))
			self["sunset"].setText(datetime.fromisoformat(self.sunList[self.currdaydelta][1]).strftime("%H:%M"))
		else:
			self["sunrise"].setText("")
			self["sunset"].setText("")

	def getPixmap(self, filename):
		iconfile = join(PLUGINPATH, f"Images/{filename}")
		return LoadPixmap(cached=True, path=iconfile) if exists(iconfile) else None

	def parseData(self):
		weatherservice = config.plugins.speedy_OAWeather.weatherservice.value
		if weatherservice in ["MSN", "OpenMeteo", "OpenWeather"]:
			parser = {"MSN": self.msnparser, "OpenMeteo": self.omwparser, "OpenWeather": self.owmparser}
			parser[weatherservice]()
			self.updateSkinList()
			self.updateMoonData()

	def msnparser(self):
		iconpath = config.plugins.speedy_OAWeather.iconset.value
		iconpath = join(ICONSETROOT, iconpath) if iconpath else join(PLUGINPATH, "Icons")
		dayList = []
		responses = weatherhandler.getFulldata().get("responses")
		if responses:  # collect latest available data
			weather = responses[0]["weather"][0]
			current = weather["current"]
			today = weather["forecast"]["days"][0]
			sunrisestr = today["almanac"].get("sunrise", "")
			sunrisestr = datetime.fromisoformat(sunrisestr).replace(tzinfo=None).isoformat() if sunrisestr else ""
			sunsetstr = today["almanac"].get("sunset", "")
			sunsetstr = datetime.fromisoformat(sunsetstr).replace(tzinfo=None).isoformat() if sunsetstr else ""
			created = current.get("created")
			currtime = datetime.fromisoformat(created).replace(tzinfo=None) if created else ""
			timestr = currtime.strftime("%H:%M h") if currtime else ""
			tempunit = "°C" if config.plugins.speedy_OAWeather.tempUnit.value == "Celsius" else "°F"
			press = f"{round(current.get('baro', 0))} mbar"
			temp = f"{round(current.get('temp', 0))} {tempunit}"
			feels = f"{round(current.get('feels', 0))} {tempunit}"
			humid = f"{round(current.get('rh', 0))} %"
			hourly = today["hourly"]
			precip = f"{round(hourly[0]['precip'])} %" if len(hourly) else self.na  # workaround: use value from next hour if available
			windSpd = f"{round(current.get('windSpd', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
			windDir = f"{_(weatherhandler.WI.direction_sign(round(current.get('windDir', 0))))}"
			windGusts = f"{round(current.get('windGust', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
			uvIndex = f"{round(current.get('uv', 0))}"
			visibility = f"{round(current.get('vis', 0))} km"
			shortDesc = current.get("pvdrCap", "")  # e.g. 'bewölkt'
			longDesc = current.get("raintext", "")  # e.g. "Der Himmel wird bewölkt."
			yahoocode = weatherhandler.WI.convert2icon("MSN", current.get("symbol", "")).get("yahooCode")  # e.g. 'n4000' -> {'yahooCode': '26', 'meteoCode': 'Y'}
			yahoocode = self.nightSwitch(yahoocode, self.getIsNight(currtime, sunrisestr, sunsetstr))
			iconfile = join(iconpath, f"{yahoocode}.png")
			iconpix = LoadPixmap(cached=True, path=iconfile) if iconfile and exists(iconfile) else None
			hourData = []
			hourData.append([timestr, press, temp, feels, humid, precip, windSpd, windDir, windGusts, uvIndex, visibility, shortDesc, longDesc, iconpix])
			days = weather["forecast"]["days"]
			if days:
				self.sunList = []
				self.moonList = []
				for index, day in enumerate(days):  # collect data on future hours of current day
					if index:
						hourData = []
					almanac = day.get("almanac", {})
					sunrisestr = almanac.get("sunrise", "")
					sunrisestr = datetime.fromisoformat(sunrisestr).replace(tzinfo=None).isoformat() if sunrisestr else ""
					sunsetstr = almanac.get("sunset", "")
					sunsetstr = datetime.fromisoformat(sunsetstr).replace(tzinfo=None).isoformat() if sunsetstr else ""
					moonrisestr = almanac.get("moonrise", "")
					moonrisestr = datetime.fromisoformat(moonrisestr).replace(tzinfo=None).isoformat() if moonrisestr else ""
					moonsetstr = almanac.get("moonset", "")
					moonsetstr = datetime.fromisoformat(moonsetstr).replace(tzinfo=None).isoformat() if moonsetstr else ""
					for hour in day.get("hourly", []):
						valid = hour.get("valid")
						currtime = datetime.fromisoformat(valid).replace(tzinfo=None) if valid else ""
						timestr = currtime.strftime("%H:%M h") if currtime else ""
						press = f"{round(hour.get('baro', 0))} mbar"
						tempunit = "°C" if config.plugins.speedy_OAWeather.tempUnit.value == "Celsius" else "°F"
						temp = f"{round(hour.get('temp', 0))} {tempunit}"
						feels = f"{round(hour.get('feels', 0))} {tempunit}"
						humid = f"{round(hour.get('rh', 0))} %"
						precip = f"{round(hour.get('precip', 0))} %"
						windSpd = f"{round(hour.get('windSpd', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
						windDir = f"{_(weatherhandler.WI.direction_sign(round(hour.get('windDir', 0))))}"
						windGusts = f"{round(hour.get('windGust', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
						uvIndex = f"{round(hour.get('uv', 0))}"
						visibility = f"{round(hour.get('vis', 0))} km"
						shortDesc = hour.get("pvdrCap", "")  # e.g. 'bewölkt'
						longDesc = hour.get("summary", "")  # e.g. "Der Himmel wird bewölkt."
						yahoocode = weatherhandler.WI.convert2icon("MSN", hour.get("symbol", "")).get("yahooCode")  # e.g. 'n4000' -> {'yahooCode': '26', 'meteoCode': 'Y'}
						yahoocode = self.nightSwitch(yahoocode, self.getIsNight(currtime, sunrisestr, sunsetstr))
						iconfile = join(iconpath, f"{yahoocode}.png")
						iconpix = LoadPixmap(cached=True, path=iconfile) if iconfile and exists(iconfile) else None
						hourData.append([timestr, press, temp, feels, humid, precip, windSpd, windDir, windGusts, uvIndex, visibility, shortDesc, longDesc, iconpix])
					dayList.append(hourData)
					self.sunList.append((sunrisestr, sunsetstr))
					self.moonList.append((moonrisestr, moonsetstr))
		self.dayList = dayList

	def omwparser(self):
		iconpath = config.plugins.speedy_OAWeather.iconset.value
		iconpath = join(ICONSETROOT, iconpath) if iconpath else join(PLUGINPATH, "Icons")
		fulldata = weatherhandler.getFulldata()
		if fulldata:
			daily = fulldata.get("daily", {})
			sunriseList = daily.get("sunrise", [])
			sunsetList = daily.get("sunset", [])
			self.sunList = []
			for index, sunrisestr in enumerate(sunriseList):
				sunsetstr = sunsetList[index]
				self.sunList.append((sunrisestr if sunrisestr else self.na, sunsetstr if sunsetstr else self.na))
			self.moonList = []  # OMW does not support moonrise / moonset at all
			hourly = fulldata.get("hourly", {})
			dayList = []
			if hourly:
				timeList = hourly.get("time", [])
				pressList = hourly.get("pressure_msl")
				tempList = hourly.get("temperature_2m", [])
				feelsList = hourly.get("apparent_temperature", [])
				humidList = hourly.get("relativehumidity_2m", [])
				precipList = hourly.get("precipitation_probability", [])
				wSpeedList = hourly.get("windspeed_10m", [])
				wGustList = hourly.get("wind_gusts_10m", [])
				wDirList = hourly.get("winddirection_10m", [])
				uvList = hourly.get("uv_index", [])
				visList = hourly.get("visibility", [])
				wCodeList = hourly.get("weathercode", [])
				currday = datetime.fromisoformat(timeList[0]).replace(hour=0, minute=0, second=0, microsecond=0)
				daycount = 0
				hourData = []
				for idx, isotime in enumerate(timeList):
					currtime = datetime.fromisoformat(isotime)
					timeday = currtime.replace(hour=0, minute=0, second=0, microsecond=0)
					if timeday > currday:  # is a new day?
						currday = timeday
						daycount += 1
						dayList.append(hourData)
						hourData = []
					timestr = currtime.strftime("%H:%M h")
					press = f"{round(pressList[idx])} mbar"
					tempunit = "°C" if config.plugins.speedy_OAWeather.tempUnit.value == "Celsius" else "°F"
					temp = f"{round(tempList[idx])} {tempunit}"
					feels = f"{round(feelsList[idx])} {tempunit}"
					humid = f"{round(humidList[idx])} %"
					precip = f"{round(precipList[idx])} %"
					windSpd = f"{round(wSpeedList[idx])} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
					windDir = f"{_(weatherhandler.WI.direction_sign(round(round(wDirList[idx]))))}"
					windGusts = f"{round(wGustList[idx])} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
					uvIndex = f"{round(uvList[idx])}"
					visibility = f"{round(visList[idx] / 1000)} km"
					shortDesc, longDesc = "", ""  # OMW does not support description texts at all
					isNight = self.getIsNight(currtime, sunriseList[daycount], sunsetList[daycount])
					yahoocode = self.nightSwitch(weatherhandler.WI.convert2icon("OMW", wCodeList[idx]).get("yahooCode"), isNight)  # e.g. '1' -> {'yahooCode': '34', 'meteoCode': 'B'}
					iconfile = join(iconpath, f"{yahoocode}.png")
					iconpix = LoadPixmap(cached=True, path=iconfile) if iconfile and exists(iconfile) else None
					hourData.append([timestr, press, temp, feels, humid, precip, windSpd, windDir, windGusts, uvIndex, visibility, shortDesc, longDesc, iconpix])
			self.dayList = dayList

	def owmparser(self):
		iconpath = config.plugins.speedy_OAWeather.iconset.value
		iconpath = join(ICONSETROOT, iconpath) if iconpath else join(PLUGINPATH, "Icons")
		fulldata = weatherhandler.getFulldata()
		if fulldata:
			city = fulldata.get("city", {})
			sunriseTs, sunsetTs = city.get("sunrise", 0), city.get("sunset", 0)  # OM only supports sunris/sunset of today
			sunrisestr = datetime.fromtimestamp(sunriseTs).isoformat() if sunriseTs else ""
			sunsetstr = datetime.fromtimestamp(sunsetTs).isoformat() if sunsetTs else ""
			self.sunList, self.moonList = [], []  # OMW does not support moonrise / moonset at all
			hourData = []
			tempunit = "°C" if config.plugins.speedy_OAWeather.tempUnit.value == "Celsius" else "°F"
			timeTs = fulldata.get("dt", 0)  # collect latest available data
			timestr = datetime.fromtimestamp(timeTs).strftime("%H:%M") if timeTs else ""
			main = fulldata.get("main", {})
			hourly = fulldata.get("list", {})
			press = f"{round(main.get('pressure', 0))} mbar"
			temp = f"{round(main.get('temp', 0))} {tempunit}"
			feels = f"{round(main.get('feels_like', 0))} {tempunit}"
			humid = f"{round(main.get('humidity', 0))} %"
			precip = f"{round(hourly[0].get('pop', 0) * 100)} %"
			wind = fulldata.get('wind', {})
			windSpd = f"{round(wind.get('speed', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
			windDir = f"{_(weatherhandler.WI.direction_sign(round(wind.get('deg', 0))))}"
			windGusts = f"{round(hourly[0].get('wind', {}).get('gust', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
			uvIndex = ""  # OWM does not support UV-index at all
			visibility = f"{round(fulldata.get('visibility', 0) / 1000)} km"
			weather = fulldata.get("weather", [""])[0]
			shortDesc = weather.get("description", "")
			longDesc = ""  # OWM does not support long descriptions at all
			currtime = datetime.fromtimestamp(timeTs)
			isNight = self.getIsNight(currtime, sunrisestr, sunsetstr)
			yahoocode = self.nightSwitch(weatherhandler.WI.convert2icon("OWM", weather.get("id", "n/a")).get("yahooCode"), isNight)  # e.g. '801' -> {'yahooCode': '34', 'meteoCode': 'B'}
			iconfile = join(iconpath, f"{yahoocode}.png")
			iconpix = LoadPixmap(cached=True, path=iconfile) if iconfile and exists(iconfile) else None
			hourData.append([timestr, press, temp, feels, humid, precip, windSpd, windDir, windGusts, uvIndex, visibility, shortDesc, longDesc, iconpix])
			dayList = []
			if hourly:
				currday = datetime.fromisoformat(hourly[0].get("dt_txt", "1900-01-01 00:00:00")).replace(hour=0, minute=0, second=0, microsecond=0)
				for hour in hourly:  # collect data on future hours of current day
					isotime = hour.get("dt_txt", "1900-01-01 00:00:00")
					currtime = datetime.fromisoformat(isotime)
					if currtime > datetime.fromtimestamp(timeTs):  # only future values
						timeday = currtime.replace(hour=0, minute=0, second=0, microsecond=0)
						if timeday > currday:  # is a new day?
							currday = timeday
							dayList.append(hourData)
							hourData = []
							self.sunList.append((sunrisestr, sunsetstr))
						main = hour.get("main", {})
						timestr = isotime[11:16]
						press = f"{round(main.get('pressure', 0))} mbar"
						temp = f"{round(main.get('temp', 0))} {tempunit}"
						feels = f"{round(main.get('feels_like', 0))} {tempunit}"
						humid = f"{round(main.get('humidity', 0))} %"
						precip = f"{round(hour.get('pop', 0) * 100)} %"
						wind = hour.get("wind", {})
						windSpd = f"{round(wind.get('speed', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
						windDir = f"{_(weatherhandler.WI.direction_sign(round(wind.get('deg', 0))))}"
						windGusts = f"{round(wind.get('gust', 0))} {'km/h' if config.plugins.speedy_OAWeather.windspeedMetricUnit.value == 'km/h' else 'm/s'}"
						uvIndex = ""  # OWM does not support UV-index at all
						visibility = f"{round(hour.get('visibility', 0) / 1000)} km"
						weather = hour.get("weather", [""])[0]
						shortDesc = weather.get("description", "")
						longDesc = ""  # OWM does not support long descriptions at all
						isNight = self.getIsNight(currtime, sunrisestr, sunsetstr)
						yahoocode = self.nightSwitch(weatherhandler.WI.convert2icon("OWM", weather.get("id", "n/a")).get("yahooCode"), isNight)  # e.g. '801' -> {'yahooCode': '34', 'meteoCode': 'B'}
						iconfile = join(iconpath, f"{yahoocode}.png")
						iconpix = LoadPixmap(cached=True, path=iconfile) if iconfile and exists(iconfile) else None
						hourData.append([timestr, press, temp, feels, humid, precip, windSpd, windDir, windGusts, uvIndex, visibility, shortDesc, longDesc, iconpix])
			self.dayList = dayList

	def getIsNight(self, currtime, sunrisestr, sunsetstr):
		if sunrisestr and sunsetstr:
			sunrise = datetime.fromisoformat(sunrisestr)
			sunset = datetime.fromisoformat(sunsetstr)
			isNight = True if currtime < sunrise or currtime > sunset else False
		else:
			isNight = False
		return isNight

	def nightSwitch(self, iconcode, isNight):
		return self.YAHOOnightswitch.get(iconcode, iconcode) if config.plugins.speedy_OAWeather.nighticons.value and isNight else self.YAHOOdayswitch.get(iconcode, iconcode)

	def favoriteUp(self):
		if weatherhelper.favoriteList:
			self.currFavIdx = (self.currFavIdx - 1) % len(weatherhelper.favoriteList)
			callInThread(weatherhandler.reset, weatherhelper.favoriteList[self.currFavIdx], callback=self.parseData)

	def favoriteDown(self):
		if weatherhelper.favoriteList:
			self.currFavIdx = (self.currFavIdx + 1) % len(weatherhelper.favoriteList)
			callInThread(weatherhandler.reset, weatherhelper.favoriteList[self.currFavIdx], callback=self.parseData)

	def favoriteChoice(self):
		choiceList = [(item[0], item) for item in weatherhelper.favoriteList]
		self.session.openWithCallback(self.returnFavoriteChoice, ChoiceBox, titlebartext=_("Select desired location"), title="", list=choiceList)

	def returnFavoriteChoice(self, favorite):
		if favorite is not None:
			self.currFavIdx = weatherhelper.getFavoriteIndex(favorite[1])
			callInThread(weatherhandler.reset, favorite[1], callback=self.parseData)

	def prevEntry(self):
		self["detailList"].up()
		self.updateDetailFrame()

	def nextEntry(self):
		self["detailList"].down()
		self.updateDetailFrame()

	def pageDown(self):
		self["detailList"].pageDown()
		self.updateDetailFrame()

	def pageUp(self):
		self["detailList"].pageUp()
		self.updateDetailFrame()

	def prevDay(self):
		if self.dayList:
			self.currdaydelta = (self.currdaydelta - 1) % len(self.dayList)
			self.currdatehour = datetime.today().replace(minute=0, second=0, microsecond=0) + timedelta(days=self.currdaydelta)
			self.updateSkinList()
			self.updateMoonData()

	def nextDay(self):
		if self.dayList:
			self.currdaydelta = (self.currdaydelta + 1) % len(self.dayList)
			self.currdatehour = datetime.today().replace(minute=0, second=0, microsecond=0) + timedelta(days=self.currdaydelta)
			self.updateSkinList()
			self.updateMoonData()

	def config(self):
		self.old_weatherservice = config.plugins.speedy_OAWeather.weatherservice.value
		if self.detailFrameActive:
			self.detailFrame.hideFrame()
		self.session.openWithCallback(self.configFinished, speedy_OAWeatherSettingsView)

	def configFinished(self, result=None):
		self.currFavIdx = weatherhelper.getFavoriteIndex(weatherhandler.getCurrLocation())
		self.detailLevelIdx = config.plugins.speedy_OAWeather.detailLevel.getIndex()
		if self.detailFrameActive:
			self.detailFrame.showFrame()
		if self.old_weatherservice != config.plugins.speedy_OAWeather.weatherservice.value:
			callInThread(weatherhandler.reset, callback=self.parseData)
		else:
			self.startRun()

	def exit(self):
		if self.detailFrameActive:
			self.detailFrame.hide()
			self.detailFrameActive = False
		else:
			self.session.deleteDialog(self.detailFrame)
			self.close()


class speedy_OAWeatherFavorites(Screen):
	def __init__(self, session):
		self.skin = weatherhelper.loadSkin("speedy_OAWeatherFavorites")
		Screen.__init__(self, session)
		self.title = f"{MODULE_NAME} – {_('Favorites')}"
		self.newFavList = weatherhelper.favoriteList[:]
		self.addFavorite = False
		self.currindex = 0
		self.searchcity = ""
		self.currFavorite = ("", 0, 0)
		self.returnFavorite = ""
		self["favoriteList"] = List()
		self["headline"] = StaticText(_("Manage your favorites"))
		self["key_red"] = StaticText(_("Delete"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("Edit"))
		self["key_blue"] = StaticText(_("Add"))
		self['actions'] = ActionMap(["OkCancelActions",
									"ColorActions"], {"ok": self.keyOk,
													"red": self.keyRed,
													"green": self.keyGreen,
													"yellow": self.keyYellow,
													"blue": self.keyBlue,
													"cancel": self.keyExit}, -1)
		self.onShown.append(self.onShownFinished)

	def onShownFinished(self):
		self.updateFavoriteList()

	def updateFavoriteList(self):
		skinList = []
		for favorite in self.newFavList:
			weathercity, lon, lat = favorite
			skinList.append((weathercity, f"[lon={lon}, lat={lat}]"))
		self["favoriteList"].updateList(skinList)

	def returnCityname(self, weathercity):
		if weathercity:
			self.searchcity = weathercity
			callInThread(self.citySearch, weathercity)

	def citySearch(self, weathercity):
		services = {"MSN": "msn", "OpenMeteo": "omw", "OpenWeather": "owm"}
		service = services.get(config.plugins.speedy_OAWeather.weatherservice.value, "msn")
		apikey = config.plugins.speedy_OAWeather.apikey.value
		if service == "owm" and len(apikey) < 32:
			self.session.open(MessageBox, text=_("The API key for OpenWeatherMap is not defined or invalid.\nPlease verify your input data.\nOtherwise your settings won't be saved."), type=MessageBox.TYPE_WARNING)
		else:
			WI = Weatherinfo(service, apikey)
			if WI.error:
				print("[speedy_OAWeatherSettingsView] Error in module 'citySearch': %s" % WI.error)
				self.cityChoice((False, _("Error in Weatherinfo"), WI.error))
			else:
				get_citylist = getattr(WI, "get_citylist", None) or WI.getCitylist
				geodataList = get_citylist(weathercity, config.osd.language.value.replace('_', '-').lower(), count=15)
				if WI.error or geodataList is None or len(geodataList) == 0:
					print("[speedy_OAWeatherSettingsView] Error in module 'citySearch': %s" % WI.error)
					self.cityChoice((False, _("Error getting City ID"), _("City '%s' not found! Please try another wording.") % weathercity))
				else:
					cityList = []
					for item in geodataList:
						try:
							cityList.append((item[0], item[1], item[2]))
						except Exception:
							print("[speedy_OAWeatherSettingsView] Error in module 'showMenu': faulty entry in resultlist.")
					self.cityChoice((True, cityList, ""))

	def cityChoice(self, answer):
		if answer[0] is True:
			self.searchcity = ""
			self.session.openWithCallback(self.returnCityChoice, ChoiceBox, titlebartext=_("Select your location"), title="", list=tuple(answer[1]))
		elif answer[0] is False:
			self.session.open(MessageBox, text=answer[2], type=MessageBox.TYPE_WARNING, timeout=3)
			self.session.openWithCallback(self.returnCityname, VirtualKeyBoard, title=_("Weather cityname (at least 3 letters):"), text=self.searchcity)

	def returnCityChoice(self, answer):
		if answer is not None:
			weathercity, lon, lat = answer
			location = (weatherhelper.reduceCityname(weathercity), lon, lat)
			if self.addFavorite:
				self.add2FavList(location)
				self.addFavorite = False
			else:
				self.newFavList[self.currindex] = location
			self.updateFavoriteList()

	def add2FavList(self, newcomer):
		append = True
		newFavList = []
		for favorite in self.newFavList:
			if not weatherhelper.isDifferentLocation(newcomer, favorite):  # newcomer contains new coordinates?
				favorite = favorite if len(favorite[0]) > len(newcomer[0]) else newcomer  # use the one that has more information
				append = False  # so don't append the newcomer
			newFavList.append(favorite)
		if append:
			newFavList.append(newcomer)
		self.newFavList = newFavList

	def keyRed(self):
		current = self["favoriteList"].index
		if self.newFavList and current is not None:
			self.currFavorite = self.newFavList[current]
			weatherLocation = config.plugins.speedy_OAWeather.weatherlocation.value
			if not weatherLocation or weatherhelper.isDifferentLocation(self.currFavorite, weatherLocation):
				msgtxt = _("Do you really want do delete favorite\n'%s'?") % self.currFavorite[0]
				self.session.openWithCallback(self.returnKeyRed, MessageBox, msgtxt, MessageBox.TYPE_YESNO, timeout=10, default=False)
			else:
				msgtxt = _("The favorite '%s' corresponds to the set weather city name and therefore cannot be deleted.") % self.currFavorite[0]
				self.session.open(MessageBox, msgtxt, MessageBox.TYPE_WARNING, timeout=3)

	def returnKeyRed(self, answer):
		if answer is True and self.currFavorite in self.newFavList:
			self.newFavList.remove(self.currFavorite)
			self.updateFavoriteList()

	def keyYellow(self):
		self.currindex = self["favoriteList"].index
		if self.newFavList and self.currindex is not None:
			weathercity = weatherhelper.isolateCityname(self.newFavList[self.currindex][0])
			self.session.openWithCallback(self.returnCityname, VirtualKeyBoard, title=_("Weather cityname (at least 3 letters):"), text=weathercity)

	def keyGreen(self):
		config.plugins.speedy_OAWeather.weatherlocation.setChoices([(x, x[0]) for x in self.newFavList])
		weatherhelper.setFavoriteList(self.newFavList)
		with open(weatherhelper.favoritefile, "wb") as fd:
			dump(self.newFavList, fd, protocol=5)  # Force version 5 to be compatible with python < 3.13
		self.session.open(MessageBox, _("Favorites have been successfully saved!"), MessageBox.TYPE_INFO, timeout=2)

	def keyBlue(self):
		self.addFavorite = True
		self.session.openWithCallback(self.returnCityname, VirtualKeyBoard, title=_("Weather cityname (at least 3 letters):"), text="")

	def keyOk(self):
		current = self["favoriteList"].index
		returnFavorite = self.newFavList[current] if self.newFavList and current is not None else None
		self.checkChanges(returnFavorite)

	def keyExit(self):
		self.checkChanges(None)

	def checkChanges(self, returnFavorite):
		if self.newFavList != weatherhelper.favoriteList:
			self.returnFavorite = returnFavorite
			msgtxt = _("Do you really want do exit without saving your modified favorite list?")
			self.session.openWithCallback(self.returnCheckChanges, MessageBox, msgtxt, MessageBox.TYPE_YESNO, timeout=10, default=False)
		else:
			self.close(returnFavorite)

	def returnCheckChanges(self, answer):
		if answer is True:
			self.close(self.returnFavorite)


weatherhandler = speedy_OAWeatherHandler()
