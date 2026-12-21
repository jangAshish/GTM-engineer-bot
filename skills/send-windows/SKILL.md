---
name: send-windows
description: >-
  Reference for the note step. Turns a person's location into an IANA time zone
  name and gives the default send window, Tue to Thu, 12:00 to 16:00 in the
  person's own time. The engine sends nothing; the window tells the person who
  sends when to do it.
---
# Send windows: the person's own time zone

## When to use
- In the note step, to fill `send_window` in its answer.
- Any time a bot needs a person's time zone from a city, a state or a country.

## What you get
- The default window and how to pick the zone.
- A table from common places to IANA time zone names.

## Tools
- None beyond this page. The Google Sheet gives you the person's `location` (tab People) and the firm's
  `hq_country` (tab Companies, or the answer of step `resolve:<domain>` in tab Steps).

## Steps
1. Take the person's own location (city, then state or region, then country).
2. If it is empty, says only "Remote", or the person is made up (sample), use the firm's head office country.
3. Find the place in the table below. A city beats a state, and a state beats a country.
4. A country with several zones and no city or state: use the default the table gives for that country.
5. A place that is not in the table: use the IANA zone of that country's capital, written as Region/City
   (for example "Europe/Vienna"). Still unsure: use the firm's head office country's entry.
6. Watch for places with the same name in two countries (list at the end). Decide by the country.
7. Copy the IANA name exactly, capitals and underscores included.

## Answer
```json
{"tz": "Europe/London", "days": "Tue-Thu", "hours": "12:00-16:00"}
```
- Only `tz` changes. `days` is always "Tue-Thu" and `hours` always "12:00-16:00", in the person's own time
  (never India time), unless the coordinator changes the default on this page.
- The window names days and hours, never a date. The person who sends picks the date and skips public holidays in
  the person's country and any quiet period (today: nothing reaches a real buyer before Mon 4 Jan 2027).

## Rules
- Always an IANA name like "Europe/London". Never an abbreviation (EST, CET, GMT, IST: IST can mean India, Ireland
  or Israel) and never a fixed offset (UTC+1, GMT-5). IANA names follow daylight saving by themselves.
- Tue to Thu is inside the working week everywhere in this table, including countries whose week runs Sunday to
  Thursday (Saudi Arabia, Israel).
- Never guess a location from a person's name. Only from a page or the record.
- Why this window: the hours are the team's own practice since 15 Dec (12:00 to 16:00 in the person's time zone,
  agreed with Sudha); Tue to Thu avoids crowded Mondays and quiet Fridays. Evidence: Weak (no accept rates of our own
  yet). A person changes it once our own accept rates are in.

## Table

### United Kingdom, Ireland and the Crown Dependencies
| Place | tz |
|---|---|
| United Kingdom: England, Scotland, Wales, Northern Ireland; London, Manchester, Birmingham, Leeds, Liverpool, Bristol, Sheffield, Newcastle, Nottingham, Leicester, Reading, Cambridge, Oxford, Edinburgh, Glasgow, Aberdeen, Cardiff, Belfast | Europe/London |
| Ireland: Dublin, Cork, Galway, Limerick | Europe/Dublin |
| Jersey (St Helier) | Europe/Jersey |
| Guernsey (St Peter Port) | Europe/Guernsey |
| Isle of Man (Douglas) | Europe/Isle_of_Man |
| Gibraltar | Europe/Gibraltar |

### Europe
| Place | tz |
|---|---|
| Netherlands: Amsterdam, Rotterdam, The Hague, Utrecht | Europe/Amsterdam |
| Belgium: Brussels, Antwerp | Europe/Brussels |
| Luxembourg | Europe/Luxembourg |
| France: Paris, Lyon | Europe/Paris |
| Germany: Frankfurt, Berlin, Munich, Hamburg, Dusseldorf | Europe/Berlin |
| Switzerland: Zurich, Geneva, Basel | Europe/Zurich |
| Liechtenstein | Europe/Vaduz |
| Austria: Vienna | Europe/Vienna |
| Italy: Milan, Rome | Europe/Rome |
| Spain: Madrid, Barcelona | Europe/Madrid |
| Portugal: Lisbon, Porto | Europe/Lisbon |
| Denmark: Copenhagen | Europe/Copenhagen |
| Sweden: Stockholm, Gothenburg | Europe/Stockholm |
| Norway: Oslo | Europe/Oslo |
| Finland: Helsinki | Europe/Helsinki |
| Iceland: Reykjavik | Atlantic/Reykjavik |
| Poland: Warsaw, Krakow, Wroclaw | Europe/Warsaw |
| Czechia: Prague | Europe/Prague |
| Hungary: Budapest | Europe/Budapest |
| Romania: Bucharest | Europe/Bucharest |
| Bulgaria: Sofia | Europe/Sofia |
| Greece: Athens | Europe/Athens |
| Cyprus: Nicosia, Limassol | Asia/Nicosia |
| Malta | Europe/Malta |
| Estonia / Latvia / Lithuania | Europe/Tallinn / Europe/Riga / Europe/Vilnius |
| Monaco | Europe/Monaco |
| Turkey: Istanbul | Europe/Istanbul |

### Middle East and Africa
| Place | tz |
|---|---|
| United Arab Emirates: Dubai, Abu Dhabi | Asia/Dubai |
| Saudi Arabia: Riyadh, Jeddah | Asia/Riyadh |
| Qatar: Doha | Asia/Qatar |
| Bahrain: Manama | Asia/Bahrain |
| Kuwait | Asia/Kuwait |
| Oman: Muscat | Asia/Muscat |
| Israel: Tel Aviv, Jerusalem | Asia/Jerusalem |
| Egypt: Cairo | Africa/Cairo |
| South Africa: Johannesburg, Cape Town | Africa/Johannesburg |
| Kenya: Nairobi | Africa/Nairobi |
| Nigeria: Lagos | Africa/Lagos |
| Mauritius: Port Louis, Ebene | Indian/Mauritius |

### Asia and the Pacific
| Place | tz |
|---|---|
| India: Bengaluru, Mumbai, Delhi, Gurugram, Noida, Hyderabad, Chennai, Pune, Kolkata | Asia/Kolkata |
| Sri Lanka: Colombo | Asia/Colombo |
| Pakistan: Karachi, Lahore | Asia/Karachi |
| Bangladesh: Dhaka | Asia/Dhaka |
| Philippines: Manila, Makati, Taguig, Cebu, Davao | Asia/Manila |
| Singapore | Asia/Singapore |
| Malaysia: Kuala Lumpur | Asia/Kuala_Lumpur |
| Indonesia: Jakarta (the default for Indonesia) | Asia/Jakarta |
| Thailand: Bangkok | Asia/Bangkok |
| Vietnam: Ho Chi Minh City, Hanoi | Asia/Ho_Chi_Minh |
| Hong Kong | Asia/Hong_Kong |
| China (mainland): Shanghai, Beijing, Shenzhen | Asia/Shanghai |
| Taiwan: Taipei | Asia/Taipei |
| Japan: Tokyo, Osaka | Asia/Tokyo |
| South Korea: Seoul | Asia/Seoul |
| Australia: Sydney, Canberra (the default for Australia) | Australia/Sydney |
| Australia: Melbourne | Australia/Melbourne |
| Australia: Brisbane (no daylight saving) | Australia/Brisbane |
| Australia: Adelaide | Australia/Adelaide |
| Australia: Perth | Australia/Perth |
| Australia: Hobart | Australia/Hobart |
| Australia: Darwin | Australia/Darwin |
| New Zealand: Auckland, Wellington, Christchurch | Pacific/Auckland |

### United States (only "United States" or "USA": America/New_York)
| Place | tz |
|---|---|
| Eastern cities: New York, Boston, Philadelphia, Washington DC, Baltimore, Pittsburgh, Atlanta, Miami, Tampa, Orlando, Jacksonville, Charlotte, Raleigh, Richmond, Hartford, Stamford, Providence, Columbus, Cleveland, Cincinnati, Detroit, Indianapolis, Louisville | America/New_York |
| Eastern states: Connecticut, Delaware, District of Columbia, Florida (most), Georgia, Indiana (most), Kentucky (east), Maine, Maryland, Massachusetts, Michigan (most), New Hampshire, New Jersey, New York, North Carolina, Ohio, Pennsylvania, Rhode Island, South Carolina, Vermont, Virginia, West Virginia | America/New_York |
| Central cities: Chicago, Dallas, Fort Worth, Houston, Austin, San Antonio, Minneapolis, St Louis, Kansas City, Milwaukee, Nashville, Memphis, New Orleans, Oklahoma City, Omaha, Des Moines, Birmingham (Alabama) | America/Chicago |
| Central states: Alabama, Arkansas, Illinois, Iowa, Kansas (most), Louisiana, Minnesota, Mississippi, Missouri, Nebraska (most), North Dakota (most), Oklahoma, South Dakota (east), Tennessee (most), Texas (most), Wisconsin | America/Chicago |
| Mountain: Denver, Boulder, Salt Lake City, Albuquerque, Boise, El Paso; Colorado, Montana, New Mexico, Utah, Wyoming, Idaho (south) | America/Denver |
| Arizona: Phoenix, Scottsdale, Tempe, Tucson (no daylight saving) | America/Phoenix |
| Pacific: Los Angeles, San Francisco, San Jose, Palo Alto, San Diego, Sacramento, Seattle, Portland (Oregon), Las Vegas; California, Washington, Oregon (most), Nevada | America/Los_Angeles |
| Alaska: Anchorage | America/Anchorage |
| Hawaii: Honolulu | Pacific/Honolulu |

### Canada, the Caribbean and Latin America
| Place | tz |
|---|---|
| Canada: Toronto, Ottawa, Montreal, Quebec City (the default for Canada) | America/Toronto |
| Canada: Vancouver, Victoria | America/Vancouver |
| Canada: Calgary, Edmonton | America/Edmonton |
| Canada: Winnipeg | America/Winnipeg |
| Canada: Regina, Saskatoon | America/Regina |
| Canada: Halifax | America/Halifax |
| Canada: St John's | America/St_Johns |
| Bermuda (Hamilton) | Atlantic/Bermuda |
| Cayman Islands (George Town) | America/Cayman |
| Bahamas (Nassau) | America/Nassau |
| British Virgin Islands (Road Town) | America/Tortola |
| Puerto Rico (San Juan) | America/Puerto_Rico |
| Mexico: Mexico City, Monterrey, Guadalajara (the default for Mexico) | America/Mexico_City |
| Brazil: Sao Paulo, Rio de Janeiro (the default for Brazil) | America/Sao_Paulo |
| Argentina: Buenos Aires | America/Argentina/Buenos_Aires |
| Chile: Santiago | America/Santiago |
| Colombia: Bogota | America/Bogota |
| Peru: Lima | America/Lima |

### Same name, different place (decide by the country)
- Birmingham: England (Europe/London) or Alabama (America/Chicago).
- Cambridge: England (Europe/London) or Massachusetts (America/New_York).
- Manchester: England (Europe/London) or New Hampshire (America/New_York).
- London: England (Europe/London) or Ontario (America/Toronto).
- Perth: Western Australia (Australia/Perth) or Scotland (Europe/London).
- Portland: Oregon (America/Los_Angeles) or Maine (America/New_York).
- Richmond: Virginia (America/New_York), British Columbia (America/Vancouver) or London (Europe/London).
- Hamilton: Bermuda (Atlantic/Bermuda), Ontario (America/Toronto) or New Zealand (Pacific/Auckland).

## Examples (made-up people and firms)
Good. Rowan (sample), Operations Manager at Quillmere Brokers; the firm's head office country is "United Kingdom":
```json
{"tz": "Europe/London", "days": "Tue-Thu", "hours": "12:00-16:00"}
```

Bad. Same person:
```json
{"tz": "GMT", "days": "Mon-Fri", "hours": "13:30-17:00"}
```
Why it's bad: "GMT" is an abbreviation that ignores British Summer Time; the days and hours were changed from the
default; and 13:30 to 17:00 is India time, not the person's own.
