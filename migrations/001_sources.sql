-- 001 : table des sources = configuration (copiée de sources.csv) + état mesuré par le collecteur.
CREATE TABLE sources (
    slug               TEXT PRIMARY KEY,            -- identifiant court, même clé que sources.csv
    nom                TEXT NOT NULL,
    type               TEXT NOT NULL,               -- PQN, PQR, audiovisuel public...
    url_flux           TEXT NOT NULL,
    actif              BOOLEAN NOT NULL DEFAULT TRUE,  -- décision humaine (sources.csv)
    derniere_reussite  TIMESTAMPTZ,                 -- NULL tant qu'aucune collecte n'a réussi
    echecs_consecutifs INTEGER NOT NULL DEFAULT 0 CHECK (echecs_consecutifs >= 0),
    etag               TEXT,                        -- dernier ETag reçu (en-tête conditionnel)
    last_modified      TEXT                         -- dernier Last-Modified reçu, tel quel
);
