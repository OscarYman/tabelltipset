# Tabelltipset

Oscar och Rickard tippar hur Allsvenskan slutar.

- `index.html` är hela appen. Tipsen sparas i Firebase (Firestore).
- `tabell.json` innehåller aktuell tabell och skytteliga.
- `historik.json` innehåller en kopia av `tabell.json` per omgång, till poänggrafen.

Länken till appen har en hemlig kod efter `#`. Lägg aldrig in koden här, repot är öppet för alla.

## FPL-fliken

- `scripts/fpl.py` hämtar poängen från FPL. Den körs av GitHub Actions (`.github/workflows/fpl.yml`) och sparar `fpl.json` i grenen `fpl-data`.
- `fpl-claude.json` är Claudes påhittade lag. Det fylls i efter varje deadline, aldrig före: `gw`, `before` (säsongspoäng före omgången), `hits`, `chip`, `cap`, `vice` och `squad` med 15 spelare (`id` och `t`, position 1 till 4), startelvan först och sedan avbytarna i ordning.
