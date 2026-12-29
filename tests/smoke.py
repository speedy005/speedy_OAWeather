"""Run in a separate Python process with the plugin directory as argument."""
import ast
import importlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch
import xml.etree.ElementTree as ET

root = Path(sys.argv[1]).absolute()
name = "speedy_OAWeather"
if root.parent.name != "Extensions" or root.name != name:
    staging = tempfile.TemporaryDirectory()
    target = Path(staging.name) / "Plugins" / "Extensions" / name
    target.parent.mkdir(parents=True)
    (Path(staging.name) / "Components").symlink_to(root / "Components", target_is_directory=True)
    target.symlink_to(root, target_is_directory=True)
    root = target
sys.path.insert(0, str(root.parents[2]))
sys.dont_write_bytecode = True


class Screen(dict):
    def __init__(self, session, *args, **kwargs):
        self.session = session
        self.onLayoutFinish = []
        self.onShown = []

    close = setTitle = MagicMock()


def field(*args, default=None, choices=None, **kwargs):
    if default is None and choices:
        default = choices[0][0]
    return NS(value=default, default=default, getIndex=lambda: 0, setChoices=MagicMock(), getText=lambda: dict(choices)[default],
              getChoices=lambda: [item[0] for item in choices or []])


for file in root.glob("*.py"):
    for node in ast.parse(file.read_text()).body:
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split('.')[0] in {
                "Components", "Screens", "Plugins", "Tools", "twisted", "enigma"}:
            sys.modules[node.module] = MagicMock()
sys.modules["Screens.Screen"].Screen = sys.modules["Screens.Setup"].Setup = Screen

class Source:
    CHANGED_ALL = 1
    changed = destroy = MagicMock()


class Converter:
    def __init__(self, mode):
        self.mode = mode


class Renderer:
    CHANGED_DEFAULT = 0
    CHANGED_CLEAR = 1


sys.modules["Components.Sources.Source"] = NS(Source=Source)
sys.modules["Components.Converter.Converter"] = NS(Converter=Converter)
sys.modules["Components.Renderer.Renderer"] = NS(Renderer=Renderer)
sys.modules["Components.Element"] = NS(cached=lambda fn: fn)

sys.modules["Components.Language"].language.getLanguage.return_value = "en_GB"
cfg = sys.modules["Components.config"]
class ConfigNothing:
    pass


def no_save(item):
    item.save_disabled = True
    return item


cfg.ConfigNothing = ConfigNothing
cfg.NoSave = no_save
cfg.ConfigSubsection = NS
cfg.ConfigSelection = cfg.ConfigText = cfg.ConfigSelectionNumber = cfg.ConfigYesNo = field
cfg.config = NS(plugins=NS(), misc=NS(firstrun=field(default=False)),
                osd=NS(language=field(default="de_DE")))
dirs = sys.modules["Tools.Directories"]
dirs.SCOPE_PLUGINS = "plugins"


class Descriptor(NS):
    WHERE_EXTENSIONSMENU = 3
    WHERE_SESSIONSTART = 1
    WHERE_PLUGINMENU = 2


sys.modules["Plugins.Plugin"].PluginDescriptor = Descriptor
with tempfile.TemporaryDirectory() as temp:
    dirs.resolveFilename = lambda scope, path="": str((root.parent.parent if scope == "plugins" else Path(temp)) / path)
    p = importlib.import_module("Plugins.Extensions." + name + ".plugin")
    assert Path(p.PLUGINPATH).resolve() == root.resolve()
    assert [d.name for d in p.Plugins()] == [name + " – Update", name, name]
    package = sys.modules[p.__package__]
    expected_version = (root / "VERSION").read_text().strip()
    assert p.__version__ == package.__version__ == expected_version
    assert sys.modules[p.__package__ + ".updater"].__version__ == expected_version
    for code in "ar cs de el en fi fr hu it nl pl ru sk uk zh ua".split():
        sys.modules["Components.Language"].language.getLanguage.return_value = code
        package.localeInit()
        assert package._catalog.info()["language"] == ("uk" if code == "ua" else code)
        title = ET.fromstring(p.weatherhelper.loadSkin(name + "Overview")).get("title")
        assert title == name + " – " + package._("Overview")
    sys.modules["Components.Language"].language.getLanguage.return_value = "en_GB"
    package.localeInit()
    convert = getattr(importlib.import_module("Components.Converter." + name), name)
    render = getattr(importlib.import_module("Components.Renderer." + name + "Pixmap"), name + "Pixmap")
    session = NS(screen={}, open=MagicMock(), openWithCallback=MagicMock())
    session.instantiateDialog = lambda cls: cls(session)
    p.sessionstart(session)
    assert session.screen[name].iconpath == str(root / "Icons")
    settings = getattr(cfg.config.plugins, name)
    for item in ET.parse(root / "setup.xml").iter("item"):
        assert item.text.startswith("config.plugins." + name + ".")
        assert hasattr(settings, item.text.split(".")[-1])
    assert ET.parse(root / "keymap.xml").find("map").get("context") == name + "Actions"
    for skin in root.glob("skin*.xml"):
        screens = ET.parse(skin).findall("screen")
        assert len(screens) == 4
        for screen in screens:
            cls = screen.get("name")
            assert hasattr(p, cls) and p.weatherhelper.loadSkin(cls)
            for widget in screen.iter():
                if widget.tag == "convert" and "Weather" in widget.get("type", ""):
                    assert widget.get("type") == convert.__name__
                    convert(widget.text)
                if "Weather" in widget.get("render", ""):
                    assert widget.get("render") == render.__name__
                pix = widget.get("pixmap", "")
                if pix.startswith("{picpath}"):
                    assert (root / "Images" / pix.split("/", 1)[1]).is_file(), pix
                src = widget.get("source", "")
                if src.startswith("session."):
                    assert src == "session." + name
    h = p.weatherhandler
    setup = p.speedy_OAWeatherSettingsView(session)
    # Exercise the XML path, including the ConfigNothing filter in openATV Setup.
    definition = ET.parse(root / "setup.xml").find("setup")
    assert definition[-1].tag == "item" and definition[-1].get("level") == "0"
    assert definition[-1].get("conditional") is None
    assert settings.onlineUpdate.save_disabled and settings.onlineUpdate.getText() == "OK"
    extension = next(d for d in p.Plugins() if Descriptor.WHERE_EXTENSIONSMENU in d.where)
    for code in "ar cs de el en fi fr hu it nl pl ru sk uk zh".split():
        sys.modules["Components.Language"].language.getLanguage.return_value = code
        package.localeInit()
        for enabled in (False, True):
            settings.enabled.value = enabled
            nodes = definition.iter("item") if enabled else definition.findall("item")
            rows = []
            for node in nodes:
                option = getattr(settings, node.text.split(".")[-1])
                if not isinstance(option, ConfigNothing):
                    rows.append((package._(node.get("text")), option, package._(node.get("description"))))
            assert rows[-1][1] is settings.onlineUpdate
            assert sum(row[1] is settings.onlineUpdate for row in rows) == 1
            assert rows[-1][0] == package._("Online update") and "OK" in rows[-1][2]
            if code == "de":
                assert rows[-1][0] == "Online-Update"
            setup["config"] = NS(getCurrent=lambda: rows[-1])
            session.openWithCallback.reset_mock()
            setup.keySelect()
            session.openWithCallback.assert_called_once()
            opened = session.openWithCallback.call_args.kwargs
            assert [item[1] for item in opened["list"]] == ["check", "backup", "restore"]
            extension.fnc(session)
            assert session.openWithCallback.call_count == 2
            assert session.openWithCallback.call_args.kwargs == opened
    sys.modules["Components.Language"].language.getLanguage.return_value = "en_GB"
    package.localeInit()
    setup.keyBlue()
    session.open.assert_called_with(p.speedy_OAWeatherFavorites)
    for width, height in ((1280, 720), (1920, 1080)):
        p.getDesktop.return_value.size.return_value = NS(width=lambda: width, height=lambda: height)
        xml = ET.fromstring(p.weatherhelper.loadSkin(name + "Overview"))
        assert xml.get("size") == f"{width},{height}"
        for node in xml.iter():
            if node.get("pixmap"):
                assert Path(node.get("pixmap")).is_file()
    overview = p.speedy_OAWeatherOverview(session)
    detail = p.speedy_OAWeatherDetailview(session, h.currLocation)
    p.StaticText.assert_any_call(name + " " + expected_version)
    assert detail.nightSwitch("32", True) == "31"
    assert detail.nightSwitch("31", False) == "32"
    fav = p.speedy_OAWeatherFavorites(session)
    fav.newFavList.append(("Berlin", 13.4, 52.5))
    fav.keyGreen()
    helper = p.speedy_OAWeatherHelper()
    helper.readFavoriteList()
    assert helper.favoriteList[-1][0] == "Berlin"
    h.WI.error = None
    for service, mode in zip(("MSN", "OpenMeteo", "OpenWeather"), ("msn", "omw", "owm")):
        settings.weatherservice.value = service
        h.reset()
        h.WI.set_mode.assert_called_with(mode, "")
        h.WI.start.assert_called_with(geodata=h.currLocation, units="metric",
                                     scheme="de-DE", reduced=True, callback=h.refreshWeatherDataCallback)
    settings.cachedata.value = 30
    data = {"current": {"temperature": 7}}
    h.refreshWeatherDataCallback(data, None)
    h.weatherDict = {}
    h.getCacheData()
    assert h.getData() == data
    overview.startRun()
    assert overview.getCurrentVal("temperature") == 7
    assert settings.weatherlocation.save_forced
    assert helper.getFavoriteIndex(("Berlin", 13.4, 52.5)) == 1
    fav.newFavList.clear()
    assert len(p.weatherhelper.favoriteList) == 2
    settings.weatherservice.value = "MSN"
    for method in ("get_citylist", "getCitylist"):
        lookup = MagicMock(return_value=[("Berlin", 13.4, 52.5)])
        p.Weatherinfo.return_value = NS(error=None, **{method: lookup})
        fav.citySearch("Berlin")
        lookup.assert_called_once_with("Berlin", "de-de", count=15)
        assert session.openWithCallback.call_args.kwargs["list"][0][0] == "Berlin"
    detail.nextDay()
    detail.prevDay()
    detail.dayList = [1, 2]
    detail.updateSkinList = MagicMock()
    detail.updateMoonData = MagicMock()
    detail.nextDay()
    assert detail.currdaydelta == 1
    detail.prevDay()
    assert detail.currdaydelta == 0 and detail.updateSkinList.call_count == 2
    source = session.screen[name]
    h.writeData({"current": {"temp": "5° Grad", "feelsLike": "-2°"}, "tempunit": "Grad",
                 "forecast": {0: {"daySummary0": "5 Grad", "nightSummary0": "−2° Grad",
                                  "minTemp": -2, "maxTemp": "5 °C"}}})
    assert source.getTemperature() == "5 °C" and source.getFeeltemp() == "-2 °C"
    assert source.getMaxMinTemp(1) == "-2 °C / 5 °C"
    assert source.getKeyforDay("nightSummary0", 1) == "−2 °C"
    assert package.temperature(0, "Fahrenheit") == "0 °F"
    assert package.weatherText("5° Grad, 23 °F, 5 °C", "°C") == "5 °C, 23 °F, 5 °C"
    for code in "ar cs de el en fi fr hu it nl pl ru sk uk zh".split():
        sys.modules["Components.Language"].language.getLanguage.return_value = code
        package.localeInit()
        phases = ("New moon", "Waxing crescent", "First quarter", "Waxing gibbous",
                  "Full moon", "Waning gibbous", "Last quarter", "Waning crescent")
        assert len({package._(key) for key in phases}) == 8
        for index, key in enumerate(phases):
            with patch.object(source, "moonPosition", return_value=index / 8):
                for mode in ("moonphase", "moonphasetext"):
                    label = convert(mode)
                    label.source = source
                    assert label.text == source.getMoonPhaseText() == package._(key)
                icon = convert("moonphaseicon")
                icon.source = source
                assert icon.text == source.getMoonPixFilename() == key.lower().replace(" ", "_") + ".png"
                assert Path(icon.iconfilename).name == icon.text
        for phase in ("Day", "Night"):
            label = convert(phase.lower() + "Label,day1")
            label.source = source
            assert label.text == package._(phase)
            assert source.periodLabel(label.mode, 2) == ""
    sys.modules["Components.Language"].language.getLanguage.return_value = "en"
    package.localeInit()
    h.writeData({"current": {"temp": 7, "isNight": True, "yahooCode": "32"}, "tempunit": "°C"})
    temp_label = convert("temperature_current")
    temp_label.source = source
    assert temp_label.text == "7 °C"
    icon = convert("weathericon,current")
    icon.source = source
    assert icon.iconfilename == str(root / "Icons/31.png")
    view = render()
    view.source = icon
    view.instance = MagicMock()
    view.postWidgetCreate(view.instance)
    view.instance.setPixmapFromFile.assert_called_once_with(icon.iconfilename)
    view.changed((view.CHANGED_CLEAR,))
    view.instance.hide.assert_called_once()
    assert source.getValid() == 0
    h.writeData({"current": {"observationPoint": "Berlin, Berlin, DE", "windDirSign": "↓ N",
                             "yahooCode": "32", "temp": 7}, "tempunit": "°C",
                 "forecast": {i: {"maxFeelsLike": 9, "minFeelsLike": 3, "yahooCode": "32"}
                              for i in range(5)}})
    for mode, expected in (("citycountry", "Berlin, DE"), ("winddirsign", "↓ N"),
                           ("feelslike_max,day1", "9 °C"), ("feelslike_min,day1", "3 °C")):
        label = convert(mode)
        label.source = source
        assert label.text == expected
    settings.debug.value = True
    label = convert("temperature_current")
    label.source = source
    assert label.getText() == "7 °C"
    settings.debug.value = False
    for skin in root.glob("skin*.xml"):
        for node in ET.parse(skin).iter("convert"):
            if node.get("type") == name:
                label = convert(node.text)
                label.source = source
                if label.mode in ("weathericon", "moonphaseicon", "logo"):
                    assert Path(label.iconfilename).is_file()
                else:
                    assert label.text is not None
    h.setCurrLocation(None)
    h.getCacheData()
    assert not source.data and h.getValid() == source.getValid() == 2
    source.destroy()
    assert not h.onUpdate
    print("OK", root)
