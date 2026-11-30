-- 003 : règles activables sans rebuild. Le code définit CE QUE fait une règle,
-- cette table décide SI elle s'applique. Historique des changements : qualite.md § 5.
CREATE TABLE IF NOT EXISTS regles (
    id         text PRIMARY KEY,                 -- même id que dans regles.py et rejets.regle
    description text NOT NULL,
    actif      boolean NOT NULL DEFAULT true,
    pourquoi   text,                             -- raison du dernier changement d'état
    modifie_le timestamptz NOT NULL DEFAULT now()
);

INSERT INTO regles (id, description) VALUES
    ('R01_gabarit',        'titre contenant un gabarit non rendu ($content)'),
    ('R02_video',          'titre préfixé Vidéo.'),
    ('R03_programme_tv',   'titre contenant programme télé / TV'),
    ('R04_horoscope',      'rubrique horoscope'),
    ('R05_publi',          'contenu sponsorisé / publi-communiqué'),
    ('R06_jeux',           'rubrique jeux'),
    ('D01_doublon_exact',  'même lien ou même titre normalisé déjà gardé'),
    ('D02_doublon_approx', 'Jaccard des titres >= 0,7')
ON CONFLICT (id) DO NOTHING;
