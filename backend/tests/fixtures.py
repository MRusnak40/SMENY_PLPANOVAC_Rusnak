"""vymyslena oddelena testovaci data; nikdy je nevkladej do aplikacni databaze."""
# - vstupy: umela data z testu
# - self: testovaci instance vytvorena knihovnou unittest
# - fixtures: sdilena data ze souboru fixtures.py
# - patch: docasna nahrada metody nebo hodnoty
# - kontroly: skutecna a pote ocekavana hodnota


# === Method: settings ===
# vrati sdilene umele nastaveni planovani pro oddelene testy.
# vstupy: volajici nepredava zadne argumenty
def settings():
    # - vrati vypocitanou hodnotu
    return dict(
        # - daytotal=1: pozadovany pocet lidi v denni smene
        dayTotal=1,
        # - nighttotal=1: pozadovany pocet lidi v nocni smene
        nightTotal=1,
        # - daydoctors=0: pozadovany pocet lekaru pres den
        dayDoctors=0,
        # - nightdoctors=0: pozadovany pocet lekaru v noci
        nightDoctors=0,
        # - daynurses=0: pozadovany pocet sester pres den
        dayNurses=0,
        # - nightnurses=0: pozadovany pocet sester v noci
        nightNurses=0,
        # - cutoffdays=7: pocet dnu pred zacatkem planovani
        cutoffDays=7,
        # - coverage='weekdays': spolecna kategorie dne pro obsazeni
        coverage="weekdays",
        # - limitscope='week': limity za tyden nebo obdobi
        limitScope="week",
        # - minday=0: nejmensi pocet dennich smen
        minDay=0,
        # - maxday=7: nejvetsi pocet dennich smen
        maxDay=7,
        # - minnight=0: nejmensi pocet nocnich smen
        minNight=0,
        # - maxnight=7: nejvetsi pocet nocnich smen
        maxNight=7,
        # - mintotal=0: nejmensi celkovy pocet smen
        minTotal=0,
        # - maxtotal=14: nejvetsi celkovy pocet smen
        maxTotal=14,
        # - maxhours=168: nejvetsi pocet pracovnich hodin
        maxHours=168,
        # - maxconsecutivedays=7: nejvetsi pocet dennich smen za sebou
        maxConsecutiveDays=7,
        # - maxconsecutivenights=7: nejvetsi pocet nocnich smen za sebou
        maxConsecutiveNights=7,
        # - restenabled=false: zapne pravidlo minimalniho odpocinku
        restEnabled=False,
        # - resthours=12: minimalni odpocinek v hodinach
        restHours=12,
        # - nodouble=false: zakaze dve smeny v jednom dni
        noDouble=False,
        # - nodayafternight=false: zakaze denni smenu po nocni
        noDayAfterNight=False,
        # - qualification=none: nazev pozadovane kvalifikace
        qualification=None,
        # - qualificationday=0: pozadovany pocet kvalifikovanych lekaru pres den
        qualificationDay=0,
        # - qualificationnight=0: pozadovany pocet kvalifikovanych lekaru v noci
        qualificationNight=0,
    )


# === Method: employee ===
# vrati umely zaznam zamestnance se zadanym testovacim identifikatorem.
# vstup identifier: identifikator dodany volajicim testem
def employee(identifier="2"):
    # - vrati vypocitanou hodnotu
    return dict(
        # - id: identifikator zaznamu
        id=identifier,
        # - name='test staff': zobrazovane jmeno
        name="Test Staff",
        # - email: emailova adresa uctu
        email=f"staff{identifier}@example.com",
        # - role='staff': role urcujici opravneni uctu
        role="staff",
        # - profession='doctor': zobrazovany nazev profese
        profession="Doctor",
        # - professiontype='doctor': kategorie lekar nebo sestra
        professionType="doctor",
        # - active=true: priznak aktivniho uctu
        active=True,
        # - qualifications: nazvy kvalifikaci zamestnance
        qualifications=[],
    )


# === Method: workspace ===
# vrati umely pracovni prostor pro oddelene testy http smerovani.
# vstupy: volajici nepredava zadne argumenty
def workspace():
    # - vrati vypocitanou hodnotu
    return dict(
        # - employees: odpovedi s udaji zamestnancu
        employees=[employee()],
        # - schedules: odpovedi s udaji rozpisu
        schedules=[],
        # - requests: planovaci pozadavky zamestnancu
        requests=[],
        # - swaps: nabidky vymeny smen
        swaps=[],
        # - settings: sdilene nastaveni planovani
        settings=settings(),
        # - job=none: aktualni uloha generovani
        job=None,
        # - planning: zvolene obdobi a uzaverka
        # - month='2027-02': klic planovaneho mesice
        # - cutoff='2027-01-25': datum uzaverky pozadavku zamestnancu
        # - closed=false: priznak prekrocene uzaverky pozadavku
        planning=dict(month="2027-02", cutoff="2027-01-25", closed=False),
    )
