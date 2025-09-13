import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry


# Ta implementacja Open-meteo została oparta na przykładowej gotowej implementacji dostępnej na stronie https://open-meteo.com/en/docs

# Setup the Open-Meteo API client with cache and retry on error
cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
openmeteo = openmeteo_requests.Client(session = retry_session)

def get_weather_data(latitude, longitude, timezone):
	url = "https://api.open-meteo.com/v1/forecast"
	params = {
		"latitude": latitude,
		"longitude": longitude,
		"daily": ["weather_code", "temperature_2m_max"],
		"hourly": ["temperature_2m"],
		"past_days": 31,
		"forecast_days": 14,
		"timezone": timezone
	}
	weather_code_map = {
		0: "Słonecznie",
		1: "Lekkie zachmurzenie",
		2: "Zachmurzenie",
		3: "Pełne Zachmurzenie",
		45: "Mgła",
		48: "Gęsta mgła",
		51: "Mżawka",
		53: "Mżawka",
		55: "Mżawka",
		56: "Mżawka",
		57: "Mżawka",
		61: "Niewielkie opady",
		63: "Deszcz",
		65: "Ulewa",
		71: "Lekkie opady śniegu",
		73: "Opady śniegu",
		75: "Śnieżyca",
		80: "Przelotne opady",
		81: "Przelotny deszcz",
		82: "Urwanie chmury",
		85: "Przelotny śnieg",
		86: "Przelotna śnieżyca",
		95: "Burza",
		96: "Burza z piorunami",
		99: "Burza z gradem"}

	try:
		# próba pobrania danych
		responses = openmeteo.weather_api(url, params=params)
		response = responses[0]

		# przetwarzanie danych dziennych
		daily = response.Daily()
		daily_weather_code = daily.Variables(0).ValuesAsNumpy()
		daily_temperature_2m_max = daily.Variables(1).ValuesAsNumpy()

		daily_data = {"date": pd.date_range(
			start = pd.to_datetime(daily.Time(), unit = "s", utc = True),
			end = pd.to_datetime(daily.TimeEnd(), unit = "s", utc = True),
			freq = pd.Timedelta(seconds = daily.Interval()),
			inclusive = "left"
		)}


		daily_data["weather_code"] = daily_weather_code
		daily_data["temperature_2m_max"] = daily_temperature_2m_max
		daily_dataframe = pd.DataFrame(data = daily_data)
		daily_dataframe.set_index('date', inplace=True)
		daily_dataframe["weather_desc"] = daily_dataframe["weather_code"].map(weather_code_map)

		# dane godzinowe są "przesunięte" względem dziennych o 1 dzień do przodu ponieważ
		# open-meteo oznacza wyniki dzienne czasem końca doby, a nie jej początkiem.
		# dlatego w celu synchronizacji danych przesuwamy indeks daily_dataframe o 1 do przodu
		daily_dataframe.index = daily_dataframe.index + pd.Timedelta(days=1)

		# przetwarzanie danych godzinowych
		hourly = response.Hourly()
		hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()

		hourly_data = {"date": pd.date_range(
			start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
			end = pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
			freq = pd.Timedelta(seconds = hourly.Interval()),
			inclusive = "left"
		)}

		hourly_data["temperature_2m"] = hourly_temperature_2m

		hourly_dataframe = pd.DataFrame(data = hourly_data)
		hourly_dataframe.set_index('date', inplace=True)

	except Exception as e:
		# jeśli wystąpi wyjątek, utwórz puste DataFrame'y
		daily_dataframe = pd.DataFrame(columns=["weather_code", "temperature_2m_max", "weather_desc"])
		daily_dataframe.index.name = "date"
		hourly_dataframe = pd.DataFrame(columns=["temperature_2m"])
		hourly_dataframe.index.name = "date"
	return daily_dataframe, hourly_dataframe
