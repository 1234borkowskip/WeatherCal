import weather as wr
import pandas as pd
from tkinter import *
from tkcalendar import Calendar
from tkinter import messagebox, scrolledtext
from PIL import ImageTk, Image
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter
import matplotlib.patheffects as path_effects
import matplotlib.dates as mdates
import io
import dropbox
from dropbox.exceptions import ApiError
import json
import datetime


# tworzymy główne okno aplikacji
root = Tk()
root.title("WeatherCal")
root.geometry('1020x754')
root.configure(background='white')
root.resizable(False, False)
root.protocol("WM_DELETE_WINDOW", lambda: None)


dropboxkeypath = "dropbox_key.json"
with open(dropboxkeypath, 'r') as key:
    DROPBOX_KEY = json.load(key)

# konfiguracja API dropboxa
APP_KEY = DROPBOX_KEY['APP_KEY']
APP_SECRET = DROPBOX_KEY['APP_SECRET']
REFRESH_TOKEN = DROPBOX_KEY['REFRESH_TOKEN']
DROPBOX_NOTE_FOLDER = "/notatki/"
DROPBOX_CONFIG = "/config/config.json"
LOCAL_CONFIG = "config.json"


dbx = dropbox.Dropbox(
    oauth2_refresh_token=REFRESH_TOKEN,
    app_key=APP_KEY,
    app_secret=APP_SECRET
)

# wczytujemy plik config z dropboxa, jeżeli go nie ma, przesyłamy lokalny
try:
    metadata, res = dbx.files_download(DROPBOX_CONFIG)
    config = json.loads(res.content.decode("utf-8"))
except dropbox.exceptions.ApiError as e:
    with open(LOCAL_CONFIG, 'rb') as f:
        dbx.files_upload(
            f.read(),
            DROPBOX_CONFIG,
            mode=dropbox.files.WriteMode("overwrite")
        )
    metadata, res = dbx.files_download(DROPBOX_CONFIG)
    config = json.loads(res.content.decode("utf-8"))

# wczytujemy dane z configu (nazwa miasta,współrzędne i dla którego miasta wczytujemy pogode)
cities = config["cities"]
currentCity = config["currentCity"]
city_data = cities[currentCity]
cityName = city_data["cityName"]
latitude = city_data["latitude"]
longitude = city_data["longitude"]
timezone = city_data["timezone"]

# wczytujemy dane pogodowe z open-meteo
# daily dataframe = temperatura maksymalna i typ pogody, hourly_dataframe = temperatury dla godzin do wykresu
daily_dataframe, hourly_dataframe = wr.get_weather_data(latitude, longitude, timezone)

# funkcja nazywająca pliki w folderze "notatki" na dropboxie
# Dla przykładu: dla 30 lipca funkcja zwraca nazwę pliku "2025-07-30.txt"
def return_filename(date):
    return date + ".txt"

# funkcja pobierająca notatke dla danej daty
def download_note(date):
    filename = return_filename(date)  #ustawiamy nazwę pliku notatki i ścieżke
    dropbox_path = DROPBOX_NOTE_FOLDER + filename
    try:  #jeżeli notatka istnieje zwracamy treść
        metadata, res = dbx.files_download(dropbox_path)
        return res.content.decode("utf-8")
    except ApiError as e: #jeżeli notatka nie istnieje, pusta notatka
        if isinstance(e.error, dropbox.files.DownloadError):
            return ""
        raise

# funkcja nadpisująca edytowaną notatkę w chmurze
def upload_note(date, content):
    filename = return_filename(date)  # ustawiamy nazwę pliku notatki i ścieżke
    dropbox_path = DROPBOX_NOTE_FOLDER + filename
    dbx.files_upload(content.encode("utf-8"), dropbox_path, mode=dropbox.files.WriteMode.overwrite)

#funkcja tworząca okno edycji notatek
def editwindow(current_date, current_note, textlabel):
    edit_window = Toplevel()
    edit_window.geometry('488x300')
    edit_window.resizable(False, False)
    edit_window.title(f"Edytuj notatkę - {current_date}")
    editframe = Frame(edit_window)
    editframe.pack(fill='both', expand=True)
    editLabel = Label(editframe, text="Edytuj notatki", font="Arial 30")
    editLabel.pack()
    notetext = scrolledtext.ScrolledText(editframe, wrap=WORD, font="Arial 12", height=12)
    notetext.insert("1.0", current_note)
    notetext.pack(fill='both', expand=True)
    buttonframe = Frame(editframe)
    buttonframe.pack(side='bottom')

    # funkcja zapisująca notatki w chmurze dropbox
    def save_note():
        newcontent = notetext.get("1.0", END).strip() # pobieramy tekst notatki z pola tekstowego
        tagdate = datetime.datetime.strptime(current_date, "%Y-%m-%d").date()
        try:
            if newcontent == "": # jeżeli notatka jest pusta, usuwamy tag i próbujemy usunąć notatke z dropboxa
                events = calendar.get_calevents(date=tagdate)
                for ev_id in events:
                    calendar.calevent_remove(ev_id)
                dropboxpath = DROPBOX_NOTE_FOLDER + current_date + ".txt"
                try:
                    dbx.files_delete(dropboxpath)
                except dropbox.exceptions.ApiError as e:
                    pass
                textlabel.config(text="[Brak notatki]")
            else: # jeżeli notatka zawiera tekst, dodajemy notatke na dropbox i dodajemy tag w kalendarzu
                upload_note(current_date,newcontent)
                events = calendar.get_calevents(date=tagdate)
                for ev_id in events:
                    calendar.calevent_remove(ev_id)
                calendar.calevent_create(tagdate, "Notatka", tags='has_note')
                textlabel.config(text=newcontent)

            edit_window.destroy()
            messagebox.showinfo("Sukces", "Notatka została zapisana!")
        except Exception as e:
            messagebox.showerror("Błąd", f"Nie udało się zapisać notatki: {e}")

    Button(buttonframe, text="Zapisz", command=save_note, width=20).pack(side='left')
    Button(buttonframe, text="Anuluj", command=edit_window.destroy, width=20).pack(side="left")

# funkcja tworząca tagi w kalendarzu dla danych miesięcy
def calendar_note_tags(event):
    try:
        calendar.calevent_remove('all') # usuwamy wszystkie tagi z kalendarza
        month, year = calendar.get_displayed_month() # wczytujemy wszystkie pliki z folderu
        date = f"{year}-{month:02d}"
        entries = dbx.files_list_folder(DROPBOX_NOTE_FOLDER).entries
        for entry in entries: # pętla sprawdzająca czy plik z notatką istnieje
            if (isinstance(entry, dropbox.files.FileMetadata) and entry.name.startswith(date) and entry.name.endswith(".txt")):
                note = entry.name.replace(".txt", "")
                tag = datetime.datetime.strptime(note, "%Y-%m-%d").date()
                try: # jeżeli rok i miesiąc się zgadza, tworzymy tag w kalendarzu
                    if tag.year == year and tag.month == month:
                       calendar.calevent_create(tag, "Notatka", tags='has_note')
                except Exception:
                    continue
        calendar._display_calendar() # resetujemy kalendarz
        #z jakiegoś powodu bez restartu eventy w kalendarzu nie do końca się usuwały
    except Exception as e:
        pass

# funkcje zamiany współrzędnych z formatu dziesiętnego na format stopni i minut
def return_latitude(latitude):
    if latitude >= 0:
        direction = 'N'
    else:
        direction = 'S'
    abslatitude = abs(latitude)
    degrees = int(abslatitude)
    minutes = int(round((abslatitude - degrees) * 60))
    return f"{degrees}°{minutes}′{direction}"

def return_longitude(longitude):
    if longitude >= 0:
        direction = 'E'
    else:
        direction = 'W'
    abslongitude = abs(longitude)
    degrees = int(abslongitude)
    minutes = int(round((abslongitude - degrees) * 60))
    return f"{degrees}°{minutes}′{direction}"


# funkcja tworząca okno dodawania miast
def add_city():
    addcity_window = Toplevel(root)
    addcity_window.geometry("400x400")
    addcity_window.resizable(False, False)
    addcity_frame = Frame(addcity_window)
    addcity_frame.pack(expand=True)
    addcityLabel = Label(addcity_frame,
                         text="Dodaj nowe miasto", font="Arial 30")
    addcityLabel.pack()
    citylabel = Label(addcity_frame,
                      text="Nazwa miejscowości", font=("Arial", 15))
    citylabel.pack()
    city_name = Entry(addcity_frame)
    city_name.pack()
    latlabel = Label(addcity_frame,
                     text="Szerokość geograficzna (N/S)", font=("Arial", 15))
    latlabel.pack()
    lat = Entry(addcity_frame)
    lat.pack()
    lonlabel = Label(addcity_frame,
                     text="Wysokość geograficzna (E/W)", font=("Arial", 15))
    lonlabel.pack()
    lon = Entry(addcity_frame)
    lon.pack()
    timezonelabel = Label(addcity_frame,
                          text="Strefa czasowa (GMT±)", font=("Arial", 15))
    timezonelabel.pack()
    tz = Entry(addcity_frame)
    tz.pack()
    # funkcja dodająca do configu miasto według danych wpisanych w pola tekstowe
    def save_city():
        getname = city_name.get()
        getlat = lat.get()
        getlon = lon.get()
        gettz = tz.get()
        try:
            if city_name == '':
                raise ValueError("Nazwa miejscowości nie może być pusta.")
            getlat, getlon, gettz = float(getlat), float(getlon), int(gettz)
            if not -12 <= gettz <= 14:
                raise ValueError("Strefa czasowa musi być między -12 a 14.")
        except ValueError as e:
            messagebox.showerror("Błąd", str(e))
            return
        cities[getname] = {
            "cityName": getname,
            "latitude": getlat,
            "longitude": getlon,
            "timezone": f"GMT{gettz:+}"
        }
        config["cities"] = cities
        dbx.files_upload(
            json.dumps(config, indent=2, ensure_ascii=False).encode("utf-8"),
            DROPBOX_CONFIG,
            mode=dropbox.files.WriteMode.overwrite
        )
        addcity_window.destroy()
        messagebox.showinfo("Sukces", "Miasto zostało zapisane!")

    Button(addcity_frame, text="Zapisz", command=save_city, width=20).pack(pady=10)
    Button(addcity_frame, text="Anuluj", command=addcity_window.destroy, width=20).pack(pady=10)

#funkcja tworząca okno zmiany miasta
def change_city():
    metadata, res = dbx.files_download(DROPBOX_CONFIG)
    config = json.loads(res.content.decode("utf-8"))
    cities = config["cities"]
    changecity_window = Toplevel(root)
    changecity_window.geometry("400x400")
    changecity_window.resizable(False, False)
    changecity_frame = Frame(changecity_window)
    changecity_frame.pack(expand=True)
    changecityLabel = Label(changecity_frame, text="Zmień miasto", font="Arial 30")
    changecityLabel.pack()
    list_frame = Frame(changecity_frame)
    list_frame.pack(expand=True, fill="both")
    changecity_list = Listbox(list_frame, selectmode=SINGLE)
    changecity_list.pack(side='left', fill='both', expand=True)
    changecity_scroll = Scrollbar(list_frame, orient='vertical', command=changecity_list.yview)
    changecity_scroll.pack(side='right', fill='y')
    changecity_list.config(yscrollcommand=changecity_scroll.set)

    for i, city in enumerate(cities.keys()):
        changecity_list.insert(END, city)
        if city == currentCity:
            changecity_list.select_set(i)
            changecity_list.see(i)

            # funkcja zmieniająca wartość "currentCity" w pliku config.json
    def set_city():
        selected_city = changecity_list.curselection()
        new_city = changecity_list.get(selected_city)
        if new_city == currentCity:
            return
        config["currentCity"] = new_city
        dbx.files_upload(
            json.dumps(config, indent=2, ensure_ascii=False).encode("utf-8"),
            DROPBOX_CONFIG,
            mode=dropbox.files.WriteMode.overwrite
        )
        changecity_window.destroy()
        messagebox.showinfo("Sukces", "Dane zostaną zaktualizowane po ponownym uruchomieniu aplikacji.")
    Button(changecity_frame, text="Zmień", command=set_city, width=20).pack(pady=10)
    Button(changecity_frame, text="Anuluj", command=changecity_window.destroy, width=20).pack(pady=10)



# frame dla podstawowych informacji
infocanvas = Canvas(root, height=400, width=491)
infocanvas.place(x=-2, y=131)


# frame dla kalendarza
calframe = Frame(root, width=256, height=768)
calframe.place(x=0, y=0)

# ustawiamy kalendarz tkcalendar
calendar = Calendar(calframe,
                    font="Arial 20",
                    locale="pl_PL",
                    selectmode='day',
                    date_pattern='yyyy-mm-dd')
calendar.style.theme_use('alt')
calendar.pack(fill='both', expand=True)
calendar.tag_config('has_note', background='red', foreground='white')
calendar_note_tags(calendar)



# frame dla opcji
setcanvas = Canvas(root, height=213, width=491)
setcanvas.place(x=-2, y=534)
add_city = Button(setcanvas, text="Dodaj Miasto",
                  width=30, font="Arial 20",
                  command=add_city)
add_city.pack(padx= 2, pady=8)
change_city = Button(setcanvas, text="Zmień Miasto",
                     width=30, font="Arial 20",
                     command=change_city)
change_city.pack(pady=8)
quitapp = Button(setcanvas, text="Zamknij",
                 width=30, font="Arial 20",
                 command=root.quit)
quitapp.pack(pady=8)

# frame z informacjami dla danego dnia
dayframe = Frame(root, width=512, height=740, background='blue')
dayframe.place(x=500, y=0)

# canvas z temperaturą, miastem, i datą
weathercanvas = Canvas(dayframe, height=127, width=512)

# canvas z notatkami
notecanvas = Canvas(dayframe, height=400, width=512)

# frame z wykresem temperatur
plotcanvas = Canvas(dayframe, height=213, width=512)


weathercanvas.pack(fill='x')
notecanvas.pack(fill='x', expand=True)
plotcanvas.pack(fill='both', expand=True)

# mapujemy grafiki dla poszczególnych typów pogody

slonce_bg = {
    "weatherbg": "images/slonce/slonce_01.png",
    "notebg": "images/slonce/slonce_02.png",
    "plotbg": "images/slonce/slonce_03.png"
}
czesc_zachmur_bg = {
    "weatherbg": "images/czesczachmur/czesczachmur_01.png",
    "notebg": "images/czesczachmur/czesczachmur_02.png",
    "plotbg": "images/czesczachmur/czesczachmur_03.png"
}
zachmur_bg = {
    "weatherbg": "images/zachmur/zachmur_01.png",
    "notebg": "images/zachmur/zachmur_02.png",
    "plotbg": "images/zachmur/zachmur_03.png"
}
mgla_bg = {
    "weatherbg": "images/mgla/mgla_01.png",
    "notebg": "images/mgla/mgla_02.png",
    "plotbg": "images/mgla/mgla_03.png"
}
mzawka_bg = {
    "weatherbg": "images/mzawka/mzawka_01.png",
    "notebg": "images/mzawka/mzawka_02.png",
    "plotbg": "images/mzawka/mzawka_03.png"
}
deszcz_bg = {
    "weatherbg": "images/deszcz/deszcz_01.png",
    "notebg": "images/deszcz/deszcz_02.png",
    "plotbg": "images/deszcz/deszcz_03.png"
}
snieg_bg = {
    "weatherbg": "images/snieg/snieg_01.png",
    "notebg": "images/snieg/snieg_02.png",
    "plotbg": "images/snieg/snieg_03.png"
}
burza_bg = {
    "weatherbg": "images/burza/burza_01.png",
    "notebg": "images/burza/burza_02.png",
    "plotbg": "images/burza/burza_03.png"
}


weather_type_bg = {
    0: slonce_bg,
    1: czesc_zachmur_bg,
    2: zachmur_bg, 3: zachmur_bg,
    45: mgla_bg, 48: mgla_bg,
    51: mzawka_bg, 53: mzawka_bg, 55: mzawka_bg, 56: mzawka_bg, 57: mzawka_bg, 61: mzawka_bg,
    63: deszcz_bg, 65: deszcz_bg,
    71: snieg_bg, 73: snieg_bg, 75: snieg_bg,
    80: deszcz_bg, 81: deszcz_bg, 82: deszcz_bg,
    85: snieg_bg, 86: snieg_bg,
    95: burza_bg, 96: burza_bg, 99: burza_bg
}


# funkcja ustawienia tła dla odpowiedniego typu pogody
def set_background(canvas, bg):
    canvas.delete("all")
    canvas.create_image(0,0, image=bg, anchor="nw")
    canvas.bg = bg


# funkcja tworząca wykres godzinowych temperatur dla wybranego dnia
def create_temp_plot(dataframe, selectedday, canvas, plotbg):
    # usuwanie poprzedniego wykresu
    canvas.delete("all")

    bg_pil = Image.open(plotbg).convert("RGBA")

    #importujemy dane z dataframe Hourly. Zmieniamy typ str na typ datetime.date
    date = pd.to_datetime(selectedday).date()
    #wyciągamy część dzienną z indeksu i tworzymy maskę logiczną tego samego dnia co selectedday
    mask = dataframe.index.date == date
    #gotowy dataframe dla wykresu
    plot_data = dataframe.loc[mask]

    fig, ax = plt.subplots(figsize=(5.12, 2.13), dpi=100)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor('none')

    text_effect = [path_effects.Stroke(linewidth=1.5, foreground='black'),
                   path_effects.Normal()]

    # jeżeli dla wybranego dnia istnieją dane tworzymy wykres.
    if not plot_data.empty:
        x = plot_data.index
        y = plot_data["temperature_2m"]
        ax.plot(x, y, linestyle='-', color='red', linewidth=3)
        for xi, yi in zip(x, y):
            txt = ax.text(xi, yi, f"{yi:.0f}°", color='white', fontsize=8,
                          ha='center', va='center')
            txt.set_path_effects(text_effect)
        title = ax.set_title(f"Temperatura dla: {date.strftime('%Y-%m-%d')}", fontsize=12, color='white')
        title.set_path_effects(text_effect)
        ylabel = ax.set_ylabel("Temperatura", fontsize=10, color='white')
        ylabel.set_path_effects(text_effect)
        xlabel = ax.set_xlabel("Godzina", fontsize=10, color='white')
        xlabel.set_path_effects(text_effect)
        ax.tick_params(axis='x', colors='white', labelsize=8)
        ax.tick_params(axis='y', colors='white', labelsize=8)

        ax.xaxis.set_major_formatter(DateFormatter('%H:%M'))
        ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
        ax.grid(True)
    else: # jeżeli dla wybranego dnia nie ma danych
        nodata = ax.text(0.5, 0.5, 'Brak danych', ha='center', va='center', color='white',
                         transform=ax.transAxes, fontsize=50)
        nodata.set_path_effects(text_effect)
        ax.set_axis_off()

    fig.tight_layout()

    # zapisujemy wykres jako plik png
    buf = io.BytesIO()
    fig.savefig(buf, format='png', transparent=True)
    buf.seek(0)

    # łączymy tło pogodowe dla wykresu z wykresem

    plot_img = Image.open(buf).convert("RGBA")
    combined = Image.alpha_composite(bg_pil, plot_img)

    finalimage = ImageTk.PhotoImage(combined)

    canvas.image = finalimage  #trzymamy referencje
    canvas.create_image(0, 0, image=finalimage, anchor='nw')



# główna funkcja wyświetlająca dane dla wybranego w kalendarzu dnia
def update_display(event):
    #usuwamy stare dane
    for canvas in (weathercanvas, notecanvas):
        canvas.delete("all")

    # data którą wybraliśmy na kalendarzu
    selecteddate = calendar.get_date()

    # sprawdzamy typ pogody i ładujemy odpowiednie tła
    try:
        weather_code = daily_dataframe.loc[selecteddate]["weather_code"].iloc[0]
        weather_codes = weather_type_bg.get(weather_code)
        weatherbg = weather_codes["weatherbg"]
        setweatherbg = PhotoImage(file=weatherbg)
        notebg = weather_codes["notebg"]
        setnotebg = PhotoImage(file=notebg)
        plotbg = weather_codes["plotbg"]
    except (KeyError, IndexError):
        setweatherbg = PhotoImage(file="images/nodata/nodata_01.png")
        setnotebg = PhotoImage(file="images/nodata/nodata_02.png")
        plotbg = "images/nodata/nodata_03.png"


    # wyświetlanie danych dla infocanvas
    set_background(infocanvas, setnotebg)
    set_background(setcanvas, PhotoImage(file=plotbg))

    # funkcja aktualizująca datę i zegar
    def update_time():
        currentTime = datetime.datetime.now()
        infocanvas.itemconfig(today_isb, text=currentTime.date())
        infocanvas.itemconfig(today_isw, text=currentTime.date())
        infocanvas.itemconfig(clockb, text=currentTime.strftime("%H:%M:%S"))
        infocanvas.itemconfig(clockw, text=currentTime.strftime("%H:%M:%S"))
        root.after(1000, update_time)

    infocanvas.create_text(10, 192, anchor='nw', text="Dzisiaj jest:",
                           font=("Arial", 25), fill="black")
    infocanvas.create_text(9, 191, anchor='nw', text="Dzisiaj jest:",
                           font=("Arial", 25), fill="white")
    today_isb = infocanvas.create_text(180, 192 , anchor='nw',
                                       font=("Arial", 25), fill="black")
    today_isw = infocanvas.create_text(179, 191, anchor='nw',
                                       font=("Arial", 25), fill="white")
    clockb = infocanvas.create_text(359, 192, anchor='nw',
                                    font=("Arial", 25), fill="black")
    clockw = infocanvas.create_text(358, 191, anchor='nw',
                                    font=("Arial", 25), fill="white")
    update_time()

    infocanvas.create_text(10, 232, anchor='nw', text="Dostępne dane pogodowe:",
                           font=("Arial", 25), fill="black")
    infocanvas.create_text(9, 231, anchor='nw', text="Dostępne dane pogodowe:",
                           font=("Arial", 25), fill="white")
    first_date = daily_dataframe.index[0].strftime('%Y-%m-%d')
    last_date = daily_dataframe.index[-1].strftime('%Y-%m-%d')
    infocanvas.create_text(10, 272, anchor='nw', text=f"Od: " +
                                                      first_date + " Do: " + last_date,
                           font=("Arial", 25), fill="black")
    infocanvas.create_text(9, 271, anchor='nw', text=f"Od: " +
                                                     first_date + " Do: " + last_date,
                           font=("Arial", 25), fill="white")

    infocanvas.create_text(10, 312, anchor='nw',
                           text="Dane dla lokalizacji:",
                           font=("Arial", 25), fill="black")
    infocanvas.create_text(9, 311, anchor='nw',
                           text="Dane dla lokalizacji:",
                           font=("Arial", 25), fill="white")
    infocanvas.create_text(10, 352, anchor='nw',
                           text=return_latitude(latitude) +
                                                      "   " +
                                return_longitude(longitude) +
                                                      "   " +
                                timezone, font=("Arial", 25), fill="black")
    infocanvas.create_text(9, 351, anchor='nw',
                           text=return_latitude(latitude) +
                                                      "   " +
                                return_longitude(longitude) +
                                                      "   " +
                                timezone, font=("Arial", 25), fill="white")

    # wyświetlanie danych dla weathercanvas
    set_background(weathercanvas, setweatherbg)
    try: # jeżeli dla danego dnia są dane
        updatetemp = int(daily_dataframe.loc[selecteddate]["temperature_2m_max"].iloc[0])
        updateweatherdesc = daily_dataframe.loc[selecteddate]["weather_desc"].iloc[0]
        weathercanvas.create_text(301, 16, anchor='nw',
                                  text=str(updatetemp) + "°C",
                                  font=("Arial", 60), fill="black")
        weathercanvas.create_text(300, 15, anchor='nw',
                                  text=str(updatetemp) + "°C",
                                  font=("Arial", 60), fill="white")
        weathercanvas.create_text(301, 101, anchor='nw',
                                  text=str(updateweatherdesc),
                                  font=("Arial", 15), fill="black")
        weathercanvas.create_text(300, 100, anchor='nw',
                                  text=str(updateweatherdesc),
                                  font=("Arial", 15), fill="white")
    except KeyError:
        weathercanvas.create_text(301, 16, anchor='nw',
                                  text="--" + "°C",
                                  font=("Arial", 60), fill="black")
        weathercanvas.create_text(300, 15, anchor='nw',
                                  text="--" + "°C",
                                  font=("Arial", 60), fill="white")
        weathercanvas.create_text(301, 91, anchor='nw',
                                  text="Brak danych",
                                  font=("Arial", 25), fill="black")
        weathercanvas.create_text(300, 90, anchor='nw',
                                  text="Brak danych",
                                  font=("Arial", 25), fill="white")

    weathercanvas.create_text(11, 16, anchor='nw', text=cityName, font=("Arial", 40), fill="black")
    weathercanvas.create_text(10, 15, anchor='nw', text=cityName, font=("Arial", 40), fill="white")
    weathercanvas.create_text(11, 71, anchor='nw', text=selecteddate, font=("Arial", 40), fill="black")
    weathercanvas.create_text(10, 70, anchor='nw', text=selecteddate, font=("Arial", 40), fill="white")

    # tworzenie i wyświetlanie wykresu temperatur
    create_temp_plot(hourly_dataframe, selecteddate, plotcanvas, plotbg)

    set_background(notecanvas, setnotebg)
    notecanvas.create_text(11, 16, anchor='nw', text="Notatki:", font=("Arial", 40), fill="black")
    notecanvas.create_text(10, 15, anchor='nw', text="Notatki:", font=("Arial", 40), fill="white")

    textcanvas = Canvas(notecanvas, width=488, height=300)
    textcanvas.place(x=12, y=80)

    notescrollbar = Scrollbar(notecanvas, orient='vertical', command=textcanvas.yview)
    notescrollbar.place(x=490, y=80, height=304)
    textcanvas.configure(yscrollcommand=notescrollbar.set)

    noteframe = Frame(textcanvas)
    textcanvas.create_window((0, 0), window=noteframe, anchor ='nw')
    textlabel = Label(noteframe, text='', font="Arial 16", wraplength=460, justify='left')
    textlabel.pack(fill='both', expand=True, padx=5, pady=0)

    # bindujemy scroll dla okna z notatkami
    def update_scrollregion(event):
        textcanvas.configure(scrollregion=textcanvas.bbox("all"))
    noteframe.bind('<Configure>', update_scrollregion)

    filename = return_filename(selecteddate)
    dropboxpath = DROPBOX_NOTE_FOLDER + filename
    try:
        current_note = download_note(selecteddate)
        textlabel.config(text=current_note if current_note else "[Brak notatek]")
    except Exception as e:
        current_note = ""
        textlabel.config(text=f"Błąd podczas ładowania notatki")
        print(e)

    editnote = Button(notecanvas, text="Edytuj", width=10,
                      font="Arial 20",
                      command=lambda: editwindow(selecteddate, current_note, textlabel))
    editnote.place(x=332, y=15)

update_display(None)
calendar.bind("<<CalendarSelected>>", update_display)
calendar.bind("<<CalendarMonthChanged>>",calendar_note_tags)


root.mainloop()