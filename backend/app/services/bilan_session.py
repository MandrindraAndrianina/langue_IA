"""Création et lecture des bilans de fin de session (US158).

Le backend reste l'autorité : il vérifie l'accès au parcours, construit le contexte (langue/référentiel/niveau),
appelle le service IA hors connexion PostgreSQL, revalide la réponse puis persiste le bilan. Une panne de l'IA
remonte une erreur explicite ; aucun contenu d'apprenant n'est journalisé.
"""

import logging
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import SessionLocal
from app.models import BilanSession, Formateur, Parcours, TestDiagnostic, Utilisateur
from app.schemas.bilan import BilanFormateurOut, BilanSessionCreate, BilanSessionOut, ErreurRecurrenteOut
from app.schemas.ia import ContexteApprenantIA, EntreeBilanIA, MessageHistoriqueIA, RequeteBilanIA
from app.services.analyse_diagnostic import LANGUES_IA, NIVEAUX_IA
from app.services.ia import ErreurServiceIA, analyser_bilan_session

logger = logging.getLogger(__name__)


class CodeErreurBilan(StrEnum):
    PARCOURS_INCONNU = "parcours_inconnu"
    IA_NON_DISPONIBLE_POUR_LANGUE = "ia_non_disponible_pour_langue"
    IA_TIMEOUT = "ia_timeout"
    IA_INDISPONIBLE = "ia_indisponible"
    IA_REPONSE_INVALIDE = "ia_reponse_invalide"


class ErreurBilan(Exception):
    def __init__(self, code: CodeErreurBilan) -> None:
        self.code = code
        super().__init__(code.value)


def _code_pour_erreur_ia(code: str) -> CodeErreurBilan:
    if code in ("timeout", "http_504"):
        return CodeErreurBilan.IA_TIMEOUT
    if code in ("non_configure", "indisponible", "http_503", "http_429"):
        return CodeErreurBilan.IA_INDISPONIBLE
    return CodeErreurBilan.IA_REPONSE_INVALIDE


def _preparer(id_user: int, id_parcours: int, corps: BilanSessionCreate) -> tuple[RequeteBilanIA, int, str, str]:
    """Contrôler l'accès au parcours et construire la requête IA à partir de valeurs détachées de la session."""
    with SessionLocal() as db:
        parcours = db.scalar(
            select(Parcours)
            .join(TestDiagnostic, TestDiagnostic.id_test == Parcours.id_test)
            .where(Parcours.id_parcours == id_parcours, TestDiagnostic.id_apprenant == id_user)
        )
        if parcours is None:
            raise ErreurBilan(CodeErreurBilan.PARCOURS_INCONNU)

        code_langue = parcours.langue.code
        referentiel = "HSK" if code_langue == "zh" else "CECRL"
        test = parcours.test_diagnostic
        niveau = (test.niveau_final or test.niveau).code
        if code_langue not in LANGUES_IA or niveau not in NIVEAUX_IA[referentiel]:
            raise ErreurBilan(CodeErreurBilan.IA_NON_DISPONIBLE_POUR_LANGUE)

        requete = RequeteBilanIA(
            request_id=uuid4(),
            contexte=ContexteApprenantIA(
                code_langue=code_langue,
                referentiel=referentiel,
                niveau_preliminaire=niveau,
                lecon_atteinte=parcours.lecon_atteinte,
            ),
            entree=EntreeBilanIA(historique=[MessageHistoriqueIA(**m.model_dump()) for m in corps.historique]),
        )
        return requete, parcours.id_parcours, code_langue, niveau


def creer_bilan_session(id_user: int, id_parcours: int, corps: BilanSessionCreate) -> BilanSessionOut:
    """Synthétiser les erreurs récurrentes d'une session puis enregistrer le bilan."""
    requete, id_parcours_valide, code_langue, niveau = _preparer(id_user, id_parcours, corps)

    try:
        enveloppe = analyser_bilan_session(requete)
    except ErreurServiceIA as erreur:
        logger.warning("Bilan IA indisponible (parcours=%s, code=%s)", id_parcours, erreur.code)
        raise ErreurBilan(_code_pour_erreur_ia(erreur.code)) from None

    erreurs = [erreur.model_dump() for erreur in enveloppe.resultat.erreurs]
    with SessionLocal() as db:
        bilan = BilanSession(
            id_apprenant=id_user,
            id_parcours=id_parcours_valide,
            code_langue=code_langue,
            niveau=niveau,
            erreurs=erreurs,
        )
        db.add(bilan)
        db.commit()
        db.refresh(bilan)
        return _bilan_out(bilan)


def _bilan_out(bilan: BilanSession) -> BilanSessionOut:
    return BilanSessionOut(
        id_bilan=bilan.id_bilan,
        id_parcours=bilan.id_parcours,
        code_langue=bilan.code_langue,
        niveau=bilan.niveau,
        date_creation=bilan.date_creation,
        erreurs=[ErreurRecurrenteOut.model_validate(e) for e in (bilan.erreurs or [])],
    )


def lister_bilans_formateur(id_formateur: int) -> list[BilanFormateurOut]:
    """Bilans des apprenants pour les langues enseignées par le formateur (les plus récents d'abord)."""
    with SessionLocal() as db:
        formateur = db.scalar(
            select(Formateur)
            .where(Formateur.id_user == id_formateur)
            .options(selectinload(Formateur.langues_enseignees))
        )
        codes = [langue.code for langue in (formateur.langues_enseignees if formateur else [])]
        if not codes:
            return []
        lignes = db.execute(
            select(BilanSession, Utilisateur)
            .join(Utilisateur, Utilisateur.id_user == BilanSession.id_apprenant)
            .where(BilanSession.code_langue.in_(codes))
            .order_by(BilanSession.date_creation.desc(), BilanSession.id_bilan.desc())
            .limit(100)
        ).all()
        return [
            BilanFormateurOut(
                **_bilan_out(bilan).model_dump(),
                prenom_apprenant=utilisateur.prenom,
                nom_apprenant=utilisateur.nom,
            )
            for bilan, utilisateur in lignes
        ]
