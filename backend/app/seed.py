"""Données de départ, sans doublon si on relance : `python -m app.seed` (lancé au démarrage du conteneur).

- Référentiel, toujours : les 5 langues du centre, leurs certifications, les niveaux CECRL et HSK, les formules.
  Les valeurs reprennent celles du frontend en mode simulé (frontend/src/mocks). Les certifications ne sont
  ajoutées qu'à une langue qui n'en a encore aucune : celles que l'administrateur a modifiées sont conservées.
- Comptes de démonstration (un par rôle, mot de passe Demo2026), seulement si SEED_DEMO=true :
  ce sont les comptes proposés sur la page de connexion. Jamais en production. Le formateur enseigne l'anglais.
- Banque de démonstration du diagnostic (5 langues, 20 questions chacune), seulement si
  SEED_DEMO=true (`app/seed_diagnostic.py`).
- Exercices de la leçon 1 du parcours (anglais, A1), seulement si SEED_DEMO=true (app/seed_parcours.py).
- 6 ateliers à venir (anglais et français, B1 et B2), un second formateur qui en anime la moitié et un
  diagnostic terminé (anglais, B2) pour que l'apprenant de démonstration puisse réserver, seulement si
  SEED_DEMO=true (app/seed_ateliers.py).

Relancer à la main (Docker) : `make seed`, ou `docker compose exec backend python -m app.seed`.
"""

import logging
import os
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import hacher_mot_de_passe
from app.models import (
    Abonnement,
    Administrateur,
    Apprenant,
    Certification,
    Formateur,
    Formule,
    Langue,
    Niveau,
    Permission,
    Role,
    RoleRBAC,
    StatutAbonnement,
    StatutUtilisateur,
    Utilisateur,
)
from app.models.enums import CODES
from app.models.roles import DROITS_PAR_ROLE, PERMISSIONS_INITIALES
from app.seed_ateliers import charger_ateliers_demo, charger_niveau_apprenant_demo, charger_second_formateur
from app.seed_diagnostic import charger_questions_demo
from app.seed_parcours import charger_parcours_demo

logger = logging.getLogger(__name__)

LANGUES = [("fr", "Français"), ("en", "Anglais"), ("zh", "Mandarin"), ("it", "Italien"), ("de", "Allemand")]
# Certifications préparées ou reconnues pour chaque langue (association Langue 1 — 0..* Certification)
CERTIFICATIONS = {
    "fr": ["DALF", "DELF", "TCF"],
    "en": ["Cambridge English", "IELTS", "TOEFL", "TOEIC"],
    "zh": ["HSK"],
    "it": ["CELI", "CILS"],
    "de": ["Goethe-Zertifikat", "TestDaF"],
}

CECRL = [
    ("A1", "Débutant"),
    ("A2", "Élémentaire"),
    ("B1", "Intermédiaire"),
    ("B2", "Intermédiaire avancé"),
    ("C1", "Avancé"),
    ("C2", "Maîtrise"),
]
HSK = [
    ("HSK 1", "Mandarin – débutant"),
    ("HSK 2", "Mandarin – élémentaire"),
    ("HSK 3", "Mandarin – intermédiaire"),
    ("HSK 4", "Mandarin – intermédiaire avancé"),
    ("HSK 5", "Mandarin – avancé"),
    ("HSK 6", "Mandarin – maîtrise"),
]

# (libellé, prix mensuel en Ariary, durée en mois, heures, ateliers) : couvrent toutes les langues
FORMULES = [("Simple", 60000, 1, 6, 1), ("Luxe", 100000, 3, 12, 3), ("Premium", 150000, 6, 24, 6)]

MOT_DE_PASSE_DEMO = "Demo2026"
COMPTES_DEMO = [
    (Role.APPRENANT, "Rova", "RAKOTO", "apprenant@digitheque.mg"),
    (Role.FORMATEUR, "Hery", "RANDRIA", "formateur@digitheque.mg"),
    (Role.ADMINISTRATEUR, "Fanja", "RASOA", "admin@digitheque.mg"),
]


def charger_referentiel(db: Session) -> None:
    niveaux: dict[str, Niveau] = {n.code: n for n in db.scalars(select(Niveau))}
    for code, libelle in CECRL + HSK:
        if code not in niveaux:
            niveaux[code] = Niveau(code=code, libelle=libelle)
            db.add(niveaux[code])

    langues = {langue.code: langue for langue in db.scalars(select(Langue))}
    for code, libelle in LANGUES:
        # Mandarin : niveaux HSK ; langues européennes : niveaux CECRL.
        ouverts = HSK if code == "zh" else CECRL
        langue = langues.get(code)
        if langue is None:
            langue = Langue(code=code, libelle=libelle, niveaux=[niveaux[c] for c, _ in ouverts])
            db.add(langue)
        else:
            codes_ouverts = {niveau.code for niveau in langue.niveaux}
            langue.niveaux.extend(niveaux[c] for c, _ in ouverts if c not in codes_ouverts)
        # Seulement pour une langue sans certification (nouvelle, ou antérieure à l'association)
        if not langue.certifications:
            langue.certifications = [Certification(libelle=c) for c in CERTIFICATIONS[code]]

    existantes = set(db.scalars(select(Formule.libelle)))
    for libelle, prix, duree, heures, ateliers in FORMULES:
        if libelle not in existantes:
            db.add(
                Formule(
                    libelle=libelle, prix_mensuel=prix, duree_mois=duree, quota_heures=heures, quota_ateliers=ateliers
                )
            )
    db.commit()


def charger_roles_et_permissions(db: Session) -> None:
    """Crée les rôles RBAC de base sans réinitialiser les permissions configurées."""
    roles_existants = {role.code: role for role in db.scalars(select(RoleRBAC))}
    nouveaux_roles: set[str] = set()
    for role in Role:
        if role.value not in roles_existants:
            role_rbac = RoleRBAC(
                id_role=CODES[Role][role],
                code=role.value,
                libelle={
                    Role.APPRENANT: "Apprenant",
                    Role.FORMATEUR: "Formateur",
                    Role.ADMINISTRATEUR: "Administrateur",
                }[role],
            )
            db.add(role_rbac)
            roles_existants[role.value] = role_rbac
            nouveaux_roles.add(role.value)

    permissions_existantes = {permission.code: permission for permission in db.scalars(select(Permission))}
    for code, description in PERMISSIONS_INITIALES:
        if code not in permissions_existantes:
            permission = Permission(code=code, description=description)
            db.add(permission)
            permissions_existantes[code] = permission

    db.flush()
    for role_code in nouveaux_roles:
        roles_existants[role_code].permissions = [permissions_existantes[code] for code in DROITS_PAR_ROLE[role_code]]
    db.commit()


def charger_comptes_demo(db: Session) -> None:
    for role, prenom, nom, email in COMPTES_DEMO:
        if db.scalar(select(Utilisateur.id_user).where(Utilisateur.email == email)) is not None:
            continue
        utilisateur = Utilisateur(
            prenom=prenom,
            nom=nom,
            email=email,
            mot_de_passe=hacher_mot_de_passe(MOT_DE_PASSE_DEMO),
            role=role,
            statut=StatutUtilisateur.ACTIF,
        )
        if role == Role.APPRENANT:
            # Anglais et français : le diagnostic ne propose que les langues choisies à l'inscription.
            langues = db.scalars(select(Langue).where(Langue.code.in_(["en", "fr"])).order_by(Langue.code)).all()
            formule = db.scalar(select(Formule).where(Formule.libelle == "Luxe"))
            utilisateur.apprenant = Apprenant(date_naissance=date(2000, 5, 1), langues=list(langues))
            if formule:
                utilisateur.apprenant.abonnements.append(
                    Abonnement(
                        formule=formule,
                        date_debut=date.today(),
                        date_fin=date.today() + timedelta(days=365),
                        statut=StatutAbonnement.ACTIF,
                        quota_heures=formule.quota_heures,
                        quota_ateliers=formule.quota_ateliers,
                    )
                )
        elif role == Role.FORMATEUR:
            # Un formateur n'enseigne qu'une langue : l'anglais (le second formateur, le français)
            utilisateur.formateur = Formateur(
                type_contrat="CDI",
                certifications="CELTA, habilitation examinateur IELTS",
                langue_enseignee=db.scalar(select(Langue).where(Langue.code == "en")),
            )
        else:
            utilisateur.administrateur = Administrateur(niveau_acces=3)
        db.add(utilisateur)
    db.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as db:
        charger_roles_et_permissions(db)
        charger_referentiel(db)
        logger.info("Référentiel chargé : langues, niveaux, formules.")
        if os.getenv("SEED_DEMO", "false").lower() == "true":
            charger_comptes_demo(db)
            logger.info("Comptes de démonstration chargés (mot de passe %s).", MOT_DE_PASSE_DEMO)
            creees = charger_questions_demo(db)
            logger.info("Questions de diagnostic de démonstration : %d ajoutée(s).", creees)
            exercices = charger_parcours_demo(db)
            logger.info("Exercices de démonstration du parcours (leçon 1) : %d ajouté(s).", exercices)
            charger_second_formateur(db, MOT_DE_PASSE_DEMO)
            ateliers = charger_ateliers_demo(db)
            logger.info("Ateliers de démonstration : %d ajouté(s).", ateliers)
            if charger_niveau_apprenant_demo(db):
                logger.info("Apprenant de démonstration : niveau B2 en anglais enregistré (diagnostic terminé).")


if __name__ == "__main__":
    main()
