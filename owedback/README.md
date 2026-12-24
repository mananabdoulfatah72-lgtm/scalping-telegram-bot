# Owedback

**Supplier invoices, checked and chased.** Owedback reads the invoices a small business receives, compares every line with what it paid
before, shows what is wrong, writes the message to the supplier and follows it until the credit note arrives.

![An invoice with two errors underlined in red, and the amount to claim](docs/invoice.webp)

The companies in the pictures do not exist. The program computed the figures from the sample invoices of its demonstration.

## En français : l'essayer sur son ordinateur

Il faut [uv](https://docs.astral.sh/uv/getting-started/installation/) (déjà installé si vous utilisez un autre outil de ce dépôt), puis, dans ce dossier :

```bash
uv run owedback demo
```

Le navigateur s'ouvre sur une entreprise fictive. Rien n'est gardé : tout est effacé à l'arrêt (`Ctrl+C`). Le journal des décisions est dans [JOURNAL.md](JOURNAL.md).

**Essayer avec les vraies factures d'un commerce**, avec l'accord écrit de son responsable :

```bash
uv run --extra scans owedback trial
```

1. Imprimez l'accord avec le bouton « Accord à signer », puis signez-le avec le commerçant : un exemplaire pour chacun.
2. Écrivez le nom du commerce, puis déposez ses factures : fichiers, scans ou photos. Une facture de plusieurs pages : une photo par page, elles sont réunies toutes seules.
3. Confirmez les pages que l'ordinateur n'a pas pu prouver, puis ouvrez le bilan.
4. Parcourez le bilan avec le commerçant. Pour chaque problème, il répond : erreur, je le savais, je ne l'avais pas vu, ou fausse alerte.
5. Terminez l'essai, au plus tard 30 jours après le début. Les factures sont effacées d'Owedback. Il reste une ligne sans aucun nom dans `data/trials.csv`.

**Entraînez-vous d'abord** avec les douze fichiers inventés du dossier [exercice](exercice/LISEZ-MOI.md). Sa page donne les six problèmes à trouver, au centime près.

Tout se passe sur cet ordinateur, rien n'est envoyé ailleurs. Vous pouvez arrêter avec `Ctrl+C` et reprendre plus tard avec la même commande. La première fois, elle télécharge
environ 70 Mo pour lire les photos.

## Try it

```bash
uv run owedback demo
```

The browser opens on a sample company with temporary data. To keep your data on this computer:

```bash
uv run owedback serve
```

Then open http://127.0.0.1:8080 and create your account. Everything stays in the folder `data`.

To read scans and photos too, install the reader once. It weighs about 70 MB, and later starts keep it:

```bash
uv run --extra scans owedback serve
```

### Try it with the real invoices of a business

```bash
uv run --extra scans owedback trial
```

For somebody who wants to know what Owedback finds before it is online. An agreement to print and sign comes first. The invoices are read on this computer, the page sums up what was found, and the owner says of each problem
whether it is a mistake, something already known, a surprise or a false alarm. At the end the invoices, the files and the names are erased, and one line of counts and amounts stays
in `data/trials.csv`. The program only answers on this computer, through a link that changes each time.

To practise first, the folder [`exercice`](exercice/LISEZ-MOI.md) holds twelve invented files and a page, in French, with the six problems they must show, to the cent.

## What it does

| Step | What happens |
|---|---|
| **Read** | Electronic invoices (Peppol and EN 16931 UBL, CII, Factur-X, ZUGFeRD, XRechnung, FatturaPA) are read exactly. A printed PDF is accepted only when its own sums prove the reading; otherwise a person confirms it beside the page. Scans and photos follow the same rule: they are read on the computer that runs Owedback, even upside down, and the photos of the pages of one invoice are put together. CSV exports of accounting software are read too, and an invoice can be typed. |
| **Check** | Price above the agreed or last price, small rises that add up over a year, missing discount, smaller pack at the same price, new charges, wrong multiplication, total or VAT, invoice or delivery billed twice, new bank account, shorter time to pay, another company's invoice. |
| **Claim** | A message in the supplier's language (English, French, German, Spanish, Italian, Dutch), with the invoice, the line and the previous price. A person sends it from their own mailbox: the application never writes to a supplier by itself. |
| **Chase** | A reminder after a few working days, promises, refunds, credit notes linked to the invoice they correct, and the money really recovered. The official codes for a disputed e-invoice are prepared (Peppol Invoice Response, French status 207). |

A page to print sums up the last twelve months: the mistakes the invoices prove by themselves, the changes only the owner can judge, what rose the most, and what was not counted.

![A dispute: the reminder is ready, the next steps are on the right](docs/dispute.webp)

Several people of a company can share the work (owner, member, read only). The Pro and Firm plans also add and read invoices through an API, described on the page `/developers`.

## What was measured, and what was not

- 109 public sample PDFs were read without their attached data: 84 were proven by their own sums, 25 were left to a person. All 84 had the total printed on the page.
- 73 public e-invoice samples were read; the 3 refused are the ones that are not valid invoices.
- 77 of these samples were turned into **simulated** phone photos (crooked, blurred, badly lit) and read by this computer: 43 were proven, against 54 when their text is read.
  None of the 43 had a wrong amount, number or date. One took the words of a logo for the supplier's name.
- 39 **invented** invoices of two or three pages were turned into 94 simulated photos, one per page (crooked, blurred, heavily compressed). All 39 were put together with the right
  amounts, whether the first or the last page came first. With the whole pile shuffled, 35 were, and the pages of the other 4 waited for a person. No page was put with another
  invoice. The reading was improved on these same photos, so real ones will do less well.
- 42 **real** phone photos of till receipts, from a public set: the date was right on all 42, the total on 35, and all 42 were left to a person. Photos of real supplier invoices
  were **not** measured yet.
- Reading by AI: the whole path was tested with a **simulated** server. The quality of its real readings was **not** measured yet.
- Payments: tested with a simulated Stripe server, never with a real card.
- On Windows, all the tests pass with Python 3.13 and 3.14, and the whole practice of `exercice` was played in Edge on a French Windows: the command, the twelve files, the six
  problems, the erasing checked on the disk, `Ctrl+C`. These are machines of GitHub, which do it again at each change. It was **not** tried on an ordinary PC yet.
- No real company has used it yet.

## Put it online

You need a small server with [Docker](https://docs.docker.com/engine/install/) and a domain name that points to it.

1. Copy the settings and fill them. The operator's name and address are shown on the legal pages.

   ```bash
   cp .env.example .env
   ```

2. Start. The HTTPS certificate is obtained and renewed by itself.

   ```bash
   docker compose up -d --build
   ```

3. Open the address and create your account. For a private service, then write `OWEDBACK_SIGNUP=closed` in `.env` and run the same command again: invitations still work.

### Settings

| Variable | What it does | Without it |
|---|---|---|
| `DOMAIN` | Address of the site, for `compose.yaml` | Required online |
| `OWEDBACK_URL`, `OWEDBACK_PROXIES` | Public address, and number of servers in front of the application. Set by `compose.yaml` | This computer only |
| `OWEDBACK_OPERATOR`, `OWEDBACK_OPERATOR_DETAILS`, `OWEDBACK_CONTACT`, `OWEDBACK_HOST_DETAILS` | Who runs the service and where, on the legal pages | A warning on these pages |
| `OWEDBACK_SIGNUP` | `open` or `closed` | `open` |
| `OWEDBACK_DATA`, `OWEDBACK_SECRET` | Folder of the data, and key that signs short messages | `data`, and a random key kept in that folder |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | Daily summary, forgotten passwords, invitations | No e-mail; the owner copies the invitation link |
| `OWEDBACK_SCANS` | `off` stops the reading of scans and photos by this computer | `on` when that part is installed. It is in the container |
| `ANTHROPIC_API_KEY`, `OWEDBACK_AI_MODEL` | A second look, by AI, at the pages this computer could not prove. The model is your choice in [Anthropic's list](https://platform.claude.com/docs/en/about-claude/models/overview) | A person confirms these pages, or types them |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_STARTER`, `STRIPE_PRICE_PRO`, `STRIPE_PRICE_FIRM` | Subscriptions | No payment button is shown |

**Stripe.** Create one monthly price per plan, and a webhook to `https://your-domain/stripe/events` with `checkout.session.completed`, `customer.subscription.updated` and
`customer.subscription.deleted`. Card numbers never reach this server.

**Scans and photos.** Two small neural networks copy the page on this computer, twice, at two widths. Nothing leaves it and nothing is paid. The amounts are believed when the sums
of the invoice prove them; the supplier, the number, the dates and the account when both copies agree. A page takes 5 to 10 seconds and 0.6 GB of memory, one file at a time.

**Several pages, several photos.** Two photos become one invoice when its sums prove it together, when they bear the same number, or when the amount carried forward on one is
the amount brought forward on the other. Nothing a person confirmed or claimed is ever touched. A page can also be added by hand, and pages can be separated.

**AI.** With a key, a scan that could not be proven goes to Anthropic, which bills you for each page. Each plan has a number of pages per month, and a company can switch it off.
A PDF with text is sent only when a person asks for it. Outside Docker, install this part with `uv sync --extra scans --extra ai`.

### Save and restore

```bash
docker compose exec app owedback backup
```

```bash
docker compose cp app:/data ./copy
```

The first command makes a clean copy of the database while it runs, the second takes everything out of the container: database, original files, key. Do both every night, and
keep the copy on another machine. To restore, put the files back in the volume with the application stopped.

### Commands

`owedback serve`, `demo`, `trial`, `backup`, `password <e-mail>` (gives a person a new password), `plan <e-mail> <plan>` (gives a plan without a payment), `remind` (today's e-mails now).

## Security

Passwords are kept as scrypt digests; sessions, invitations and API keys only as fingerprints. Every query is limited to the company of the person, and a test walks through all
pages to prove it. Received files are read in a separate process with limits on time and memory, XML entities are refused, and pages run no script or style from elsewhere.
Actions leave a trace. A company can download everything or delete everything.

## For developers

```bash
uv run --group dev pytest
```

Python 3.13 or later, Flask, SQLite. `readers/` turns a file into an invoice, `checks.py` compares it with the past, `books.py` keeps it, `disputes.py` follows the claims,
`together.py` finds the photos of one invoice, `summary.py` puts a company on one page, `trial.py` measures a trial then erases it, `web/` shows it all. English is written in the code and French in `i18n_fr.py`. Amounts are
whole millionths, never floating-point numbers. `uv run --extra scans python tests/practice.py` draws the files of `exercice` again, and
`uv run --extra scans --with playwright python tests/journey.py --browser msedge` does the practice as a person does it, in a real browser.

Sample invoices in `tests/samples` come from the [ZUGFeRD corpus](https://github.com/ZUGFeRD/corpus) (Apache 2.0). The fonts are under the SIL Open Font License. The networks that
read pictures are PP-OCRv6 of [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) (Apache 2.0). They are not in this repository: they come inside the package
[rapidocr](https://pypi.org/project/rapidocr/), whose own code is not used. No licence is granted on the rest: all rights reserved.
