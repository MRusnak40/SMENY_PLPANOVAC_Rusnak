"""ulozene globalni nastaveni a sledovani ovlivnenych vstupu."""
# - vstupy: hodnota dodana volajicim routerem

# - databazove modely, relace a dotazy
from sqlalchemy.orm import Session

# - tridy projektovych databazovych tabulek
from models import User
# - schemata vstupu a odpovedi projektu
from schemas import SettingsPayload
# - databazove dotazy a prace s tabulkami
from sqlalchemy import delete
# - tridy zaznamu projektovych databazovych tabulek
from models import Settings, CoverageProfile
# - projektove sluzby obchodnich operaci
from services import data as shared




# ****************************************************************************
# *** povinne [p04] a vlastni [v11.02] | ulozeni nastaveni ***
# otazka: kde se nastaveni vedeni skutecne uklada?
# - zakladni pole se zapisi do jedineho zaznamu nastaveni.
# - coverage profily a replace_limits ulozi pokrocila pravidla.
# - db.commit potvrdi zmeny v postgresql; workspace je znovu nacte.
# - shared.stale upozorni na zmeny vstupu bez prepsani beziciho snimku.
# ****************************************************************************

# === metoda: save_settings ===
# ulozi overene obsazeni, limity a dalsi nastaveni planovani.
# vstup db: otevrena databazova relace od volajiciho
# vstup data: overeny vstup od volajiciho nebo fastapi
# vstup actor: prihlaseny ucet od volajiciho routeru
# vraci: zadna navratova hodnota
def save_settings(db: Session, data: SettingsPayload, actor: User) -> None:
    """vytvori nebo upravi jediny zaznam nastaveni s id 1 a dohleda id kvalifikace.

        ulozi pole formulare a oznaci bezici i pozastavene vypocty za zastarale
        bez zmeny jejich vstupnich snimku. existujici data uzaverek ponecha;
        nova hodnota odstupu plati pro nova obdobi. zmeny potvrdi zaroven."""
    # - provede overenou operaci sluzby
    shared.manager(actor)
    # - pred overenim vstupu zamkne menici operace
    shared.lock_inputs(db)
    # - odmitne rozporna prekryvajici se pravidla limitu
    shared.check_rules(data.limit_rules, True)
    # - overene hodnoty pripravene k ulozeni
    values = data.model_dump(exclude={"qualification", "coverage_profiles", "limit_rules"})
    # - vybrany databazovy zaznam
    row = db.get(Settings, 1)
    # - overi chybejici data
    if row is None:
        # - vybrany databazovy zaznam
        row = Settings(id=1)
        # - prida zaznam do databazove relace
        db.add(row)
    # - projde nazvy a hodnoty zakladniho nastaveni
    for key, value in values.items():
        # - ulozi hodnotu nastaveni pod danym nazvem
        setattr(row, key, value)
    # - prevede nazev kvalifikace na databazovy identifikator
    row.qualification_id = shared.qualification_id(db, data.qualification)
    # - provede pripraveny sql prikaz
    db.execute(delete(CoverageProfile))
    # - projde zadane pokrocile profily obsazeni
    for profile in data.coverage_profiles:
        # - prida zaznam do databazove relace
        db.add(CoverageProfile(**profile.model_dump(exclude={"qualification"}),
                              # - qualification_id: odkaz na ulozenou kvalifikaci
                              qualification_id=shared.qualification_id(db, profile.qualification)))
    # - nahradi overena ulozena pravidla limitu
    shared.replace_limits(db, data.limit_rules)
    # - uzaverky existujicich obdobi zustavaji zachovane.
    shared.stale(db)
    # - potvrdi vsechny souvisejici zmeny zaroven
    db.commit()
