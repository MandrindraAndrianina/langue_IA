"""Ateliers de démonstration (SEED_DEMO=true) : 6 ateliers à venir en anglais et en français, niveaux B1 et B2.

Animés par les deux formateurs de démonstration, chacun dans sa seule langue (formateur@ : anglais, formateur2@ :
français), sans chevauchement pour un même formateur. Les dates partent de la date du jour (jeudi prochain, 16 h à
Antananarivo). Idempotent : un atelier de démonstration est reconnu à son titre et n'est jamais recréé ni modifié.

Pour que l'apprenant de démonstration puisse réserver sans passer le test (R6), il reçoit un diagnostic TERMINE en
anglais au niveau B2, seulement s'il n'a encore aucun diagnostic terminé dans cette langue. Ce diagnostic n'a ni
réponses ni parcours : il ne sert qu'au niveau courant des ateliers ; un vrai test passé ensuite, plus récent,
devient le niveau courant.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hacher_mot_de_passe
from app.models import (
    Atelier,
    Formateur,
    Langue,
    Niveau,
    Role,
    StatutAtelier,
    StatutDiagnostic,
    StatutUtilisateur,
    TestDiagnostic,
    Utilisateur,
)

# Madagascar : UTC+3 toute l'année (pas d'heure d'été) ; les dates sont enregistrées en UTC
FUSEAU_CENTRE = timezone(timedelta(hours=3))
JEUDI = 3

# Second formateur de démonstration (hors COMPTES_DEMO, qui garde un compte par rôle), même mot de passe
EMAIL_FORMATEUR_2 = "formateur2@digitheque.mg"
# Niveau courant de l'apprenant de démonstration (compte de app/seed.py)
EMAIL_APPRENANT_DEMO = "apprenant@digitheque.mg"
LANGUE_NIVEAU_APPRENANT_DEMO = ("en", "B2")


@dataclass(frozen=True)
class AtelierDemo:
    titre: str
    description: str
    code_langue: str
    code_niveau: str
    email_formateur: str
    jours_apres_jeudi: int
    heure: int
    duree: int
    capacite: int
    salle: str


ATELIERS_DEMO = (
    AtelierDemo(
        "Small talk au quotidien",
        "Engager et relancer une conversation simple : se présenter, parler de son travail et de ses loisirs.",
        "en", "B1", "formateur@digitheque.mg", 0, 16, 90, 8, "S001",
    ),
    AtelierDemo(
        "Débat : la ville de demain",
        "Défendre un point de vue, nuancer et réagir aux arguments des autres participants.",
        "en", "B2", "formateur@digitheque.mg", 1, 18, 90, 10, "S002",
    ),
    AtelierDemo(
        "Simulation d'entretien d'embauche",
        "Présenter son parcours, répondre aux questions d'un recruteur et poser les siennes.",
        "en", "B2", "formateur@digitheque.mg", 2, 10, 120, 9, "S003",
    ),
    AtelierDemo(
        "Café-conversation",
        "Échanges libres autour de l'actualité et de la vie quotidienne, dans une ambiance détendue.",
        "fr", "B1", EMAIL_FORMATEUR_2, 1, 16, 60, 8, "S004",
    ),
    AtelierDemo(
        "Exposé et débat",
        "Préparer un court exposé, le présenter puis animer la discussion qui suit.",
        "fr", "B2", EMAIL_FORMATEUR_2, 7, 16, 90, 10, "S005",
    ),
    AtelierDemo(
        "Raconter un voyage",
        "Raconter une expérience au passé, décrire des lieux et exprimer ses impressions.",
        "fr", "B1", EMAIL_FORMATEUR_2, 7, 18, 60, 8, "S006",
    ),
)  # fmt: skip


def prochain_jeudi(aujourd_hui: date) -> date:
    """Le jeudi strictement après aujourd'hui (un jeudi donne le jeudi suivant)."""
    return aujourd_hui + timedelta(days=(JEUDI - aujourd_hui.weekday() - 1) % 7 + 1)


def date_heure_demo(demo: AtelierDemo, aujourd_hui: date) -> datetime:
    jour = prochain_jeudi(aujourd_hui) + timedelta(days=demo.jours_apres_jeudi)
    return datetime.combine(jour, time(demo.heure), tzinfo=FUSEAU_CENTRE).astimezone(UTC)


def charger_second_formateur(db: Session, mot_de_passe: str) -> None:
    """Crée formateur2@digitheque.mg (français) s'il n'existe pas ; ne modifie jamais un compte existant."""
    if db.scalar(select(Utilisateur.id_user).where(Utilisateur.email == EMAIL_FORMATEUR_2)) is not None:
        return
    utilisateur = Utilisateur(
        prenom="Lova",
        nom="RAZAFY",
        email=EMAIL_FORMATEUR_2,
        mot_de_passe=hacher_mot_de_passe(mot_de_passe),
        role=Role.FORMATEUR,
        statut=StatutUtilisateur.ACTIF,
    )
    utilisateur.formateur = Formateur(
        type_contrat="VACATAIRE",
        certifications="DAEFLE, habilitation examinateur DELF",
        langue_enseignee=db.scalar(select(Langue).where(Langue.code == "fr")),
    )
    db.add(utilisateur)
    db.commit()


def charger_niveau_apprenant_demo(db: Session) -> bool:
    """Donne à l'apprenant de démonstration un diagnostic TERMINE (anglais, B2) s'il n'en a aucun dans cette langue.

    Renvoie vrai si le diagnostic a été créé. Ne fait rien si le compte de démonstration n'existe pas.
    """
    code_langue, code_niveau = LANGUE_NIVEAU_APPRENANT_DEMO
    apprenant = db.scalar(select(Utilisateur).where(Utilisateur.email == EMAIL_APPRENANT_DEMO))
    langue = db.scalar(select(Langue).where(Langue.code == code_langue))
    niveau = db.scalar(select(Niveau).where(Niveau.code == code_niveau))
    if apprenant is None or apprenant.apprenant is None or langue is None or niveau is None:
        return False
    deja_termine = db.scalar(
        select(TestDiagnostic.id_test).where(
            TestDiagnostic.id_apprenant == apprenant.id_user,
            TestDiagnostic.id_langue == langue.id_langue,
            TestDiagnostic.statut == StatutDiagnostic.TERMINE,
        )
    )
    if deja_termine is not None:
        return False
    db.add(
        TestDiagnostic(
            id_apprenant=apprenant.id_user,
            id_langue=langue.id_langue,
            id_niveau=niveau.id_niveau,
            id_niveau_final=niveau.id_niveau,
            statut=StatutDiagnostic.TERMINE,
            date_fin=datetime.now(UTC),
        )
    )
    db.commit()
    return True


def charger_ateliers_demo(db: Session, aujourd_hui: date | None = None) -> int:
    """Crée les ateliers de démonstration absents ; renvoie le nombre d'ateliers créés.

    Ne fait rien pour un atelier dont le formateur de démonstration n'existe pas (comptes non chargés).
    """
    aujourd_hui = aujourd_hui or date.today()
    titres_existants = set(db.scalars(select(Atelier.titre).where(Atelier.titre.in_([a.titre for a in ATELIERS_DEMO]))))
    langues = {langue.code: langue for langue in db.scalars(select(Langue))}
    niveaux = {niveau.code: niveau for niveau in db.scalars(select(Niveau))}
    formateurs = {
        u.email: u.id_user
        for u in db.scalars(
            select(Utilisateur).where(Utilisateur.email.in_({a.email_formateur for a in ATELIERS_DEMO}))
        )
        if u.formateur is not None
    }
    creees = 0
    for demo in ATELIERS_DEMO:
        if demo.titre in titres_existants or demo.email_formateur not in formateurs:
            continue
        db.add(
            Atelier(
                titre=demo.titre,
                description=demo.description,
                date_heure=date_heure_demo(demo, aujourd_hui),
                duree=demo.duree,
                capacite_max=demo.capacite,
                salle=demo.salle,
                statut=StatutAtelier.OUVERT,
                id_langue=langues[demo.code_langue].id_langue,
                id_niveau=niveaux[demo.code_niveau].id_niveau,
                id_formateur=formateurs[demo.email_formateur],
            )
        )
        creees += 1
    db.commit()
    return creees
