-- SEUA ana veritabanı (seua.db). Bu dosyada kişisel veri BULUNMAZ.
-- Gerçek bilgiler ve özgün belge metinleri kasa.db içinde şifreli tutulur.

CREATE TABLE IF NOT EXISTS dosya (
    id              INTEGER PRIMARY KEY,
    ad              TEXT NOT NULL,              -- ör. "2026/014" (kişi adı içermemeli)
    sona_erme_sekli TEXT,                       -- ikale | isveren_bildirimli | isveren_hakli | isci_hakli | ...
    asama           TEXT NOT NULL DEFAULT 'sona_erme_oncesi',
    sona_erme_tarihi TEXT,
    ayarlar_json    TEXT NOT NULL DEFAULT '{}', -- ör. {"cumartesi_is_gunu": false}
    olusturma       TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS kisi (
    id        INTEGER PRIMARY KEY,
    dosya_id  INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    kod       TEXT NOT NULL,      -- İ-1, YTK-1, [KİŞİ_001] ...
    rol       TEXT,               -- işçi, işveren yetkilisi, avukat ...
    tur       TEXT NOT NULL,      -- taraf | KİŞİ | KİMLİK | HESAP | ADRES | ...
    UNIQUE (dosya_id, kod)
);

CREATE TABLE IF NOT EXISTS belge (
    id               INTEGER PRIMARY KEY,
    dosya_id         INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    ad               TEXT NOT NULL,
    tur              TEXT,
    sayfa_sayisi     INTEGER,
    ozgun_ozet       TEXT,         -- SHA-256 (özgün dosyanın kendisi kasada)
    psodonimli_metin TEXT,         -- sayfa etiketli, yalnızca kodlar
    ocr_guven        REAL,
    yukleme          TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS ucret_kalemi (
    id          INTEGER PRIMARY KEY,
    dosya_id    INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    bordro_adi  TEXT NOT NULL,
    donem       TEXT,
    tutar       TEXT NOT NULL,
    giydirmeye_dahil INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS taksit (
    id           INTEGER PRIMARY KEY,
    dosya_id     INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    sira         INTEGER NOT NULL,
    vade         TEXT NOT NULL,
    tutar        TEXT NOT NULL,
    odeme_tarihi TEXT,
    dekont_no    TEXT
);

CREATE TABLE IF NOT EXISTS taksit_kalem_payi (
    taksit_id INTEGER NOT NULL REFERENCES taksit(id) ON DELETE CASCADE,
    kalem     TEXT NOT NULL,
    tutar     TEXT NOT NULL,
    PRIMARY KEY (taksit_id, kalem)
);

CREATE TABLE IF NOT EXISTS sure (
    id        INTEGER PRIMARY KEY,
    dosya_id  INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    kural     TEXT NOT NULL,
    ad        TEXT NOT NULL,
    baslangic TEXT,
    son_gun   TEXT NOT NULL,
    dayanak   TEXT,
    durum     TEXT NOT NULL DEFAULT 'acik',   -- acik | tamam | iptal
    kaynak    TEXT NOT NULL DEFAULT 'motor'   -- motor | oneri | elle
);

CREATE TABLE IF NOT EXISTS parametre (
    id          INTEGER PRIMARY KEY,
    ad          TEXT NOT NULL,
    deger       TEXT NOT NULL,        -- sayı ya da JSON (tarife)
    tur         TEXT NOT NULL DEFAULT 'sayi',  -- sayi | tarife | metin
    baslangic   TEXT NOT NULL,        -- YYYY-MM-DD
    bitis       TEXT,                 -- YYYY-MM-DD, boş = açık uçlu
    donem       TEXT NOT NULL DEFAULT 'sabit', -- sabit | yillik | alti_aylik
    kaynak      TEXT,
    kaynak_url  TEXT,
    dogrulandi  INTEGER NOT NULL DEFAULT 0,
    aciklama    TEXT,
    giris       TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS ix_parametre_ad ON parametre(ad, baslangic);

CREATE TABLE IF NOT EXISTS resmi_tatil (
    tarih     TEXT PRIMARY KEY,
    ad        TEXT NOT NULL,
    yarim_gun INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS prompt (
    id     INTEGER PRIMARY KEY,
    kod    TEXT NOT NULL,          -- P00, CEKIRDEK, P01..P14
    surum  TEXT NOT NULL,
    metin  TEXT NOT NULL,
    sema   TEXT,
    etkin  INTEGER NOT NULL DEFAULT 1,
    giris  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE (kod, surum)
);

CREATE TABLE IF NOT EXISTS sablon (
    id     INTEGER PRIMARY KEY,
    kod    TEXT NOT NULL,
    surum  TEXT NOT NULL,
    yol    TEXT NOT NULL,
    etkin  INTEGER NOT NULL DEFAULT 1,
    UNIQUE (kod, surum)
);

CREATE TABLE IF NOT EXISTS sablon_degisiklik (
    id        INTEGER PRIMARY KEY,
    sablon_id INTEGER NOT NULL REFERENCES sablon(id),
    aciklama  TEXT NOT NULL,
    ictihat_id INTEGER REFERENCES ictihat(id),
    zaman     TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS ictihat (
    id        INTEGER PRIMARY KEY,
    daire     TEXT NOT NULL,
    esas      TEXT,
    karar     TEXT,
    tarih     TEXT,
    ozet      TEXT,
    etkiledigi_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS oneri (
    id          INTEGER PRIMARY KEY,
    dosya_id    INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
    kopru_id    INTEGER REFERENCES kopru_kaydi(id),
    tur         TEXT NOT NULL,      -- bulgu | sure | eksik_belge
    icerik_json TEXT NOT NULL,
    durum       TEXT NOT NULL DEFAULT 'bekliyor', -- bekliyor | onaylandi | reddedildi
    karar_zamani TEXT
);

-- Denetim izi (KVKK hesap verebilirlik). Yalnızca psödonimli içerik tutulur.
CREATE TABLE IF NOT EXISTS kopru_kaydi (
    id             INTEGER PRIMARY KEY,
    zaman          TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    dosya_id       INTEGER REFERENCES dosya(id),
    modul          TEXT NOT NULL,
    yon            TEXT NOT NULL,   -- paket | yanit
    prompt_surumleri TEXT NOT NULL DEFAULT '{}',
    icerik         TEXT NOT NULL,
    ozet_sha256    TEXT NOT NULL,
    sonuc          TEXT,            -- temiz | kalinti_engellendi | kopyalandi | json_tamam | json_hata | kalinti_raporu
    ayrinti_json   TEXT NOT NULL DEFAULT '{}',
    ilgili_kayit   INTEGER REFERENCES kopru_kaydi(id)
);

CREATE TABLE IF NOT EXISTS ayar (
    anahtar TEXT PRIMARY KEY,
    deger   TEXT NOT NULL
);
