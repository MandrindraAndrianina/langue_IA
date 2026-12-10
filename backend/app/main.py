"""Point d'entrée du backend FastAPI : routes /api/v1, photos sous /media, santé sous /health."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.api.routes.ateliers import gerer_erreur_atelier
from app.core.config import get_settings
from app.services.ateliers import ErreurAtelier

settings = get_settings()

app = FastAPI(
    title="Centre de langues IA — API",
    version="0.1.0",
    description="API du centre de langues La Digithèque (contrat : docs/api/contrat-frontend.md).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(api_router)
# Erreurs métier des ateliers : {"detail": message, "code": CODE}
app.add_exception_handler(ErreurAtelier, gerer_erreur_atelier)

# Photos de profil, en lecture publique (le chemin est enregistré dans Utilisateur.photo_url)
(settings.media_dir / "photos").mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.get("/health", tags=["supervision"])
def health() -> dict[str, str]:
    """Utilisée par le healthcheck Docker et la supervision."""
    return {"status": "ok", "service": "backend"}
