"""opatrny odhad poctu procesu podle povolenych procesoru, kvot a dostupne pameti."""

# - volani systemoveho rozhrani windows z pythonu
import ctypes
# - prevod objektu na text ve formatu json
import json
# - zaokrouhleni a vypocet poctu kombinaci
import math
# - udaje operacniho systemu a promenne prostredi
import os
# - objekt cesty a cteni systemovych souboru
from pathlib import Path

# - zachova existujici databazove meze poctu procesu.
MAX_PROCESSES = 32
# - jeden mebibajt obsahuje 1024 krat 1024 bajtu
MIB = 1024 * 1024


# === metoda: read_number ===
# nacte volitelne jadrove pocitadlo bez vymysleni namerene hodnoty.
# vstup path: virtualni soubor jadra od volajiciho
def read_number(path):
    # - zacne chraneny blok s obsluhou chyb nebo uklidem
    try:
        # - nacte text jadroveho pocitadla a odstrani mezery
        value = Path(path).read_text().strip()
        # - text max znamena bez limitu; jinak cele cislo
        return int(value) if value != "max" else None
    # - zachyti chybu pristupu nebo neplatnou hodnotu
    except (OSError, ValueError):
        # - chybejici nebo necitelny udaj vrati jako none
        return None


# === metoda: cgroup_paths ===
# najde aktualni skupinu cgroup a jeji rodice uvnitr pripojene hierarchie.
# vstup root: koren pripojene hierarchie cgroup; preda jej volajici
# vstup controller: volitelny ridic starsi cgroup v1; preda jej volajici; vychozi none
def cgroup_paths(root, controller=None):
    # - prevede koren hierarchie na objekt cesty
    root = Path(root)
    # - vyhledavani zacne v koreni hierarchie
    current = root
    # - zacne chraneny blok s obsluhou chyb nebo uklidem
    try:
        # - projde clenstvi procesu ve skupinach cgroup
        for line in Path("/proc/self/cgroup").read_text().splitlines():
            # - rozebere radek na cislo, ridice a cestu
            _, names, relative = line.split(":", 2)
            # - vybere aktualni skupinu v2 nebo zadany ridic v1
            if (controller is None and not names) or (controller is not None and controller in names.split(",")):
                # - sestavi cestu skupiny pod korenem hierarchie
                candidate = root / relative.lstrip("/")
                # - povoli jen existujici cestu bez vystupu pres rodice
                if ".." not in candidate.parts and candidate.is_dir():
                    # - prijme existujici bezpecnou cestu aktualni skupiny
                    current = candidate
                # - ukonci nejblizsi obalujici cyklus
                break
    # - zachyti chybu pristupu nebo neplatnou hodnotu
    except (OSError, ValueError):
        # - tato vetev neprovadi zadnou dalsi akci
        pass
    # - limity rodicovskych skupin nelze prekrocit.
    while True:
        # - postupne vrati aktualni skupinu i rodice
        yield current
        # - v koreni uz nejsou dalsi rodice
        if current == root:
            # - ukonci nejblizsi obalujici cyklus
            break
        # - postoupi k nadrazene skupine cgroup
        current = current.parent


# === metoda: cpu_capacity ===
# spocita dostupne procesory se zohlednenim afinity a kvot linuxoveho kontejneru.
# vstupy: udaje operacniho systemu o prostredcich pouze ke cteni
def cpu_capacity():
    # - nacte pocet logickych procesoru; minimum je jeden
    capacity = os.cpu_count() or 1
    # - linuxovou afinitu cte jen pri dostupne funkci
    if hasattr(os, "sched_getaffinity"):
        # - zacne chraneny blok s obsluhou chyb nebo uklidem
        try:
            # - omezi pocet podle procesoru povolenych systemem
            capacity = min(capacity, len(os.sched_getaffinity(0)))
        # - zachyti chybu souboru nebo systemu
        except OSError:
            # - tato vetev neprovadi zadnou dalsi akci
            pass
    # - ve windows pouzije masku povolenych procesoru
    elif os.name == "nt":
        # - pripravi vystupni masky afinity pro windows
        process, system = ctypes.c_size_t(), ctypes.c_size_t()
        # - masku pouzije jen po uspesnem systemovem volani
        if ctypes.windll.kernel32.GetProcessAffinityMask(
            # - pevna hodnota pouzita v teto operaci
            ctypes.c_void_p(-1), ctypes.byref(process), ctypes.byref(system)
        ):
            # - spocita povolene procesory podle jednicek v masce
            capacity = min(capacity, process.value.bit_count())
    # - projde vlastni i nadrazene skupiny cgroup v2
    for path in cgroup_paths("/sys/fs/cgroup"):
        # - zacne chraneny blok s obsluhou chyb nebo uklidem
        try:
            # - nacte kvotu a periodu procesoru cgroup v2
            quota, period = (path / "cpu.max").read_text().split()
            # - pouze omezenou kvotu prevede na pocet cpu
            if quota != "max" and int(period) > 0:
                # - prevede pomer kvoty a periody na pocet cpu
                capacity = min(capacity, math.ceil(int(quota) / int(period)))
        # - zachyti chybu pristupu nebo neplatnou hodnotu
        except (OSError, ValueError):
            # - tato vetev neprovadi zadnou dalsi akci
            pass
    # - zkusi obe bezna umisteni ridice cpu v1
    for root in ("/sys/fs/cgroup/cpu", "/sys/fs/cgroup/cpu,cpuacct"):
        # - projde skupinu cpu v1 i jeji rodice
        for path in cgroup_paths(root, "cpu"):
            # - nacte povoleny cas procesoru cgroup v1
            quota = read_number(path / "cpu.cfs_quota_us")
            # - nacte delku periody kvoty cgroup v1
            period = read_number(path / "cpu.cfs_period_us")
            # - kvotu pouzije jen pri platnych kladnych hodnotach
            if quota is not None and quota > 0 and period:
                # - omezi dostupne cpu take starsi kvotou
                capacity = min(capacity, math.ceil(quota / period))
    # - vrati dostupny pocet cpu, nejmene jeden
    return max(1, capacity)


# === metoda: available_memory ===
# nacte dostupnou fyzickou pamet a uplatni prisnejsi limity kontejneru.
# vstupy: pocitadla systemu a cgroup pouze ke cteni
def available_memory():
    # - pripravi seznam dostupnych pametovych limitu
    values = []
    # - pro windows pouzije systemovou pametovou strukturu
    if os.name == "nt":
        # - windows poskytuje dostupnou fyzickou pamet v bajtech.
        class MemoryStatus(ctypes.Structure):
            # - definuje poradi a sirku poli struktury windows
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                # - kazdemu pametovemu poli priradi 64bitove cele cislo
                (name, ctypes.c_uint64) for name in (
                    # - textova hodnota zapsana primo v kodu
                    "total", "available", "page_total", "page_available",
                    # - textova hodnota zapsana primo v kodu
                    "virtual_total", "virtual_available", "extended",
                )
            ]
        # - vytvori pametovou strukturu podle rozhrani windows
        status = MemoryStatus()
        # - preda windows velikost vytvorene struktury v bajtech
        status.length = ctypes.sizeof(status)
        # - hodnotu pouzije jen pri uspesnem volani windows
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            # - prida dostupne fyzicke bajty ze systemu windows
            values.append(status.available)
    # - jinak se provede tato nahradni vetev
    else:
        # - zacne chraneny blok s obsluhou chyb nebo uklidem
        try:
            # - projde radky informaci linuxu o pameti
            for line in Path("/proc/meminfo").read_text().splitlines():
                # - vybere radek s dostupnou fyzickou pameti
                if line.startswith("MemAvailable:"):
                    # - prevede dostupne kilobajty linuxu na bajty
                    values.append(int(line.split()[1]) * 1024)
                    # - ukonci nejblizsi obalujici cyklus
                    break
        # - zachyti chybu pristupu nebo neplatnou hodnotu
        except (OSError, ValueError):
            # - tato vetev neprovadi zadnou dalsi akci
            pass
    # - projde pametove limity cgroup v2 a rodicu
    for path in cgroup_paths("/sys/fs/cgroup"):
        # - nacte pametovy strop a spotrebu cgroup v2
        maximum, used = read_number(path / "memory.max"), read_number(path / "memory.current")
        # - volnou pamet spocita jen z obou udaju
        if maximum is not None and used is not None:
            # - prida nezaporny zbytek pameti teto skupiny
            values.append(max(0, maximum - used))
    # - projde pametove limity starsi cgroup v1
    for path in cgroup_paths("/sys/fs/cgroup/memory", "memory"):
        # - nacte pametovy strop starsi cgroup v1
        maximum = read_number(path / "memory.limit_in_bytes")
        # - nacte spotrebu starsi cgroup v1
        used = read_number(path / "memory.usage_in_bytes")
        # - ignoruje chybejici nebo prakticky neomezeny strop
        if maximum is not None and used is not None and maximum < 1 << 60:
            # - prida nezaporny zbytek starsi pametove kvoty
            values.append(max(0, maximum - used))
    # - vrati nejprisnejsi dostupnou pamet, jinak none
    return min(values) if values else None




# ****************************************************************************
# *** navic | automaticky pocet procesu podle cpu a pameti ***
# otazka: kde se rozhodne, kolik procesu se ma pouzit?
# - cpu_capacity zohledni dostupne procesory, afinitu a kvoty kontejneru.
# - available_memory nacte dostupnou pamet a limity cgroup.
# - odhad spotreby pracovnika a rezerva omezi automaticky vyber na 1 az 32.
# - requested ponecha rucni maximum; none znamena automatiku.
# - jde o odhad, nikoli namerene nebo zarucene optimalni nastaveni.
# ****************************************************************************

# === metoda: process_budget ===
# zvoli omezeny automaticky pocet procesu; nejde o namerene optimum.
# vstup snapshot: nemenny snimek vstupu; sestavi jej planovaci sluzba
# vstup requested: rucni maximum procesu; ze vstupu, none znamena automatiku; vychozi none
def process_budget(snapshot, requested=None):
    # - zjisti dostupne procesory a volnou pamet
    cpus, memory = cpu_capacity(), available_memory()
    # - ponecha vykonovou rezervu pro koordinator
    cpu_budget = cpus - 1 if cpus >= 4 else cpus
    # - zmeri pocet bajtu vstupu zapsaneho jako json
    payload_bytes = len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
    # - odhaduje pocet polozek mezipameti podle vstupu
    cache_entries = min(8192, len(snapshot["employees"]) * len(snapshot["dates"]) * 2)
    # - jde o opatrny odhad.
    worker_bytes = 64 * MIB + payload_bytes * 6 + cache_entries * 1024
    # - vychozi pametovy limit je maximum aplikace
    memory_budget = MAX_PROCESSES
    # - pamet omezi jen pri dostupnem mereni
    if memory is not None:
        # - ponecha pametovou rezervu mezi 64 a 512 mib
        reserve = min(512 * MIB, max(64 * MIB, memory // 10))
        # - celociselne vydeli zbylou pamet odhadem na proces
        memory_budget = (memory - reserve) // worker_bytes
        # - odmitne spusteni pri nedostatku pameti i pro jeden proces
        if memory_budget < 1:
            # - ohlasi nedostatek pameti pro spusteni vypoctu
            raise RuntimeError("Pro výpočet teď není dostatek dostupné paměti.")
        # - odmitne rucni pocet presahujici odhad dostupne pameti
        if requested is not None and requested > memory_budget:
            # - odmitne rucni pocet nad dostupnou pameti
            raise ValueError(f"Pro dostupnou paměť zvol nejvýše {min(MAX_PROCESSES, memory_budget)} procesů nebo automatický režim.")
    # - zvoli nejprisnejsi omezeni cpu, pameti a aplikace
    automatic = max(1, min(MAX_PROCESSES, cpu_budget, memory_budget))
    # - pouzije automatiku, nebo pozadovane rucni maximum
    selected = automatic if requested is None else requested
    # - vrati zvoleny pocet a podklady rozhodnuti
    return dict(processes=selected, selection="auto" if requested is None else "manual",
                # - available_cpus: zjisteny pocet povolenych procesoru
                # - available_memory_bytes: dostupna pamet v bajtech
                available_cpus=cpus, available_memory_bytes=memory,
                # - estimated_worker_bytes: odhad pameti jednoho pracovnika
                # - recommended_processes: odhadovany automaticky pocet procesu
                estimated_worker_bytes=worker_bytes, recommended_processes=automatic)
