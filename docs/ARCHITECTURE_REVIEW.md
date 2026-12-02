# SK Scout – architektonické hodnotenie a zmeny (december 2026)

Autor: audit kódu `sk_news_scout-main` (stav k 2. 12. 2026) a prevádzky na 186.240.153.198.

## 1. Kde je SK Scout dnes

Základ je dobrý: FastAPI + Tortoise + Celery, oddelené surové a spracované články,
evidencia nákladov na AI, audit log, admin s frontou na kontrolu. Problémy nie sú
v technológii, ale v **redakčnom modeli** a v **prevádzke**:

| Oblasť | Stav pred zmenami | Dôsledok |
|---|---|---|
| Bezpečnosť | Registrácia admina hlavičkou `x-user-role: admin`, predvolený `JWT_SECRET`, HTTP, vývojový server na verejnej IP | Ktokoľvek mohol prevziať systém |
| Zber | Implementované len RSS; `listing_page` a `sitemap` iba kostra | Úradné zdroje (MV SR) nedodali nič |
| Výber | Prah relevancie 30, prompt „buď veľkorysý, daj aspoň 2 body“ | 94 % správ ide do prepisu |
| Zhluky | 1 článok = 1 kategória × 1 beh („category catch-up“) | Súhrny nesúvisiacich správ |
| Kontrola | Text schvaľuje model, ktorý ho napísal | 0 % ľudskej kontroly |
| Obrázky | Prednosť majú fotky zo zdrojov | Agentúrne fotky (TASR, SITA, AP) na webe |
| Prevádzka | Rozpočet sa nevynucuje, žiadne alerty, WordPress nehlási zverejnenie | Výpadky a duplicity bez povšimnutia |

## 2. Porovnanie s podobnými systémami

| Systém | Čo robí dobre | Čo z toho preberáme |
|---|---|---|
| Google News / Particle | Zhluk = **jedna udalosť** z viacerých médií, zdroje viditeľne pod súhrnom | Zhlukovanie podľa udalosti (embeddings), max. 5 zdrojov, zoznam zdrojov |
| Redazione Zero (IT) | Dva nezávislé modely + automatické kontroly pred zverejnením | Overovací krok iným, silnejším modelom |
| ELNC, ARLnow (US) | Človek schvaľuje pred zverejnením, AI len pripravuje | Automatické schválenie vypnuté; citlivé témy vždy cez človeka |
| Hearst Assembly, LocalLens | Monitoring úradov, AI ako „tip“ pre redaktora | Funkčné `listing_page`/`sitemap` pre úradné zdroje |
| Patch | Objem riadený limitmi a formátmi (ranný prehľad) | Strop článkov na beh, denný súhrn do webhooku |

## 3. Cieľová architektúra (pipeline)

```
Zdroje (RSS | sitemap | listing_page + config)
  -> extrakcia (JSON-LD articleBody, dátum publikovania, ochrana pred paywallom)
  -> deduplikácia URL
  -> klasifikácia (prísny prompt, 1 hlavná kategória)
  -> routing (relevancia >= 60 A dopad na SK >= 40)
  -> zhlukovanie podľa udalosti (embeddings, fallback lexikálne)
  -> potlačenie opakovaní (72 h) + strop článkov na beh
  -> prepis (1 udalosť, šablóna, ochrana súkromných osôb)
  -> overenie faktov druhým modelom
  -> schválenie: automat len pri AUTO_APPROVE a mimo citlivých tém, inak fronta Review
  -> verejné API -> WordPress -> callback "published" + PublishEvent
  -> digest/alert do webhooku, rozpočtová poistka
```

## 4. Čo je v tejto sade zmien

| Commit | Obsah |
|---|---|
| fix: security + editorial quick wins | Zrušený obchvat registrácie, kontrola JWT, skryté /docs, prahy, prompty, 1 hlavná kategória, schvaľovanie, bez fotiek zo zdrojov, slug, citácie |
| feat(crawl) | `SitemapFetcher` (aj Google News sitemap, index), `ListingPageFetcher` (heuristika + CSS selektor + regex), RSS cez httpx s UA, `Source.config` (migrácia 7), dátum publikovania z meta/JSON-LD, `articleBody`, ochrana pred paywallom, polia v admine |
| feat(pipeline): event clustering | `EventClusterer` (text-embedding-3-small, fallback lexikálne), potlačenie opakovaní 72 h, `MAX_DRAFTS_PER_RUN` |
| feat(pipeline): verification | `ArticleVerifier` (predvolene gpt-4.1), nezhoda → `needs_human_review` + správa v `recommendation_reason` |
| feat(ops) | Callback `POST /api/v1/integrations/wordpress/published` + `PublishEvent`, `PUBLIC_INCLUDE_APPROVED`, digest/alerty do webhooku, rozpočtová poistka, `CRAWL_TIMES`, `docker-compose.prod.yml` + Caddy (HTTPS, IP whitelist) |

Testy: `pytest` – 19 unit testov (zber, zhlukovanie, overovanie, bezpečnosť, digest, plánovač).
Admin: `tsc --noEmit` a `vite build` prechádzajú.

## 5. Odhad nákladov na AI (pri 5 článkoch denne)

| Krok | Model | Odhad / mesiac |
|---|---|---|
| Klasifikácia (~240 správ/deň) | gpt-4.1-mini | ~2–4 USD |
| Embeddings | text-embedding-3-small | < 0,10 USD |
| Prepis | gpt-4.1-mini | ~0,30 USD |
| Overenie | gpt-4.1 | ~2–5 USD |
| Ilustrácie | gemini-3.1-flash-image | ~5–15 USD (ak je GEMINI_API_KEY) |

Ceny modelov sú prevzaté z tabuľky v `app/config/constants.py`; pred nasadením overiť aktuálny cenník.

## 6. Ďalšie kroky (neurobené)

1. **Nastavenia v admine** – prahy, `AUTO_APPROVE`, citlivé kategórie v DB namiesto `.env`.
2. **Evaluačná sada** – 100 ručne označených správ (áno/nie) a meranie presnosti klasifikácie pri každej zmene promptu; verzie promptov v DB.
3. **Glosár SK→VI** (úrady, pojmy: prechodný pobyt, živnosť, preddavky) vkladaný do promptu prepisu.
4. **Karty termínov** – štruktúrované polia (termín, povinnosť, úrad, odkaz) pre kalendár a pripomienky.
5. **Monitoring zmien úradných stránok** (diff obsahu) ako tipy pre redaktora.
6. **Ranný prehľad** pre FB/Messenger a týždenný newsletter z publikovaných článkov.
7. Slov-Lex je JavaScriptová aplikácia – `listing_page` ho nespracuje; treba ich API/RSS alebo headless prehliadač.
