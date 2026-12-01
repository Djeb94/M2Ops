# --- Étape 1 : installation des dépendances ---
    FROM python:3.12-slim AS build
    WORKDIR /app
    COPY requirements.txt .
    RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
    
    # --- Étape 2 : image finale, petite et sans root ---
    FROM python:3.12-slim AS runtime
    WORKDIR /app
    COPY --from=build /install /usr/local
    # Modèle d'embeddings téléchargé à la construction (avant le code : pas re-téléchargé
    # à chaque modification), puis plus aucun accès réseau à l'exécution (HF_HUB_OFFLINE).
    COPY config/ ./config/
    RUN python -c "import yaml; from fastembed import TextEmbedding; \
    c = yaml.safe_load(open('config/clustering.yaml'))['embeddings']; \
    TextEmbedding(model_name=c['modele'], cache_dir=c['dossier_modeles'])"
    ENV HF_HUB_OFFLINE=1
    COPY src/ ./src/
    COPY sources.csv ./
    # Commit de l'image : tracé par le registre (par_qui) quand l'app promeut sa config.
    ARG GIT_SHA=locale
    ENV GIT_SHA=$GIT_SHA
    COPY migrations/ ./migrations/
    ENV PYTHONPATH=/app/src \
        PYTHONUNBUFFERED=1
    RUN useradd --create-home gazette && mkdir -p /app/articles_bruts && chown gazette /app/articles_bruts \
        && chown -R gazette /app/modeles
    USER gazette
    CMD ["python", "-m", "gazette.flow"]

    # --- Étape 3 : runtime + outils de test (jamais déployée) ---
    FROM runtime AS test
    USER root
    COPY requirements-dev.txt pyproject.toml ./
    RUN pip install --no-cache-dir -r requirements-dev.txt
    COPY tests/ ./tests/
    CMD ["sh", "-c", "ruff check . && pytest -v"]