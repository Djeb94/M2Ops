-- 002 : tables du TD 4. L'id est celui du brut : traçabilité et idempotence.
CREATE TABLE IF NOT EXISTS articles_propres (
    id          text PRIMARY KEY,
    source      text NOT NULL REFERENCES sources(slug),
    lien        text NOT NULL,
    titre       text NOT NULL,
    resume      text NOT NULL DEFAULT '',
    rubrique    text NOT NULL DEFAULT '',
    publie_le   timestamptz,
    recupere_le timestamptz NOT NULL,
    run_id      text NOT NULL,
    traite_le   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rejets (
    id        text PRIMARY KEY,
    source    text NOT NULL REFERENCES sources(slug),
    titre     text NOT NULL,
    regle     text NOT NULL,
    run_id    text NOT NULL,
    traite_le timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS rejets_regle ON rejets (regle);