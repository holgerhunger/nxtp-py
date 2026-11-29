"""Timezone codes understood by nxtp servers.

Taken from https://github.com/Threetwosevensixseven/nxtp/wiki/Timezone-Codes
A code is a Windows timezone ID with all spaces removed (dots stay, e.g.
"W. Europe Standard Time" -> "W.EuropeStandardTime"). Servers compare
case-insensitively and ignore spaces. GMT, CET and EST are aliases."""

from __future__ import annotations

import difflib

# code -> (description, has DST)
ZONES: dict[str, tuple[str, bool]] = {
    'DatelineStandardTime': ('(UTC-12:00) International Date Line West', False),
    'UTC-11': ('(UTC-11:00) Coordinated Universal Time-11', False),
    'AleutianStandardTime': ('(UTC-10:00) Aleutian Islands', True),
    'HawaiianStandardTime': ('(UTC-10:00) Hawaii', False),
    'MarquesasStandardTime': ('(UTC-09:30) Marquesas Islands', False),
    'AlaskanStandardTime': ('(UTC-09:00) Alaska', True),
    'UTC-09': ('(UTC-09:00) Coordinated Universal Time-09', False),
    'PacificStandardTime(Mexico)': ('(UTC-08:00) Baja California', True),
    'UTC-08': ('(UTC-08:00) Coordinated Universal Time-08', False),
    'PacificStandardTime': ('(UTC-08:00) Pacific Time (US & Canada)', True),
    'USMountainStandardTime': ('(UTC-07:00) Arizona', False),
    'MountainStandardTime(Mexico)': ('(UTC-07:00) Chihuahua, La Paz, Mazatlan', True),
    'MountainStandardTime': ('(UTC-07:00) Mountain Time (US & Canada)', True),
    'CentralAmericaStandardTime': ('(UTC-06:00) Central America', False),
    'CentralStandardTime': ('(UTC-06:00) Central Time (US & Canada)', True),
    'EasterIslandStandardTime': ('(UTC-06:00) Easter Island', True),
    'CentralStandardTime(Mexico)': ('(UTC-06:00) Guadalajara, Mexico City, Monterrey', True),
    'CanadaCentralStandardTime': ('(UTC-06:00) Saskatchewan', False),
    'SAPacificStandardTime': ('(UTC-05:00) Bogota, Lima, Quito, Rio Branco', False),
    'EasternStandardTime(Mexico)': ('(UTC-05:00) Chetumal', True),
    'EasternStandardTime': ('(UTC-05:00) Eastern Time (US & Canada)', True),
    'EST': ('(UTC-05:00) Eastern Time (US & Canada)', True),
    'HaitiStandardTime': ('(UTC-05:00) Haiti', True),
    'CubaStandardTime': ('(UTC-05:00) Havana', True),
    'USEasternStandardTime': ('(UTC-05:00) Indiana (East)', True),
    'TurksAndCaicosStandardTime': ('(UTC-05:00) Turks and Caicos', True),
    'ParaguayStandardTime': ('(UTC-04:00) Asuncion', True),
    'AtlanticStandardTime': ('(UTC-04:00) Atlantic Time (Canada)', True),
    'VenezuelaStandardTime': ('(UTC-04:00) Caracas', True),
    'CentralBrazilianStandardTime': ('(UTC-04:00) Cuiaba', True),
    'SAWesternStandardTime': ('(UTC-04:00) Georgetown, La Paz, Manaus, San Juan', False),
    'PacificSAStandardTime': ('(UTC-04:00) Santiago', True),
    'NewfoundlandStandardTime': ('(UTC-03:30) Newfoundland', True),
    'TocantinsStandardTime': ('(UTC-03:00) Araguaina', True),
    'E.SouthAmericaStandardTime': ('(UTC-03:00) Brasilia', True),
    'SAEasternStandardTime': ('(UTC-03:00) Cayenne, Fortaleza', False),
    'ArgentinaStandardTime': ('(UTC-03:00) City of Buenos Aires', True),
    'GreenlandStandardTime': ('(UTC-03:00) Greenland', True),
    'MontevideoStandardTime': ('(UTC-03:00) Montevideo', True),
    'MagallanesStandardTime': ('(UTC-03:00) Punta Arenas', True),
    'SaintPierreStandardTime': ('(UTC-03:00) Saint Pierre and Miquelon', True),
    'BahiaStandardTime': ('(UTC-03:00) Salvador', True),
    'UTC-02': ('(UTC-02:00) Coordinated Universal Time-02', False),
    'Mid-AtlanticStandardTime': ('(UTC-02:00) Mid-Atlantic - Old', True),
    'AzoresStandardTime': ('(UTC-01:00) Azores', True),
    'CapeVerdeStandardTime': ('(UTC-01:00) Cabo Verde Is.', False),
    'GMT': ('(UTC+00:00) Dublin, Edinburgh, Lisbon, London', True),
    'GMTStandardTime': ('(UTC+00:00) Dublin, Edinburgh, Lisbon, London', True),
    'GreenwichStandardTime': ('(UTC+00:00) Monrovia, Reykjavik', False),
    'W.EuropeStandardTime': ('(UTC+01:00) Amsterdam, Berlin, Bern, Rome, Stockholm, Vienna', True),
    'CentralEuropeStandardTime': ('(UTC+01:00) Belgrade, Bratislava, Budapest, Ljubljana, Prague', True),
    'CET': ('(UTC+01:00) Belgrade, Bratislava, Budapest, Ljubljana, Prague', True),
    'RomanceStandardTime': ('(UTC+01:00) Brussels, Copenhagen, Madrid, Paris', True),
    'MoroccoStandardTime': ('(UTC+01:00) Casablanca', True),
    'SaoTomeStandardTime': ('(UTC+01:00) Sao Tome', True),
    'CentralEuropeanStandardTime': ('(UTC+01:00) Sarajevo, Skopje, Warsaw, Zagreb', True),
    'W.CentralAfricaStandardTime': ('(UTC+01:00) West Central Africa', False),
    'JordanStandardTime': ('(UTC+02:00) Amman', True),
    'GTBStandardTime': ('(UTC+02:00) Athens, Bucharest', True),
    'MiddleEastStandardTime': ('(UTC+02:00) Beirut', True),
    'EgyptStandardTime': ('(UTC+02:00) Cairo', True),
    'E.EuropeStandardTime': ('(UTC+02:00) Chisinau', True),
    'SyriaStandardTime': ('(UTC+02:00) Damascus', True),
    'WestBankStandardTime': ('(UTC+02:00) Gaza, Hebron', True),
    'SouthAfricaStandardTime': ('(UTC+02:00) Harare, Pretoria', False),
    'FLEStandardTime': ('(UTC+02:00) Helsinki, Kyiv, Riga, Sofia, Tallinn, Vilnius', True),
    'IsraelStandardTime': ('(UTC+02:00) Jerusalem', True),
    'KaliningradStandardTime': ('(UTC+02:00) Kaliningrad', True),
    'SudanStandardTime': ('(UTC+02:00) Khartoum', True),
    'LibyaStandardTime': ('(UTC+02:00) Tripoli', True),
    'NamibiaStandardTime': ('(UTC+02:00) Windhoek', True),
    'ArabicStandardTime': ('(UTC+03:00) Baghdad', True),
    'TurkeyStandardTime': ('(UTC+03:00) Istanbul', True),
    'ArabStandardTime': ('(UTC+03:00) Kuwait, Riyadh', False),
    'BelarusStandardTime': ('(UTC+03:00) Minsk', True),
    'RussianStandardTime': ('(UTC+03:00) Moscow, St. Petersburg', True),
    'E.AfricaStandardTime': ('(UTC+03:00) Nairobi', False),
    'IranStandardTime': ('(UTC+03:30) Tehran', True),
    'ArabianStandardTime': ('(UTC+04:00) Abu Dhabi, Muscat', False),
    'AstrakhanStandardTime': ('(UTC+04:00) Astrakhan, Ulyanovsk', True),
    'AzerbaijanStandardTime': ('(UTC+04:00) Baku', True),
    'RussiaTimeZone3': ('(UTC+04:00) Izhevsk, Samara', True),
    'MauritiusStandardTime': ('(UTC+04:00) Port Louis', True),
    'SaratovStandardTime': ('(UTC+04:00) Saratov', True),
    'GeorgianStandardTime': ('(UTC+04:00) Tbilisi', False),
    'VolgogradStandardTime': ('(UTC+04:00) Volgograd', True),
    'CaucasusStandardTime': ('(UTC+04:00) Yerevan', True),
    'AfghanistanStandardTime': ('(UTC+04:30) Kabul', False),
    'WestAsiaStandardTime': ('(UTC+05:00) Ashgabat, Tashkent', False),
    'EkaterinburgStandardTime': ('(UTC+05:00) Ekaterinburg', True),
    'PakistanStandardTime': ('(UTC+05:00) Islamabad, Karachi', True),
    'IndiaStandardTime': ('(UTC+05:30) Chennai, Kolkata, Mumbai, New Delhi', False),
    'SriLankaStandardTime': ('(UTC+05:30) Sri Jayawardenepura', False),
    'NepalStandardTime': ('(UTC+05:45) Kathmandu', False),
    'CentralAsiaStandardTime': ('(UTC+06:00) Astana', False),
    'BangladeshStandardTime': ('(UTC+06:00) Dhaka', True),
    'OmskStandardTime': ('(UTC+06:00) Omsk', True),
    'MyanmarStandardTime': ('(UTC+06:30) Yangon (Rangoon)', False),
    'SEAsiaStandardTime': ('(UTC+07:00) Bangkok, Hanoi, Jakarta', False),
    'AltaiStandardTime': ('(UTC+07:00) Barnaul, Gorno-Altaysk', True),
    'W.MongoliaStandardTime': ('(UTC+07:00) Hovd', True),
    'NorthAsiaStandardTime': ('(UTC+07:00) Krasnoyarsk', True),
    'N.CentralAsiaStandardTime': ('(UTC+07:00) Novosibirsk', True),
    'TomskStandardTime': ('(UTC+07:00) Tomsk', True),
    'ChinaStandardTime': ('(UTC+08:00) Beijing, Chongqing, Hong Kong, Urumqi', False),
    'NorthAsiaEastStandardTime': ('(UTC+08:00) Irkutsk', True),
    'SingaporeStandardTime': ('(UTC+08:00) Kuala Lumpur, Singapore', False),
    'W.AustraliaStandardTime': ('(UTC+08:00) Perth', True),
    'TaipeiStandardTime': ('(UTC+08:00) Taipei', False),
    'UlaanbaatarStandardTime': ('(UTC+08:00) Ulaanbaatar', True),
    'AusCentralW.StandardTime': ('(UTC+08:45) Eucla', False),
    'TransbaikalStandardTime': ('(UTC+09:00) Chita', True),
    'TokyoStandardTime': ('(UTC+09:00) Osaka, Sapporo, Tokyo', False),
    'NorthKoreaStandardTime': ('(UTC+09:00) Pyongyang', True),
    'KoreaStandardTime': ('(UTC+09:00) Seoul', False),
    'YakutskStandardTime': ('(UTC+09:00) Yakutsk', True),
    'Cen.AustraliaStandardTime': ('(UTC+09:30) Adelaide', True),
    'AUSCentralStandardTime': ('(UTC+09:30) Darwin', False),
    'E.AustraliaStandardTime': ('(UTC+10:00) Brisbane', False),
    'AUSEasternStandardTime': ('(UTC+10:00) Canberra, Melbourne, Sydney', True),
    'WestPacificStandardTime': ('(UTC+10:00) Guam, Port Moresby', False),
    'TasmaniaStandardTime': ('(UTC+10:00) Hobart', True),
    'VladivostokStandardTime': ('(UTC+10:00) Vladivostok', True),
    'LordHoweStandardTime': ('(UTC+10:30) Lord Howe Island', True),
    'BougainvilleStandardTime': ('(UTC+11:00) Bougainville Island', True),
    'RussiaTimeZone10': ('(UTC+11:00) Chokurdakh', True),
    'MagadanStandardTime': ('(UTC+11:00) Magadan', True),
    'NorfolkStandardTime': ('(UTC+11:00) Norfolk Island', True),
    'SakhalinStandardTime': ('(UTC+11:00) Sakhalin', True),
    'CentralPacificStandardTime': ('(UTC+11:00) Solomon Is., New Caledonia', False),
    'RussiaTimeZone11': ('(UTC+12:00) Anadyr, Petropavlovsk-Kamchatsky', True),
    'NewZealandStandardTime': ('(UTC+12:00) Auckland, Wellington', True),
    'UTC+12': ('(UTC+12:00) Coordinated Universal Time+12', False),
    'FijiStandardTime': ('(UTC+12:00) Fiji', True),
    'KamchatkaStandardTime': ('(UTC+12:00) Petropavlovsk-Kamchatsky - Old', True),
    'ChathamIslandsStandardTime': ('(UTC+12:45) Chatham Islands', True),
    'UTC+13': ('(UTC+13:00) Coordinated Universal Time+13', False),
    'TongaStandardTime': ("(UTC+13:00) Nuku'alofa", True),
    'SamoaStandardTime': ('(UTC+13:00) Samoa', True),
    'LineIslandsStandardTime': ('(UTC+14:00) Kiritimati Island', False),
}

ALIASES = {"gmt": "GMTStandardTime", "cet": "CentralEuropeStandardTime", "est": "EasternStandardTime"}

_BY_KEY = {code.replace(" ", "").lower(): code for code in ZONES}


def normalize(code: str) -> str:
    """Key the server compares against: spaces removed, lower case."""
    return code.replace(" ", "").strip().lower()


def lookup(code: str) -> str | None:
    """Canonical code for `code` (aliases resolved), or None if unknown. Empty = GMT."""
    key = normalize(code)
    if not key:
        return "GMTStandardTime"
    key = normalize(ALIASES.get(key, key))
    return _BY_KEY.get(key)


def describe(code: str) -> str | None:
    canonical = lookup(code)
    if canonical is None:
        return None
    desc, dst = ZONES[canonical]
    return f"{desc}{', mit Sommerzeit' if dst else ''}"


def suggest(code: str, n: int = 3) -> list[str]:
    """Close matches for an unknown code."""
    key = normalize(code)
    matches = difflib.get_close_matches(key, list(_BY_KEY), n=n, cutoff=0.75)
    return [_BY_KEY[m] for m in matches]
