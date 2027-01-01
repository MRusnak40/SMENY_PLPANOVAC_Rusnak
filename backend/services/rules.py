"""pravidla planovani bez databazovych zmen sdilena hledanim, zverejnenim, upravami a vymenami."""

# - slovniky s vychozi hodnotou a oboustranne fronty
from collections import defaultdict
# - vytvoreni datove tridy z deklarovanych poli
from dataclasses import dataclass
# - datumy, casy, pasmo utc a casove rozdily
from datetime import date, timedelta
# - postupne vytvareni kombinaci bez celeho seznamu
from itertools import combinations
# - zaokrouhleni a vypocet poctu kombinaci
from math import comb
# - hodiny pro mereni behu a kratke cekani
from time import monotonic

# - navrhy a zamitnute pozadavky se neuplatnuji.
BINDING_STATUSES = frozenset({"pending", "recorded", "approved"})
# - jednotlive ciselne limity lze vypnout.
NUMERIC = ("minDay", "maxDay", "minNight", "maxNight", "minTotal", "maxTotal", "maxHours", "maxConsecutiveDays", "maxConsecutiveNights")
# - nazvy nastaveni odpocinku a navaznosti smen
FLAGS = ("restEnabled", "restHours", "noDouble", "noDayAfterNight")


# === metoda: in_range ===
# overi, zda datum patri do volitelneho intervalu pravidla vcetne obou kraju.
# vstup row: slovnik pravidla s hranicemi from a to; ze snimku vstupu
# vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
def in_range(row, day):
    # - vrati pripraveny vysledek
    return (not row.get("from") or row["from"] <= day.isoformat()) and (not row.get("to") or day.isoformat() <= row["to"])


# === trida: Rules ===
# cte nemenny snimek vstupu kompatibilni s json a overuje kandidaty prirazeni.
class Rules:


    # ****************************************************************************
    # *** povinne [p05.01, p05.02] | vstupy a planovane smeny ***
    # otazka: kde vznikne seznam dnu a typu smen?
    # - snimek z planning.snapshot obsahuje skutecne nastaveni, zamestnance a pozadavky.
    # - keys vytvori denni a nocni smenu pro kazdy den obdobi.
    # - databazove objekty smen se ulozi az v processes.save_result.
    # ****************************************************************************

    # === metoda: __init__ ===
    # overi strukturu snimku a pripravi data a vyhledavani zamestnancu.
    # vstup snapshot: ulozena vstupni data generovani od volajiciho
    def __init__(self, snapshot):
        # - ponecha odkaz na predany snimek
        self.snapshot = snapshot
        # - prevezme nastaveni z predaneho snimku
        self.settings = snapshot["settings"]
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.dates = [date.fromisoformat(value) for value in snapshot["dates"]]
        # - overi datum nebo podminky intervalu
        if not self.dates or self.dates != sorted(set(self.dates)):
            # - odmitne neplatnou operaci nebo vstup
            raise ValueError("Období musí obsahovat seřazené unikátní dny.")
        # - overi datum nebo podminky intervalu
        if any(b - a != timedelta(days=1) for a, b in zip(self.dates, self.dates[1:])):
            # - odmitne neplatnou operaci nebo vstup
            raise ValueError("Plánovací období nesmí mít mezery.")
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.employees = {int(row["id"]): row for row in snapshot["employees"] if row.get("active", True)}
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        if len({int(row["id"]) for row in snapshot["employees"]}) != len(snapshot["employees"]):
            # - odmitne neplatnou operaci nebo vstup
            raise ValueError("Duplicitní identifikátor zaměstnance.")
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.requests = [row for row in snapshot["requests"] if row.get("status") in BINDING_STATUSES]
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        self.keys = [(day, kind) for day in self.dates for kind in ("day", "night")]
        # - mnoziny umoznuji rychle overeni pritomnosti prvku.
        self.date_set, self.key_set = set(self.dates), set(self.keys)
        # - kontext obsahuje existujici prirazeni mimo planovane obdobi.
        self.context = [(date.fromisoformat(row["date"]), row["type"], int(identifier))
                        # - textova hodnota zapsana primo v kodu
                        for row in snapshot.get("context", []) for identifier in row["employeeIds"]]



    # ****************************************************************************
    # *** povinne [p03.01 az p03.07, p05.04] | dostupnost ***
    # otazka: kde se vyhodnoti dovolena a povolene smeny?
    # - vybere pozadavky zamestnance pro dany den.
    # - konkretni datovane zaznamy maji prednost pred opakovanymi omezenimi.
    # - nedostupnost a dovolena zakazuji smenu; pozitivni dostupnost omezuje povolene typy.
    # ****************************************************************************

    # === metoda: _available ===
    # uplatni zavaznou dostupnost a povoli datovane vyjimky z trvalych pravidel.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup identifier: ciselny identifikator zamestnance; preda jej volajici
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def _available(self, identifier, day, kind):
        # - pozadavky vybrane z nemenneho snimku
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        rows = [r for r in self.requests if int(r["employeeId"]) == identifier and in_range(r, day)
                # - textova hodnota zapsana primo v kodu
                and r["type"] in {"Dovolená", "Nedostupnost", "Dostupnost"}]
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        explicit = [r for r in rows if not r.get("recurring")]
        # - konkretni data maji prednost pred opakovanou dostupnosti.
        if explicit:
            # - pozadavky vybrane z nemenneho snimku
            rows = explicit
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        matching = [r for r in rows if not r.get("recurring") or day.weekday() in r.get("recurringDays", [])]
        # - projde pouzitelne pozadavky daneho dne
        for row in matching:
            # - dovolena nebo nedostupnost zakaze prislusny typ smeny
            if row["type"] in {"Dovolená", "Nedostupnost"} and row.get("shiftType", "both") in {kind, "both"}:
                # - vrati pripraveny vysledek
                return False
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        allowed = [r for r in rows if r["type"] == "Dostupnost"]
        # - vrati pripraveny vysledek
        return not allowed or any(r in matching and r.get("shiftType", "both") in {kind, "both"} for r in allowed)

    # === metoda: _coverage ===
    # urci obsazeni pracovniho dne nebo vikendu, pripadne spolecny zakladni profil.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def _coverage(self, day, kind):
        # - cisla dnu 5 a 6 znamenaji vikend
        category = "weekends" if day.weekday() >= 5 else "weekdays"
        # - nacte ulozene pokrocile profily obsazeni
        profiles = self.settings.get("coverageProfiles", [])
        # - pokrocile profily maji prednost pred zakladnim nastavenim
        if profiles:
            # - vrati pripraveny vysledek
            return next(row for row in profiles if row["dayKind"] == category and row["shiftType"] == kind)
        # - vrati pripraveny vysledek
        return dict(total=self.settings[kind + "Total"], doctors=self.settings[kind + "Doctors"],
                    # - nurses: nejmensi pozadovany pocet sester
                    # - qualification: nazev pozadovane kvalifikace
                    nurses=self.settings[kind + "Nurses"], qualification=self.settings.get("qualification"),
                    # - qualificationcount: nejmensi pocet kvalifikovanych lekaru
                    qualificationCount=self.settings.get("qualification" + kind.title(), 0))



    # ****************************************************************************
    # *** povinne [p04.07 az p04.13] | globalni a osobni vyjimky ***
    # otazka: kde se slouci globalni a individualni limity?
    # - nejprve se nacte globalni nastaveni a pravidla daneho rozsahu.
    # - osobni nenulove i vylozene nulove hodnoty mohou prepsat globalni vychozi hodnoty.
    # - datovana pravidla se pouziji jen ve svem intervalu; none muze znamenat vypnuti nebo dedeni podle vrstvy.
    # ****************************************************************************

    # === metoda: _effective ===
    # slouci globalni a osobni limity bez ztraty vylozene zadane nuly nebo false.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup employee: udaje zamestnance; pochazeji z nemenneho snimku vstupu
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup scope: rozsah tyden nebo obdobi; z kontrolovaneho pravidla
    def _effective(self, employee, day, scope):
        # - zpristupni nastaveni pod kratsim mistnim nazvem
        settings = self.settings
        # - pripraveny vystup pro volajiciho
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        result = {key: settings.get(key) for key in FLAGS}
        # - slouci hodnoty vybraneho slovniku
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        result.update({key: None for key in NUMERIC})
        # - nacte globalni pravidla limitu ze snimku
        global_rules = settings.get("limitRules", [])
        # - overi pouzitelny nastaveny limit
        if not global_rules and settings.get("limitScope", "week") == scope:
            # - slouci hodnoty vybraneho slovniku
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            result.update({key: settings.get(key) for key in NUMERIC})
        # - pravidla platna pro aktualni datum
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        active = [r for r in global_rules if r["scope"] == scope and in_range(r, day)]
        # - datovane vyjimky zaradi za trvala globalni pravidla
        active.sort(key=lambda r: bool(r.get("from")))
        # - platny interval pravidla vcetne kraju
        bounds = (None, None)
        # - aplikuje odpovidajici globalni pravidla limitu
        for rule in active:
            # - slouci hodnoty vybraneho slovniku
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            result.update({key: rule.get(key) for key in NUMERIC})
            # - slouci hodnoty vybraneho slovniku
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            result.update({key: rule[key] for key in FLAGS if rule.get(key) is not None})
            # - casove omezene pravidlo ulozi i sve hranice
            if rule.get("from"):
                # - platny interval pravidla vcetne kraju
                bounds = (rule["from"], rule["to"])
        # - osobni zakladni limity se vztahuji na tyden
        if scope == "week":
            # - prevede osobni nazvy limitu na spolecne klice
            for source, target in (("minShifts", "minTotal"), ("maxShifts", "maxTotal"), ("maxHours", "maxHours")):
                # - overi chybejici data
                if employee.get(source) is not None:
                    # - osobni hodnota prepise globalni vychozi limit
                    result[target] = employee[source]
        # - aktivni osobni pravidla limitu
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        individual = [r for r in employee.get("limitRules", []) if r["scope"] == scope and in_range(r, day)]
        # - datovane osobni vyjimky aplikuje po trvalych
        individual.sort(key=lambda r: bool(r.get("from")))
        # - aplikuje odpovidajici osobni pravidla limitu
        for rule in individual:
            # - slouci hodnoty vybraneho slovniku
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            result.update({key: rule[key] for key in (*NUMERIC, *FLAGS) if rule.get(key) is not None})
            # - osobni datovana vyjimka prepise platny interval
            if rule.get("from"):
                # - platny interval pravidla vcetne kraju
                bounds = (rule["from"], rule["to"])
        # - vrati pripraveny vysledek
        return result, bounds

    # === metoda: _relations_for_shift ===
    # urci aktivni skupiny kolegu a docasna vypnuti vazeb pro jednu smenu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup employee: udaje zamestnance; pochazeji z nemenneho snimku vstupu
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def _relations_for_shift(self, employee, day, kind):
        # - mnozina zakazanych vazeb zamestnance
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        groups = {("blocked", (int(identifier),)) for identifier in employee.get("blockedIds", [])}
        # - seradi pozadovane kolegy jako nemenna ciselna id
        required = tuple(sorted(map(int, employee.get("requiredIds", []))))
        # - neprazdnou skupinu ulozi jako alternativni kolegy
        if required:
            # - prida vazbu do mnoziny bez duplicit
            groups.add(("required", required))
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        rules = [r for r in employee.get("cooperationRules", []) if in_range(r, day)
                 # - pevna hodnota pouzita v teto operaci
                 and day.weekday() in r.get("weekdays", list(range(7))) and r.get("shiftType", "both") in {kind, "both"}]
        # - datovane vazby vyhodnoti po trvalych vazbach
        rules.sort(key=lambda r: bool(r.get("from")))
        # - projde pravidla spoluprace platna pro smenu
        for rule in rules:
            # - prevede kolegy pravidla na serazenou n-tici cisel
            colleagues = tuple(sorted(map(int, rule["colleagueIds"])))
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            keys = [("blocked", (identifier,)) for identifier in colleagues] if rule["relationType"] == "blocked" else [("required", colleagues)]
            # - projde vsechny vyzadovane klice smen
            for key in keys:
                # - aktivni pravidlo prida vazbu; vypnute ji pozastavi
                if rule.get("enabled", True):
                    # - prida vazbu do mnoziny bez duplicit
                    groups.add(key)
                # - jinak se provede tato nahradni vetev
                else:
                    # - odstrani vazbu, pokud existuje
                    groups.discard(key)
        # - vrati pripraveny vysledek
        return groups



    # ****************************************************************************
    # *** povinne [p05.04 az p05.06] | kontrola jedne smeny ***
    # otazka: kde se kontroluje obsazeni, kvalifikace a spoluprace?
    # - coverage urci pozadovane obsazeni a minima profesi.
    # - available overi kazdeho zamestnance; relations vrati platne vazby kolegu.
    # - kontroluje i minimalni pocet lekaru s pozadovanou kvalifikaci.
    # - zakazy jsou oboustranne; pozadovana skupina znamena alespon jednoho kolegu.
    # ****************************************************************************

    # === metoda: valid_shift ===
    # overi presne obsazeni, dostupnost, minima profesi a spolupraci.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    # vstup identifiers: kandidati jako ciselna id; z vyberu zpusobilych zamestnancu
    def valid_shift(self, day, kind, identifiers):
        # - jedinecne identifikatory prirazenych zamestnancu
        members = set(identifiers)
        # - vyhodnocene pozadavky na obsazeni
        profile = self.coverage(day, kind)
        # - overi jedinecnost zamestnancu a presny pocet mist
        if len(members) != len(identifiers) or len(members) != profile["total"]:
            # - vrati pripraveny vysledek
            return False
        # - overi datum nebo podminky intervalu
        if any(identifier not in self.employees or not self.available(identifier, day, kind) for identifier in members):
            # - vrati pripraveny vysledek
            return False
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        doctors = [self.employees[i] for i in members if self.employees[i]["professionType"] == "doctor"]
        # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
        nurses = [self.employees[i] for i in members if self.employees[i]["professionType"] == "nurse"]
        # - overi nejmensi pozadovane pocty lekaru a sester
        if len(doctors) < profile["doctors"] or len(nurses) < profile["nurses"]:
            # - vrati pripraveny vysledek
            return False
        # - overi nejmensi pocet lekaru s danou kvalifikaci
        if sum(profile.get("qualification") in row.get("qualifications", []) for row in doctors) < profile.get("qualificationCount", 0):
            # - vrati pripraveny vysledek
            return False
        # - overi vazby kazdeho prirazeneho zamestnance
        for identifier in members:
            # - projde vazby zamestnance platne pro tuto smenu
            for relation, colleagues in self.relations(self.employees[identifier], day, kind):
                # - zakaz overuje take z opacne strany vazby
                if relation == "blocked":
                    # - projde prirazene kolegy zasazene zakazem
                    for colleague in members.intersection(colleagues):
                        # - docasne vypnuti ovlivnuje oba konce vazby.
                        suspended = any(not rule.get("enabled", True) and rule["relationType"] == "blocked"
                            # - typ textove hodnoty
                            and str(other) in rule["colleagueIds"] and in_range(rule, day)
                            # - pevna hodnota pouzita v teto operaci
                            and day.weekday() in rule.get("weekdays", list(range(7)))
                            # - textova hodnota zapsana primo v kodu
                            and rule.get("shiftType", "both") in {kind, "both"}
                            # - cyklus dodava dalsi polozku vytvarene kolekce
                            for owner, other in ((identifier, colleague), (colleague, identifier))
                            # - employees: seznam viditelnych zamestnancu
                            for rule in self.employees[owner].get("cooperationRules", []))
                        # - pozastavena vazba se pro danou smenu neuplatni
                        if not suspended:
                            # - vrati pripraveny vysledek
                            return False
                # - pozadovana skupina musi mit alespon jednoho prirazeneho kolegu
                if relation == "required" and not members.intersection(colleagues):
                    # - vrati pripraveny vysledek
                    return False
        # - vrati pripraveny vysledek
        return True



    # ****************************************************************************
    # *** povinne [p05.06, p05.07, p05.10] | kontrola celeho rozpisu ***
    # otazka: kde se overuji limity a navaznost smen?
    # - valid_shift overi kazdou dotcenou smenu.
    # - effective poskytne tydenni i celkove limity a jejich vyjimky.
    # - metoda secte denni a nocni smeny, overi dvojite smeny a souvisle serie.
    # - navic [v04.14, v04.15] overuje zapnuty odpocinek a pracovni hodiny.
    # - stejnou kontrolu pouzivaji generovani, rucni upravy, zverejneni a vymeny.
    # ****************************************************************************

    # === metoda: valid ===
    # uplatni stejne limity na uplne rozpisy i castecne vetve hledani.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup candidate: prave zkousena prirazeni smen; sestavi je hledani nebo sluzba
    # vstup complete: zda overit i uplnost a minima; nastavi volajici; vychozi true
    def valid(self, candidate, complete=True):
        # - overi datum nebo podminky intervalu
        if complete and set(candidate) != self.key_set:
            # - vrati pripraveny vysledek
            return False
        # - overi datum nebo podminky intervalu
        if any(key not in self.key_set or not self.valid_shift(*key, ids) for key, ids in candidate.items()):
            # - vrati pripraveny vysledek
            return False
        # - projde vsechny aktivni zamestnance ze snimku
        for identifier, employee in self.employees.items():
            # - casova osa prirazenych smen zamestnance
            events = sorted([(day, kind) for (day, kind), ids in candidate.items() if identifier in ids]
                            # - context: zverejnena prirazeni v okolnich obdobich
                            + [(day, kind) for day, kind, person in self.context if person == identifier])
            # - pocitadla seskupena podle platnych limitu
            groups = {}
            # - projde kazdy den planovaneho obdobi
            for day in self.dates:
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                worked = [kind for d, kind in events if d == day]
                # - soucet overi pro tyden i cele obdobi
                for scope in ("week", "period"):
                    # - ziska platne limity a hranice jejich intervalu
                    limits, bounds = self.effective(employee, day, scope)
                    # - tyden urci iso rok a cislo tydne
                    week = day.isocalendar()[:2] if scope == "week" else None
                    # - vyhledavaci klic seskupenych hodnot
                    key = (scope, week, bounds)
                    # - chybejici skupinu pocitadel nejprve vytvori
                    if key not in groups:
                        # - zalozi skupinu s limity a nulovymi pocitadly
                        groups[key] = [limits, 0, 0]
                    # - vybere pocitadla dane skupiny limitu
                    group = groups[key]
                    # - pricte pocet dennich smen zamestnance
                    group[1] += worked.count("day")
                    # - pricte pocet nocnich smen zamestnance
                    group[2] += worked.count("night")
                    # - overi pouzitelny nastaveny limit
                    if limits.get("noDouble") and len(worked) > 1:
                        # - vrati pripraveny vysledek
                        return False
                    # - overi pouzitelny nastaveny limit
                    if limits.get("noDayAfterNight") and "day" in worked and (day - timedelta(days=1), "night") in events:
                        # - vrati pripraveny vysledek
                        return False
            # - vyhodnoti pocitadla kazde skupiny limitu
            for (scope, week, bounds), (limits, days, nights) in groups.items():
                # - kalendarni tydny prechazeji pres hranice mesicu.
                if scope == "week":
                    # - vybere okolni smeny stejneho zamestnance a tydne
                    neighboring = [(day, kind) for day, kind, person in self.context
                        # - pevna hodnota pouzita v teto operaci
                        if person == identifier and day.isocalendar()[:2] == week
                        # - pevna hodnota pouzita v teto operaci
                        and (not bounds[0] or bounds[0] <= day.isoformat() <= bounds[1])]
                    # - pricte okolni denni smeny do tydne
                    days += sum(kind == "day" for day, kind in neighboring)
                    # - pricte okolni nocni smeny do tydne
                    nights += sum(kind == "night" for day, kind in neighboring)
                # - samostatne overi denni, nocni a vsechny smeny
                for kind, count in (("Day", days), ("Night", nights), ("Total", days + nights)):
                    # - overi chybejici data
                    if limits.get("max" + kind) is not None and count > limits["max" + kind]:
                        # - vrati pripraveny vysledek
                        return False
                    # - overi chybejici data
                    if complete and limits.get("min" + kind) is not None and count < limits["min" + kind]:
                        # - vrati pripraveny vysledek
                        return False
                # - overi chybejici data
                if limits.get("maxHours") is not None and (days + nights) * 12 > limits["maxHours"]:
                    # - vrati pripraveny vysledek
                    return False
            # - predchozi konec a datum zatim neexistuji
            previous_end, previous_day = None, None
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            worked_days = sorted({day for day, kind in events})
            # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
            night_days = sorted({day for day, kind in events if kind == "night"})
            # - projde casove serazene smeny zamestnance
            for day, kind in events:
                # - prevede zacatek smeny na souvisly pocet hodin
                start = day.toordinal() * 24 + (7 if kind == "day" else 19)
                # - odpocinek overi pro tydenni i celkova pravidla
                for scope in ("week", "period"):
                    # - nacte platne limity odpocinku tohoto dne
                    limits, _ = self.effective(employee, day, scope)
                    # - overi chybejici data
                    relevant = day in self.date_set or previous_day in self.date_set
                    # - rozpozna prilis kratky odpocinek u dotcene dvojice smen
                    if relevant and previous_end is not None and limits.get("restEnabled") and start - previous_end < limits.get("restHours", 12):
                        # - vrati pripraveny vysledek
                        return False
                    # - rozpozna zakazanou denni smenu po predchozi nocni
                    if kind == "day" and limits.get("noDayAfterNight") and (day - timedelta(days=1), "night") in events and (day in self.date_set or day - timedelta(days=1) in self.date_set):
                        # - nepovoleny odpocinek znamena neplatny rozpis
                        return False
                # - dvanactihodinova smena konci o 12 hodin pozdeji
                previous_end = start + 12
                # - zapamatuje datum predchozi smeny
                previous_day = day
            # - zvlast overi serie pracovnich dnu a noci
            for days, field in ((worked_days, "maxConsecutiveDays"), (night_days, "maxConsecutiveNights")):
                # - vynuluje delku serie a priznak dotceneho obdobi
                run, previous, changed = 0, None, False
                # - projde serazene dny kontrolovane serie
                for day in days:
                    # - zjisti, zda smena navazuje hned dalsi den
                    continues = previous and day - previous == timedelta(days=1)
                    # - navazujici den prodlouzi serii; jinak zacne novou
                    run = run + 1 if continues else 1
                    # - zaznamena, zda serie zasahuje menene obdobi
                    changed = (changed if continues else False) or day in self.date_set
                    # - delku serie overi v obou rozsazich
                    for scope in ("week", "period"):
                        # - nacte platny limit delky serie
                        limits, _ = self.effective(employee, day, scope)
                        # - overi chybejici data
                        if changed and limits.get(field) is not None and run > limits[field]:
                            # - vrati pripraveny vysledek
                            return False
                    # - zapamatuje datum posledni zkontrolovane smeny
                    previous = day
        # - vrati pripraveny vysledek
        return True



    # ****************************************************************************
    # *** povinne [p05.08] | nezavazne preference ***
    # otazka: kde preference ovlivni poradi, ale nevyradi platny rozpis?
    # - available vybere zpusobile zamestnance.
    # - vnorena metoda score ohodnoti nezavazne preference.
    # - razeni meni jen poradi zkoumani; mnozina dostupnych kandidatu zustane zachovana.
    # ****************************************************************************

    # === metoda: _candidate_ids ===
    # seradi identifikatory zpusobilych zamestnancu podle nezavaznych preferenci.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def _candidate_ids(self, day, kind):
        # === metoda: score ===
        # seradi kandidaty pomoci nezavaznych preferenci zamestnancu.
        # vstup identifier: hodnota dodana volajicim
        def score(identifier):
            # - vrati pripraveny vysledek
            return sum(1 for r in self.requests if int(r["employeeId"]) == identifier and in_range(r, day)
                       # - textova hodnota zapsana primo v kodu
                       and (not r.get("recurring") or day.weekday() in r.get("recurringDays", []))
                       # - textova hodnota zapsana primo v kodu
                       and r["type"] == ("Preference denní" if kind == "day" else "Preference noční")) + sum(
                           # - pevna hodnota pouzita v teto operaci
                           1 for r in self.requests if r["type"] == "Preferovaná spolupráce"
                           # - textova hodnota zapsana primo v kodu
                           and r.get("colleagueId") == str(identifier) and in_range(r, day)
                           # - textova hodnota zapsana primo v kodu
                           and (not r.get("recurring") or day.weekday() in r.get("recurringDays", [])))
        # - identifikatory vybranych zamestnancu
        ids = sorted((i for i in self.employees if self.available(i, day, kind)), key=lambda i: (-score(i), i))
        # - vrati pripraveny vysledek
        return tuple(ids)

    # === metoda: cached ===
    # uchovava omezeny pocet vypoctenych hodnot uvnitr nemenneho snimku vstupu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup category: nazev oddelene mezipameti; zvoli jej volajici metoda
    # vstup key: vyhledavaci klic; sestavi jej volajici funkce
    # vstup calculate: funkce vypoctu pri chybejici hodnote; preda ji volajici
    def cached(self, category, key, calculate):
        # - mezipameti vytvori az pri prvnim pouziti
        if not hasattr(self, "_caches"):
            # - vytvori oddelene mezipameti tohoto snimku
            self._caches = {}
        # - vybere mezipamet kategorie, pripadne vytvori prazdnou
        cache = self._caches.setdefault(category, {})
        # - chybejici polozku mezipameti teprve vypocita
        if key not in cache:
            # - po dosazeni kapacity mezipamet vyprazdni
            if len(cache) >= 8192:
                # - uvolni zaplnene polozky vypocetni mezipameti
                cache.clear()
            # - spusti dodanou funkci a ulozi vysledek
            cache[key] = calculate()
        # - vrati drive ulozenou nebo nove vypoctenou hodnotu
        return cache[key]

    # === metoda: available ===
    # znovu pouzije kontrolu dostupnosti stejneho zamestnance, data a smeny.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup identifier: ciselny identifikator zamestnance; preda jej volajici
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def available(self, identifier, day, kind):
        # - dostupnost ulozi pod klicem zamestnance, data a smeny
        return self.cached("availability", (identifier, day, kind), lambda: self._available(identifier, day, kind))

    # === metoda: coverage ===
    # znovu pouzije vyhodnoceny profil obsazeni pro kategorii dne.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def coverage(self, day, kind):
        # - profil sdili mezi dny stejne kategorie a smeny
        return self.cached("coverage", (day.weekday() >= 5, kind), lambda: self._coverage(day, kind))

    # === metoda: effective ===
    # znovu pouzije globalni a osobni pravidla stejneho zamestnance, data a rozsahu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup employee: udaje zamestnance; pochazeji z nemenneho snimku vstupu
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup scope: rozsah tyden nebo obdobi; z kontrolovaneho pravidla
    def effective(self, employee, day, scope):
        # - limity ulozi podle zamestnance, data a rozsahu
        return self.cached("limits", (int(employee["id"]), day, scope), lambda: self._effective(employee, day, scope))

    # === metoda: relations ===
    # znovu pouzije nemenna pravidla spoluprace zamestnance pro jednu smenu.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup employee: udaje zamestnance; pochazeji z nemenneho snimku vstupu
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def relations(self, employee, day, kind):
        # - vazby uchova v nemenne mnozine pro danou smenu
        return self.cached("relations", (int(employee["id"]), day, kind), lambda: frozenset(self._relations_for_shift(employee, day, kind)))

    # === metoda: candidate_ids ===
    # znovu pouzije serazene identifikatory bez ukladani vsech kombinaci.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def candidate_ids(self, day, kind):
        # - vrati ulozena nebo nove serazena id kandidatu
        return self.cached("candidates", (day, kind), lambda: self._candidate_ids(day, kind))

    # === metoda: choices ===
    # zachova samostatne rozhrani hledani v poradi preferenci.
    # vstup self: aktualni objekt; python jej doda pri volani metody
    # vstup day: kalendarni datum smeny; pochazi z planovaneho obdobi
    # vstup kind: typ smeny denni nebo nocni; pochazi z klice smeny
    def choices(self, day, kind):
        # - postupne tvori kombinace bez ulozeni celeho seznamu
        return combinations(self.candidate_ids(day, kind), self.coverage(day, kind)["total"])


# === trida: SearchFrame ===
# popisuje neprekryvajici se nedokonceny podstrom bez serializace generatoru pythonu.
@dataclass(frozen=True)
class SearchFrame:
    # - prirazeni pred dalsi zpracovanou smenou
    prefix: tuple[tuple[int, ...], ...] = ()
    # - poradove cislo prvni zbyvajici kombinace
    next_choice: int = 0
    # - horni hranice poradi vyjma teto hodnoty
    stop_choice: int | None = None


# === trida: SearchBatch ===
# vrati nedokoncenou praci a nejvyse jednoho kandidata pro jednu rezervaci.
@dataclass
class SearchBatch:
    # - seznam nedokoncenych vetvi pro dalsi hledani
    frontier: list[SearchFrame]
    # - nalezeny rozpis, nebo none bez vysledku
    result: dict | None
    # - pocet prohlednutych uzlu v davce
    nodes: int


# === metoda: combination_at ===
# sestavi jednu kombinaci bez prochazeni vsech predchozich poradi.
# vstup identifiers: kandidati jako ciselna id; z vyberu zpusobilych zamestnancu
# vstup size: pocet clenu kombinace; pochazi z pozadovaneho obsazeni
# vstup rank: poradi kombinace od nuly; pochazi z rozpracovane vetve
def combination_at(identifiers, size, rank):
    # - zacne prazdnym vysledkem a prvnim indexem
    result, start = [], 0
    # - postupne obsadi kazde misto v kombinaci
    for position in range(size):
        # - zkousi mozne indexy dalsiho clena kombinace
        for index in range(start, len(identifiers) - size + position + 1):
            # - spocita kombinace zbyvajicich mist po vyberu
            count = comb(len(identifiers) - index - 1, size - position - 1)
            # - hledane poradi lezi v aktualnim bloku kombinaci
            if rank < count:
                # - prida vybraneho zamestnance do kombinace
                result.append(identifiers[index])
                # - dalsi clen se hleda az za vybranym indexem
                start = index + 1
                # - ukonci nejblizsi obalujici cyklus
                break
            # - preskoci cely blok drivejsich kombinaci
            rank -= count
        # - provede se, pokud cyklus neskoncil pres break
        else:
            # - ohlasi neplatne interni poradove cislo kombinace
            raise ValueError("Invalid internal combination rank.")
    # - vrati vybranou kombinaci jako nemennou n-tici
    return tuple(result)




# ****************************************************************************
# *** povinne [p06.03] | neprekryvajici se casti stromu ***
# otazka: jak se jedna vetev rozdeli bez duplicitni prace?
# - kombinace maji poradova cisla od nuly.
# - interval se rozdeli ve stredu; horni hranice do intervalu nepatri.
# - obe casti se vrati jako samostatne prenositelne objekty pro koordinator.
# ****************************************************************************

# === metoda: split_frame ===
# rozdeli siroky zbyvajici interval poradi na neprekryvajici se ukoly.
# vstup rules: objekt vyhodnocujici pravidla snimku; preda jej hledani
# vstup frame: jedna nedokoncena vetev; preda ji planovac ukolu
def split_frame(rules, frame):
    # - uplnou vetev uz nelze dale rozdelit
    if len(frame.prefix) == len(rules.keys):
        # - uplnou vetev oznaci jako nedelitelnou
        return None
    # - urci dalsi datum a typ smeny
    day, kind = rules.keys[len(frame.prefix)]
    # - ziska serazene zpusobile zamestnance smeny
    identifiers = rules.candidate_ids(day, kind)
    # - nacte pozadovany pocet pracovniku smeny
    size = rules.coverage(day, kind)["total"]
    # - spocita dostupne kombinace bez jejich vycteni
    total = comb(len(identifiers), size) if size <= len(identifiers) else 0
    # - omezi konec kombinaci hranici rozdelene vetve
    stop = min(total, frame.stop_choice) if frame.stop_choice is not None else total
    # - mene nez dve kombinace nejdou rozdelit na dve casti
    if stop - frame.next_choice < 2:
        # - prilis maly interval oznaci jako nedelitelny
        return None
    # - celociselnym delenim urci stred zbyvajiciho intervalu
    middle = (frame.next_choice + stop) // 2
    # - vrati dve vetve s navazujicimi, neprekryvajicimi se intervaly
    return (SearchFrame(frame.prefix, frame.next_choice, middle), SearchFrame(frame.prefix, middle, stop))




# ****************************************************************************
# *** povinne [p05.03, p05.10, p06.03] | hlavni hledani v davce ***
# otazka: kde se skutecne generuji a vyradi kombinace?
# - combination_at sestavi kombinaci na konkretnim poradi bez prochazeni predchozich.
# - valid_shift odrizne neplatnou smenu; valid overi rozpracovany nebo uplny rozpis.
# - checkpoint obslouzi pauzu a konec; allowed omezuje aktivni rezervaci.
# - davka vrati nejvyse jedno reseni a vsechny zbyvajici vetve.
# ****************************************************************************

# === metoda: search_batch ===
# prohleda omezenou davku a vrati prenositelny rozpracovany stav bez ztraty prace.
# vstup rules: objekt vyhodnocujici pravidla snimku; preda jej hledani
# vstup frontier: seznam nedokoncenych vetvi; preda jej koordinator
# vstup checkpoint: ridici kontrola; dodava ji pracovnik kvuli pauze a zastaveni
# vstup allowed: signal povoleni teto rezervace; ridi jej koordinator
# vstup max_nodes: nejvyssi pocet navstev uzlu jedne davky; nastavi volajici; vychozi 256
# vstup seconds: casovy usek jedne davky v sekundach; nastavi volajici; vychozi 0.15
def search_batch(rules, frontier, checkpoint, allowed, max_nodes=256, seconds=0.15):
    # - zkopiruje nedokoncene vetve a vynuluje navstivy
    stack, nodes = list(frontier), 0
    # - nastavi nejzazsi cas teto davky
    deadline = monotonic() + seconds
    # - pokud zustavaji vetve, pokracuje hledani
    while stack:
        # - overi pozastaveni, zastaveni a pritomnost rodice
        checkpoint()
        # - vrati nadbytecne rezervace bez zahozeni prace
        if not allowed.is_set() or nodes and (nodes >= max_nodes or monotonic() >= deadline):
            # - ukonci nejblizsi obalujici cyklus
            break
        # - odebere posledni vetveni ze zasobniku
        frame = stack.pop()
        # - zvysi pocet prohlednutych uzlu
        nodes += 1
        # - pocet hotovych smen urcuje hloubku hledani
        depth = len(frame.prefix)
        # - spoji hotove klice smen s jejich prirazenimi
        candidate = dict(zip(rules.keys[:depth], frame.prefix))
        # - hotova prirazeni vsech smen overi jako celek
        if depth == len(rules.keys):
            # - uplny rozpis musi projit zaverecnou kontrolou
            if rules.valid(candidate):
                # - vrati nalezeny rozpis i zbyle neprohledane vetve
                return SearchBatch(stack, {key: list(ids) for key, ids in candidate.items()}, nodes)
            # - preskoci zbytek iterace a pokracuje dalsi polozkou
            continue
        # - prevezme datum a typ dalsi smeny
        day, kind = rules.keys[depth]
        # - ziska zpusobile kandidaty pro tuto smenu
        identifiers = rules.candidate_ids(day, kind)
        # - nacte pozadovane obsazeni teto smeny
        size = rules.coverage(day, kind)["total"]
        # - spocita kombinace pro dany pocet kandidatu
        total = comb(len(identifiers), size) if size <= len(identifiers) else 0
        # - urci horni hranici teto casti kombinaci
        stop = min(total, frame.stop_choice) if frame.stop_choice is not None else total
        # - vycerpany interval kombinaci uz neprohledava
        if frame.next_choice >= stop:
            # - preskoci zbytek iterace a pokracuje dalsi polozkou
            continue
        # - zbyvajici kombinace zachova jako samostatnou vetev
        if frame.next_choice + 1 < stop:
            # - zapamatuje pokracovani zbyvajicimi kombinacemi smeny
            stack.append(SearchFrame(frame.prefix, frame.next_choice + 1, stop))
        # - sestavi kombinaci na pozadovanem poradi
        ids = combination_at(identifiers, size, frame.next_choice)
        # - neplatne obsazeni jedne smeny okamzite vyradi
        if not rules.valid_shift(day, kind, ids):
            # - preskoci zbytek iterace a pokracuje dalsi polozkou
            continue
        # - prida zkousene prirazeni dane smeny
        candidate[day, kind] = ids
        # - rozvine jen castecnou vetev splnujici pravidla
        if rules.valid(candidate, False):
            # - prida navazujici vetev s jednou dalsi smenou
            stack.append(SearchFrame(frame.prefix + (ids,)))
    # - vrati zbylou praci bez nalezeneho rozpisu
    return SearchBatch(stack, None, nodes)




# ****************************************************************************
# *** technicka volba | samostatne rozhrani hledani ***
# otazka: kde je samostatny generator pro solver?
# - solver.generate_schedules postupne predava vysledky teto metody.
# - webovy beh sleduj v processes.worker -> search_batch -> valid.
# - standalone rozhrani pouzivaji puvodni akceptacni testy.
# ****************************************************************************

# === metoda: search ===
# prochazi neprekryvajici se vetve hledani pro jeden skutecny pracovni proces.
# vstup snapshot: nemenny snimek vstupu; sestavi jej planovaci sluzba
# vstup partition: dvojice indexu pracovnika a poctu casti; od volajiciho
# vstup checkpoint: ridici kontrola; dodava ji pracovnik kvuli pauze a zastaveni; vychozi none
def search(snapshot, partition=(0, 1), checkpoint=None):
    # - sestavi pravidla z nemenneho snimku vstupu
    rules = Rules(snapshot)
    # - rozbali index pracovnika a celkovy pocet
    worker, count = partition
    # - zacne prvni hloubkou a jednou vetvi
    split, branches = 0, 1
    # - projde datum a typ kazde planovane smeny
    for day, kind in rules.keys:
        # - secte dostupne zamestnance pro tuto smenu
        available = sum(rules.available(i, day, kind) for i in rules.employees)
        # - nacte celkovy pozadovany pocet pracovniku
        total = rules.coverage(day, kind)["total"]
        # - vynasobi pocty kombinaci dosavadnich smen
        branches *= comb(available, total) if available >= total else 0
        # - posune hloubku rozdeleni o jednu smenu
        split += 1
        # - pri dostatecnem vetveni ukonci hledani hloubky rozdeleni
        if branches >= count * 4 or split >= 8:
            # - ukonci nejblizsi obalujici cyklus
            break
    # - kandidat prirazeni zamestnancu ke smenam
    candidate = {}

    # === metoda: visit ===
    # projde strom hledani a odrizne neplatne castecne rozpisy.
    # vstup index: poradi dalsi smeny od nuly; preda je rekurzivni hledani
    # vstup rank: poradi kombinace od nuly; pochazi z rozpracovane vetve
    def visit(index, rank):
        # - ridici kontrolu vola jen pri jejim dodani
        if checkpoint:
            # - mezi uzly zavola kontrolu rizeni behu
            checkpoint()
        # - preskoci prefix prideleneho jinemu pracovnikovi
        if index == split and rank % count != worker:
            # - vrati pripraveny vysledek
            return
        # - uplne prirazeni overi a pripadne vrati
        if index == len(rules.keys):
            # - overi datum nebo podminky intervalu
            if rules.valid(candidate):
                # - postupne vrati jeden uplny platny rozpis
                # - zkraceny cyklus: vytvori kolekci zkracenym cyklem
                yield {key: list(ids) for key, ids in candidate.items()}
            # - vrati pripraveny vysledek
            return
        # - rozbali datum a typ aktualni smeny
        day, kind = rules.keys[index]
        # - secte dostupne zamestnance aktualni smeny
        available = sum(rules.available(i, day, kind) for i in rules.employees)
        # - urci zaklad cislovani kombinaci dalsi smeny
        radix = comb(available, rules.coverage(day, kind)["total"]) if available >= rules.coverage(day, kind)["total"] else 1
        # - projde kombinace smeny vcetne jejich poradi
        for number, ids in enumerate(rules.choices(day, kind)):
            # - mezi kombinacemi kontroluje pozastaveni a zastaveni
            if checkpoint:
                # - uvnitr cyklu znovu overi rizeni behu
                checkpoint()
            # - docasne prida prirazeni prave zkousene smeny
            candidate[day, kind] = ids
            # - overi datum nebo podminky intervalu
            if rules.valid(candidate, False):
                # - rekurzivne preda vysledky dalsi hloubky hledani
                yield from visit(index + 1, rank * max(radix, 1) + number)
            # - po navratu odstrani docasne zkousene prirazeni
            del candidate[day, kind]
    # - postupne preda vysledky hledani od prvni smeny
    yield from visit(0, 0)
