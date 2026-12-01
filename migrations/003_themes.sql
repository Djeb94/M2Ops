-- 003 : tables du TD 5. Un run de regroupement = une ligne de runs ; ses thèmes et ses
-- affectations pointent vers lui : on sait quel run a produit les thèmes en base.

-- Cache des vecteurs : un article n'est vectorisé qu'une fois par modèle.
CREATE TABLE IF NOT EXISTS embeddings (
    article_id text   NOT NULL REFERENCES articles_propres(id),
    modele     text   NOT NULL,
    vecteur    real[] NOT NULL,
    cree_le    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (article_id, modele)
);

-- Traçage : données, paramètres, métriques. Les artefacts sont themes et articles_themes.
CREATE TABLE IF NOT EXISTS runs (
    run_id         text PRIMARY KEY,               -- id du flow run Prefect
    demarre_le     timestamptz NOT NULL DEFAULT now(),
    termine_le     timestamptz,
    statut         text NOT NULL DEFAULT 'en_cours',  -- en_cours, ok, echec
    fenetre_debut  timestamptz NOT NULL,
    fenetre_fin    timestamptz NOT NULL,
    nb_articles    integer NOT NULL,
    hash_entree    text NOT NULL,                  -- sha256 des (id, titre, resume) triés par id
    modele         text NOT NULL,
    modele_version text NOT NULL,                  -- révision Hugging Face + version de fastembed
    params         jsonb NOT NULL,                 -- contenu de config/clustering.yaml
    metriques      jsonb                           -- nb_themes, taille_mediane, part_bruit, silhouette
);

CREATE TABLE IF NOT EXISTS themes (
    run_id    text    NOT NULL REFERENCES runs(run_id),
    numero    integer NOT NULL,                    -- étiquette du groupe dans ce run
    nom       text    NOT NULL,
    mots_cles text[]  NOT NULL,
    taille    integer NOT NULL,
    PRIMARY KEY (run_id, numero)
);

-- Une ligne par article du run ; numero NULL = bruit (rattaché à aucun thème).
CREATE TABLE IF NOT EXISTS articles_themes (
    run_id     text NOT NULL REFERENCES runs(run_id),
    article_id text NOT NULL REFERENCES articles_propres(id),
    numero     integer,
    PRIMARY KEY (run_id, article_id),
    FOREIGN KEY (run_id, numero) REFERENCES themes(run_id, numero)
);
