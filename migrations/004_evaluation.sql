-- 004 : TD 6. Registre des versions du modèle, verdict d'évaluation sur chaque run,
-- relectures humaines. Une version = un contenu de config/clustering.yaml.

CREATE TABLE IF NOT EXISTS versions_modele (
    version   text PRIMARY KEY,                    -- sha256 court du contenu de clustering.yaml
    params    jsonb NOT NULL,                      -- ce contenu, lu par le pipeline
    statut    text NOT NULL DEFAULT 'candidat'
              CHECK (statut IN ('candidat', 'production', 'retiree', 'recalee')),
    run_id    text,                                -- run d'évaluation de la version au déploiement
    creee_le  timestamptz NOT NULL DEFAULT now(),
    promue_le timestamptz,                         -- dernière mise en production
    par_qui   text                                 -- qui l'a promue (déploiement + sha, ou un nom)
);

-- Une seule version en service à la fois.
CREATE UNIQUE INDEX IF NOT EXISTS versions_modele_une_production
    ON versions_modele ((statut)) WHERE statut = 'production';

-- Trace de chaque action sur le registre : enregistrement, promotion, retour arrière.
CREATE TABLE IF NOT EXISTS registre_journal (
    id      bigserial PRIMARY KEY,
    le      timestamptz NOT NULL DEFAULT now(),
    version text NOT NULL REFERENCES versions_modele(version),
    action  text NOT NULL,                         -- candidat, promue, recalee, retiree, retour_arriere
    par_qui text NOT NULL,
    detail  text
);

-- Verdict d'évaluation sur chaque run.
ALTER TABLE runs ADD COLUMN IF NOT EXISTS version     text REFERENCES versions_modele(version);
ALTER TABLE runs ADD COLUMN IF NOT EXISTS declencheur text NOT NULL DEFAULT 'pipeline'; -- pipeline, deploiement, ci
ALTER TABLE runs ADD COLUMN IF NOT EXISTS verdict     text CHECK (verdict IN ('ok', 'revue', 'recale'));
ALTER TABLE runs ADD COLUMN IF NOT EXISTS raisons     text[];
ALTER TABLE runs ADD COLUMN IF NOT EXISTS seuils      jsonb;              -- copie de config/evaluation.yaml

ALTER TABLE versions_modele DROP CONSTRAINT IF EXISTS versions_modele_run_id_fkey;
ALTER TABLE versions_modele ADD CONSTRAINT versions_modele_run_id_fkey
    FOREIGN KEY (run_id) REFERENCES runs(run_id);

-- Relecture humaine d'un échantillon d'articles d'un run : sont-ils bien placés ?
CREATE TABLE IF NOT EXISTS relectures (
    run_id      text NOT NULL REFERENCES runs(run_id),
    article_id  text NOT NULL REFERENCES articles_propres(id),
    numero      integer,                           -- thème du run (NULL = autres sujets)
    bien_place  boolean NOT NULL,
    commentaire text,
    par_qui     text NOT NULL,
    relu_le     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, article_id)
);
