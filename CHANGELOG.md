# Changelog

## 0.15.0 (2026-12-29)

Filesystems can be retired, and smaller faults from the review before the pilot are fixed, each reproduced first: a
file with an impossible date that kept a whole scan from loading, search results that outlived access to the folders
searched and their own last day, and downloads that a spreadsheet could run or that came in half. A site where people
search in the background should upgrade soon: until then, someone who loses access to a lab can still open the results
of their earlier searches of it.

Upgrading from 0.14.1: back the catalog up ([Backups](docs/DEPLOYMENT.md#backups)), install the new version, and
restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)). There is no new setting, and nothing to rebuild.
- **The catalog has one migration**, `0009` (when a filesystem was out of use), which Pinax applies when it starts;
  with `PINAX_DB_AUTO_UPGRADE=false` it refuses to start until `pinax db upgrade` has applied it.
- **A scan that has said *Building* on *Scans* since its ingest failed**, with "year ... is out of range" in the log,
  loads now: `pinax ingest SCAN_DIR`.
- **Scripts that read CSV downloads**: text a spreadsheet would run as a formula has an apostrophe in front, such as
  `'=1+1` for the extension of a file named `run.=1+1`. Paths, sizes, and other numbers are never changed, and the
  API's JSON has every value as it is.
- **A proxy that sets its own `Content-Security-Policy`** may leave it to Pinax, which sends one now.

### Added

- **Retiring a filesystem** whose storage is switched off: `pinax filesystem retire SLUG [--on DAY]`. Labs are charged
  for it until that day, and past months keep their charges; until now nothing in Pinax could do this, and switching
  one off in the catalog took it out of past bills. It leaves the home pages, reports, plans, metrics, and alerts, its
  old scans still open for whoever could open them, and scans of it are no longer loaded.
  `pinax filesystem restore SLUG [--from DAY]` brings it back, without charging for the days between.

### Changed

- **The roadmap.** This release is wave 15; the production pilot becomes wave 16, and hardening wave 17 (1.0.0).

### Fixed

- **One file dated outside the years 1 to 9999**, as some filesystems allow, kept its whole scan from loading. It is
  now shown at the nearest date there is, and the rest of the scan loads. Asking for the scan of 9999-12-31 no longer
  fails either.
- **A scan whose ingest failed after its index was built** said *Building* on *Scans* from then on. It now says
  *Failed*, and why.
- **Results of a search in the background** stayed open to whoever asked after they lost access to the lab or their
  administrator role. They now see them only while they may see every folder searched.
- **Results past their last day** (`PINAX_JOB_DAYS`) were kept, and could be opened, until Pinax restarted. They now
  end on the day they say, and are deleted within the hour, as are sign-ins that have ended, which were never deleted.
- **A search's CSV asked for twice at once** gave the second download only what had been written so far.
- **CSV downloads** could hold a cell a spreadsheet runs as a formula, from a file's extension, an account's name, or
  a person's or lab's name. All of them, those made in the page too, now mark such text as text.
- **The scan picker and *Compare with*** showed the day a scan was taken in UTC, so an evening's scan could read as the
  next day's. They show the reader's own, as the rest of the page does, with the time when two fall on one day.
- **Cleanup suggestions** leave out folders that would free less than a gigabyte.

### Security

- **A Content-Security-Policy** on every page: Pinax's own scripts only, and none written into a page.
- **opentelemetry-api 1.45.2**, for CVE-2026-126360. Pinax was not open to it: the library comes with FastAPI, and
  Pinax does not use the part with the flaw.

## 0.14.1 (2026-12-29)

A fix release, for five faults found in a review before the pilot: pages that failed on sites with more than eight
filesystems, charges and cleanup plans that took a folder a scan could not read as empty, past months' charges that
were called final and could still change, a sign-in lockout that attempts made together got past, and searches in the
background that named the wrong filesystem. A site where people sign in with passwords Pinax keeps, emergency
accounts included, should upgrade soon, for the lockout.

Upgrading from 0.14.0: back the catalog up ([Backups](docs/DEPLOYMENT.md#backups)), install the new version, and
restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)).
- **The catalog has one migration**, `0008` (closed months, and what scans could not read), which Pinax applies when
  it starts; with `PINAX_DB_AUTO_UPGRADE=false` it refuses to start until `pinax db upgrade` has applied it. The
  snapshot indexes are unchanged.
- **Past months are open until you close them.** Close the months already billed on *Chargeback*, after checking each
  against the statement sent. Until then their statements say `open` where they said `final`, and their files are
  named `pinax-charges-YYYY-MM-open.csv`.
- **Scans already ingested are not looked at again** for folders they could not read. If *Storage health* shows some,
  `pinax rebuild SNAPSHOT_ID` does so for a snapshot whose scan is kept, before you close its month; rebuild the
  earliest first.
- **Scripts that read a background search's CSV** (`/api/files/jobs/{id}/csv`) find the columns of *Find files*' CSV:
  `fs` first, `alloc` for `alloc_bytes`, times in ISO 8601 rather than seconds, and `owner`; `name` and `name_flags`
  are gone. The chargeback statement has a new last column, `unread_bytes`.
- No new settings or dependencies.

### Added

- **Closing a month** on *Chargeback*, for storage administrators: its charges and statement are kept as they are and
  are final, for labs and finance, whatever changes later. A price or free tier that would apply in a closed month is
  refused. A month can be reopened; both are audited. *Storage charges* marks past months not closed yet.

### Fixed

- **More than eight filesystems**, or many people at once on different scans: pages over every filesystem failed
  with an error, for administrators and for people whose labs have folders on that many, because an index was closed
  while a request was still using it. An index in use now stays open until the last request is done with it.
- **A folder a scan could not read is not empty.** Its lab was charged nothing for it, and a cleanup plan said it was
  done, its space freed. It now counts at the size last known, until a scan reads it again, and *Storage charges*,
  *Chargeback*, *Cleanup plans*, and the statement say so. A scan that could not read the filesystem's root is refused.
- **Failed sign-ins made at the same moment** were counted as one, so any number of passwords could be tried
  together before an account locked. Each attempt is now counted before its password is checked.
- **Background searches over several filesystems** showed every file on the first one. Each file now has its own
  filesystem and its owner's name, and the CSV has the columns and values *Find files*' has.
- **Owners' names in *Find files*** over several filesystems are each filesystem's own, where an account number
  belongs to different people.

## 0.14.0 (2026-11-02)

Fourteenth release (wave 14, "load"): many people at once, measured and fixed, and file categories a site defines.
A load test of people signing in and clicking through the interface, on a laptop against scans of 10 million files,
on SQLite and PostgreSQL, found a stall past about 20 pages a second, now fixed, and pages that asked the catalog
hundreds of questions, which now ask a few; the deployment guide says how many people one process serves. Storage
administrators define the file categories, by extension and by patterns on file names, on a page of their own. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.13.0: back the catalog up ([Backups](docs/DEPLOYMENT.md#backups)), install the new version, and
restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)).
- **The catalog has one migration**, `0007` (the file categories), which Pinax applies when it starts, filling it
  with the twelve built-in categories; with `PINAX_DB_AUTO_UPGRADE=false` it refuses to start until `pinax db
  upgrade` has applied it. The snapshot indexes are unchanged, and were built with the twelve, so nothing needs
  rebuilding.
- **`PINAX_QUERY_MEMORY_LIMIT` is for all the open indexes together** now, 8 GB by default; it was 4 GB for each. A
  site that set it should set the total it allows.
- **Scripts that read `cat_bytes` or `cat_files`** from the API read them by category now: they are objects keyed by
  category, not lists.
- **With Prometheus**, copy `deploy/prometheus/pinax-alerts.yml` again for the new rule `PinaxBusy`.
- No new dependencies.

### Added

- **File categories, under Administration** (R14), for storage administrators, and read by auditors: each
  category's name, description, extensions, and patterns, changed, added, removed, and put in order; each pattern
  checked, and tried against a sample of the latest scans' names; before saving, how the latest scans' files would
  move between categories (by extension exactly, by name an estimate from a sample) and which snapshots would be
  outdated, with about how long `pinax rebuild --outdated` takes. Every change is audited (*File categories*).
- **`PINAX_WEB_THREADS`** (40): the threads that answer the web app's requests, and with SQLite its catalog
  connections. Fewer serve more quick pages a second when the server is saturated, and leave less for requests that
  wait or run long ([Sizing](docs/DEPLOYMENT.md#sizing)).
- **The age map says what it leaves out**, in the line under it: how many folders are drawn and how many put into
  one tile (up to 60 subfolders of a folder, and with two levels 12 inside each tile), and, sized by a kind of data
  or by age, how many folders hold any, since one with none has no area and is not drawn.
- **The load test** (`bench/load.py`, with `bench/load_setup.py` to make the installation it runs against): simulated
  people of each role signing in with passwords and opening the interface's pages as browsers do, with pauses
  between clicks; administrators searching whole filesystems (`--searchers`); everyone signing in at once (`--ramp
  0`); a report of each page's and API route's times, errors, and the server's memory and cores, against wave 14's
  budgets, and `--compare` for two runs ([The load test](docs/DEVELOPMENT.md#the-load-test)). The architecture
  guide's *Many people at once* has what it measured, and the deployment guide's sizing how many people one process
  serves.

### Changed

- **File categories are the catalog's** (R14), with the twelve built-in ones filled in when Pinax first starts after
  the upgrade (migration `0007`), so a site can change them, and add its own: up to 24, each by extensions and by
  patterns on file names (regular expressions, up to 25 in all), checked before any extension. They are decided when
  an index is built and recorded in it, and every report reads each index's own; an index built with other
  categories than the catalog's is outdated. Indexes built before the upgrade were built with the twelve, so they
  are current and need no rebuild.
- **`pinax rebuild --outdated` also builds again the indexes built with other file categories** than the catalog's,
  and `--latest` limits it to each filesystem's latest snapshot, so older ones keep theirs.
- **The API's totals by category are keyed by category**: `cat_bytes` and `cat_files` are objects
  (`{"genomics": 1234, ...}`, naming only categories with files), not lists in the order of `/api/config`'s
  categories. A script that reads them by position must read them by key. Files found by a search or in *What
  changed* have their category's key, as before.
- **`PINAX_QUERY_MEMORY_LIMIT` is for all the open indexes together**, 8 GB by default. It was 4 GB for each, and up
  to eight stay open, so up to 32 GB in all; now each open index has an equal share, set again as indexes open and
  close, and one alone has all of it. A site that set it should set the total it allows.
- **The roadmap.** Load comes next, as wave 14 (0.14.0): a load test of many people using Pinax at once, run on a
  laptop against synthetic scans of 10 million files, on SQLite and PostgreSQL; the baseline at 10 to 100 people;
  whole-filesystem searches taking turns, many sign-ins at once, and the catalog under load; what it finds fixed or
  tuned, and the deployment guide's sizing says how many people a server serves (Q6). It was planned for hardening.
  The pilot becomes wave 15, and runs the same test again on its server; hardening becomes wave 16 (1.0.0). Wave 14
  also lets storage administrators define file categories, by extensions and by patterns on file names, applied when
  an index is built (R14).

### Fixed

- **Many people at once no longer stall Pinax.** Past about 20 pages a second, some 200 people at a normal pace,
  0.13.0 stopped answering for 30 seconds at a time and then failed requests with *Internal error*, its processors
  idle: each request kept the catalog connection it took to check who was signed in while it waited for a thread to
  run the page, and the catalog had fewer connections than the web server has threads. A request now gives its
  connection back in between, and before checking a password, and with SQLite the web app keeps a connection for
  each thread. A request that finds no connection free within 10 seconds (30 before) is told Pinax is busy (503)
  instead of failing, and counted in the new metric `pinax_catalog_busy_total`, with the alert rule `PinaxBusy`.
- **Pages that name many labs or people ask the catalog a few questions instead of hundreds.** An administrator's
  *All data* asked 1,023, most of them to find each lab's PI; now 24. *People and access* asked 620 (each person's
  roles), now 13; the age map, change map, and cold folders of a filesystem's root 131 to 283, now 12 to 14; a lab's
  suggested folders 175, now 58. On PostgreSQL on the laptop, *All data*'s catalog request took 69 to 129 ms instead
  of 400 to 576.

## 0.13.0 (2026-11-01)

Thirteenth release (wave 13, "reach"): sign-in for any site. Out of the box, outside the demo, people sign in with
passwords Pinax keeps, with nothing else to set up. Optionally, Pinax signs people in with Microsoft Entra ID itself,
with Pinax's roles from Entra ID's app roles if the site wants, and an emergency sign-in for when Entra ID fails. CI
checks every push on SQLite and on PostgreSQL. The demo is unchanged. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.12.0: back the catalog up ([Backups](docs/DEPLOYMENT.md#backups)), install the new version, and
restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)).
- **The catalog has one migration**, `0006` (the emergency account mark), which Pinax applies when it starts; with
  `PINAX_DB_AUTO_UPGRADE=false` it refuses to start until `pinax db upgrade` has applied it. The snapshot indexes
  are unchanged, so nothing needs rebuilding.
- **New dependencies** (Authlib, httpx2, and itsdangerous) come with `uv sync --frozen --no-dev`, as in the upgrade
  steps.
- **A site that sets `PINAX_AUTH_MODE` signs in as before.** One that leaves it out with `PINAX_ENVIRONMENT=dev` had
  the demo's persona switcher, and now asks for passwords: make the first administrator with `pinax user add
  USERNAME --admin`, or set `PINAX_AUTH_MODE=demo` to keep the switcher. Production always had to set it.
- **With Prometheus**, copy `deploy/prometheus/pinax-alerts.yml` again for the new rule `PinaxEmergencySignIn`.
- Sign-in with Entra ID, its roles, and emergency accounts are off until a site sets them up
  ([Signing in with Entra ID](docs/ENTRA-ID.md)).

### Added

- **Sign-in with Entra ID in Pinax itself**, optional: `PINAX_AUTH_MODE=oidc` signs people in with Microsoft Entra
  ID, or another OpenID Connect provider, behind the same HTTPS proxy as local sign-in, with no sign-on proxy. The
  ID token is checked against the provider's keys, with PKCE; people are matched to Pinax's people by their user
  principal name, within the site's domains, never made; refusals are explained and audited; signing out ends both
  sessions. Pinax refuses to start until its settings are complete. `scripts/dex/dex.sh` runs Dex as a stand-in
  to try it on a laptop ([Signing in with Entra ID](docs/ENTRA-ID.md)). New dependencies: Authlib (with joserfc
  and `cryptography`), httpx2, and itsdangerous.
- **Roles from Entra ID**, optional: with sign-in through Entra ID, `PINAX_OIDC_ROLE_MAP` maps Entra ID app roles
  (or groups, `PINAX_OIDC_ROLES_CLAIM=groups`) onto storage administrator, auditor, finance, and division head. Each
  role it names is then set at every sign-in, audited as the provider's change, and shown as *From Entra ID* rather
  than changed in the app; roles it does not name are still given in Pinax, and local sign-in ignores the map. With
  too many groups to list, mapped roles are taken away rather than guessed
  ([Roles from Entra ID](docs/ENTRA-ID.md#roles-from-entra-id)).
- **An emergency sign-in for when Entra ID fails.** With sign-in through Entra ID, a storage administrator marked as
  an emergency account on the server (`pinax user emergency USERNAME`, which prints a new 32-character password)
  signs in with a password at `/auth/emergency`, for an hour, with local sign-in's lockout. It is off unless such an
  account exists, and never set in the app; every use is audited, logged as a warning, and caught by a new alert
  rule (`PinaxEmergencySignIn`); *Access review* lists the accounts. Migration `0006` adds the mark
  ([When Entra ID fails](docs/ENTRA-ID.md#when-entra-id-fails-the-emergency-sign-in)).
- **Continuous integration.** GitHub Actions run the linter and the whole suite, on SQLite and on PostgreSQL, with
  fs-inventory installed, for every push ([Continuous integration](docs/DEVELOPMENT.md#continuous-integration)).

### Changed

- **Local sign-in is the default outside the demo.** With no `PINAX_AUTH_MODE`, a `dev` or `prod` install signs
  people in with passwords Pinax keeps, with nothing else to set up; the demo environment keeps its persona
  switcher. The server kit's `deploy/pinax.env` now sets `PINAX_AUTH_MODE=local`, with oauth2-proxy's settings
  there to uncomment, and the deployment guide sets up passwords first and single sign-on as an option
  ([Signing in](docs/DEPLOYMENT.md#6-signing-in)). A site that set `PINAX_AUTH_MODE` keeps it; a `dev` install
  that left it out, and so had the persona switcher, now asks for passwords: `pinax user add --admin` makes the
  first administrator.
- **The roadmap.** Reach comes next, as wave 13 (0.13.0): local sign-in the default out of the box outside the
  demo, in the code and in the server kit; sign-in with Entra ID in Pinax itself, optional and configured by
  settings, with roles from its app roles or groups; an emergency administrator sign-in for when Entra ID or its
  setup fails (A12); and CI. The pilot becomes wave 14, and takes lab membership from the directory (A6).
  Two-factor codes and per-address limits for local sign-in, and a container image, move to the parking lot (a
  container could not scan: fs-inventory names owners from the scanning host's accounts), and the security review
  is taken off the roadmap.

## 0.12.0 (2026-11-01)

Twelfth release (wave 12, "access"): who may see and do what beyond labs' members and storage administrators,
scripts that use Pinax with a person's access, and the record of who did what. Three site roles (auditor, finance,
and division head), API tokens for scripts, the audit log in the app, and an access review with its sign-off, all
with every way of signing in. The demo has a person in each role, and its walk-through switches to each. The pilot
follows in wave 13, and reach, with optional sign-in with Microsoft Entra ID, in wave 14. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.11.0: back the catalog up ([Backups](docs/DEPLOYMENT.md#backups)), install the new version, and
restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)).
- **The catalog has four migrations**, `0002` to `0005`, which Pinax applies when it starts; with
  `PINAX_DB_AUTO_UPGRADE=false` it refuses to start until `pinax db upgrade` has applied them. The snapshot indexes
  are unchanged, so nothing needs rebuilding.
- **Behind oauth2-proxy**, add `"^/script/api/"` to `skip_auth_routes` in its configuration and restart it, so
  scripts with API tokens get through ([Single sign-on with oauth2-proxy](docs/DEPLOYMENT.md#single-sign-on-with-oauth2-proxy)).
  Without it, the proxy stops scripts, and nothing else changes.
- **One new setting**, `PINAX_TOKEN_MAX_DAYS` (365 by default), the longest an API token may last. No new
  dependency.
- Storage administrators and lab memberships given before the upgrade say *Not recorded* in the access review:
  Pinax did not record when they were given. Browsers load the new pages on their next visit.

### Added

- **Site roles.** Beside lab memberships, a person can be an *auditor* (sees everything a storage administrator does,
  people included, and changes nothing), *finance* (every lab's and department's charges, and the prices, free tiers,
  and capacities behind them; no folders), or *head of a division* (the labs of that division, as their members see
  them, to read). They are given on a person's page in *People and access*, each change audited, and a person can
  have several. Every check is on the server: seeing and changing are now separate questions, so reads an
  administrator once made alone are open to these roles, and changes stay with administrators, and with each lab's
  PI and delegates for its tags and plan. Pages show each role what it may use: finance lands on *Chargeback*, and
  auditors see the administration pages without their buttons
  ([Site roles](docs/ADMINISTRATION.md#site-roles)). The demo has one of each: Helen Marsh, Daniel Osei, and Grace
  Whitfield.
- **API tokens for scripts.** Anyone makes their own under *API tokens* (in the menu under their name), reading
  only or with their access, for a week to a year (`PINAX_TOKEN_MAX_DAYS`); administrators make *service tokens*
  for a named service, which belong to no one and read as finance or as an auditor. A token is shown once and
  stored as its SHA-256; it expires, its person or an administrator revokes it, and deactivating its person revokes
  it. Every change made with one is audited with its name, and each shows when and from where it was last used. A
  script sends it as `Authorization: Bearer …` to `/script/api/...`, which the sign-on proxy's configuration now
  lets through and Pinax answers only with a token; the user guide has a script that downloads a month's
  chargeback statement ([API tokens for scripts](docs/USER-GUIDE.md#api-tokens-for-scripts)).
- **The audit log in the app.** *Audit log*, for administrators and auditors: every change and sign-in, newest
  first, 50 a page, with who made it, the token it was made with, the address it came from, and its recorded detail;
  found by person (changes they made and changes to them), action or kind of action, lab, folder (and the folders
  in it), and days; *Download CSV* has every one that matches. A person's and a lab's recent changes link to theirs.
  Every audit event now records the address of the request that made it. The demo's site roles are given by its
  administrator, so they are in its audit log.
- **Access review.** *Access review*, for administrators and auditors: what is worth a look (labs with no PI,
  people who see nothing, tokens that can make changes as their person, and, with local sign-in, people who have not signed in for 90
  days), every site role, each lab's members and folders, and each person's access and what they see, with when
  each was given; *Find* across them; a CSV with a row for each piece of access; and *Record a review*, audited
  (`access.reviewed`), which auditors may do too ([Access review](docs/ADMINISTRATION.md#access-review)). Pinax now
  records when a person is made a storage administrator and when each lab membership is given. The demo's Helen
  Marsh has recorded a review.

### Changed

- **The roadmap.** Wave 12 (0.12.0) is access: roles, API tokens, the audit log in the app, and access reviews,
  which work with every way of signing in. The pilot moves to wave 13; reach (wave 14) keeps optional sign-in with
  Entra ID (with notes from Tundra's), local sign-in's two-factor codes and per-address limits, CI and the
  container image, and the security review; hardening is wave 15 (1.0.0).
- **The catalog's first migrations since its baseline**: `0002` adds the `user_role` table, `0003` the
  `api_token` table, `0004` the audit event's address, with indexes on its action and person, and `0005` when a
  person was made an administrator and when each lab membership was given (empty for those given before); Pinax
  applies them when it starts, or `pinax db upgrade` does where `PINAX_DB_AUTO_UPGRADE=false`.
- **The oauth2-proxy configuration** (`deploy/oauth2-proxy/pinax.cfg`) lets `/script/api/` through without signing
  in, for scripts with API tokens; copy the new `skip_auth_routes` line to an installed one.
- **The guides** follow the wave throughout: *How Pinax sees storage* explains site roles and API tokens;
  *Troubleshooting* has what goes wrong with tokens and roles; *Trying Pinax on your own data*, the administration
  guide's opening, the architecture's catalog, and *Development* (the new modules, guards, and endpoints) are up to
  date; the website's home page has *Access and audit*. `.env.example` and `deploy/pinax.env` list
  `PINAX_TOKEN_MAX_DAYS`.

## 0.11.0 (2026-10-31)

Eleventh release (wave 11, "deeper views"): the age map as an icicle and a sunburst, to see a folder up to eight
levels deep at once and find data deep in a chain of folders; and folding a lab's own tag into a standard one from
*Tags*. The roadmap adds what a review of the capabilities a product like Pinax should have found missing: a
setting for whether each filesystem's access times can be trusted, more roles, API tokens, the audit log in the app,
and load tests. It comes before the production pilot (now wave 12), reach (now wave 13, with sign-in with Microsoft
Entra ID optional), and hardening (wave 14, 1.0.0). See [pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.10.0: install the new version and restart Pinax ([Upgrading](docs/DEPLOYMENT.md#upgrading)). There
is no migration, and no new setting or dependency. Browsers load the new pages on their next visit.

### Added

- **The icicle and the sunburst.** The age map's *View* adds *Icicle* and *Sunburst* beside the map and the table: a
  folder four, six, or eight levels deep at once (*Levels*), each folder drawn beside the one it is in, as long as
  its share of it, sized and colored as on the map. The icicle has a column per level; the sunburst a ring per level
  around the folder, whose middle goes up a level. Folders under 0.25% of the place are left out. Hover a folder for
  its details and click it to open it, as on the map; saved views keep the view. `GET /api/depth` serves them
  ([Icicle and sunburst](docs/USER-GUIDE.md#icicle-and-sunburst)).
- **Folding a lab's own tag into a standard one, from *Tags*.** Each lab tag that folders have gets *Fold into a
  standard tag*: choose the standard tag and its value, or keep each folder's own; every folder with the lab's tag
  gets the standard tag, and the lab's tag is retired. Until now this was a request to the API only. Folding into a
  retired standard tag is refused ([Tags](docs/ADMINISTRATION.md#tags)).

### Changed

- **The roadmap.** Wave 11 is now deeper views (0.11.0), at the maintainer's request; the production pilot moves to
  wave 12, reach to wave 13, and hardening to wave 14 (1.0.0). Folding a lab's own tag into a standard one, carried
  from 0.10.0, is its second slice. Later waves gain: in the pilot, a setting for whether each filesystem's access
  times can be trusted; in reach, more roles (finance, auditor, division head) decided before the Entra ID group
  mapping, API tokens for scripts, and the audit log in the app; in hardening, load tests with many people at once.
  Sign-in with Entra ID stays optional: local sign-in and header mode remain, for small organizations and
  departments without access to their organization's Entra ID.

### Fixed

- `pinax seed` failed when the demo was reached through a link (as macOS's `/tmp` and `/var` are), since the scans
  recorded a different root than the filesystem's; it now scans each demo filesystem by its real path.

## 0.10.0 (2026-10-29)

Tenth release (wave 10, "operations"): what a production deployment needs from Pinax itself. The catalog can be
PostgreSQL, with migrations that upgrade it in place (SQLite stays the default, with nothing to install); logs of
every request and every audit event, as text or JSON; and Prometheus metrics to trend and alert on. With it comes
documentation for a new administrator to install, configure, and operate Pinax, and a website made from it with
screenshots of every page. It comes before the production pilot (now wave 11) and reach (now wave 12, with sign-in
with Microsoft Entra ID in Pinax itself). See [pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.9.0: back the catalog up first ([Backups](docs/DEPLOYMENT.md#backups)). When Pinax starts, the
first migration adopts the catalog in place, adding nothing it already has; `PINAX_DB_AUTO_UPGRADE=false` leaves
that to `pinax db upgrade`. Indexes are unchanged (version 7). Two new dependencies, Alembic and prometheus-client,
come with `uv sync`; PostgreSQL's driver comes with `uv sync --extra postgres`. `pinax serve` now works out the
person's address behind a proxy itself, from `PINAX_TRUSTED_PROXIES` and `X-Forwarded-For`, instead of uvicorn
(which trusted `127.0.0.1`, or `FORWARDED_ALLOW_IPS`). New settings: `PINAX_DB_AUTO_UPGRADE`,
`PINAX_DATABASE_POOL_SIZE`, `PINAX_LOG_LEVEL`, `PINAX_LOG_FORMAT`, `PINAX_LOG_FILE`, `PINAX_LOG_REQUESTS`,
`PINAX_SLOW_REQUEST_SECONDS`, `PINAX_AUDIT_LOG`, and `PINAX_METRICS_TOKEN` (`/metrics` is off until it is set).
The systemd units gain `LogsDirectory=pinax`, and oauth2-proxy's configuration lets `GET /metrics` through; copy
both from `deploy/` again.

### Added

- **PostgreSQL for the catalog.** `PINAX_DATABASE_URL` can point at PostgreSQL (`postgresql://pinax@host/pinax`),
  with Pinax installed with its `postgres` extra, for a catalog that IT runs, backs up, and replicates as it does
  its other databases. SQLite in `PINAX_VAR_ROOT` stays the default, with nothing to install. The whole test suite
  runs on both.
- **Migrations.** The catalog is created and upgraded by migrations (Alembic), on either database, when Pinax
  starts; `PINAX_DB_AUTO_UPGRADE=false` leaves that to `pinax db upgrade`, which can print its SQL for a database
  administrator (`--sql`). `pinax db status` says whether the catalog is up to date. Processes that start together
  take turns, and a catalog that a newer Pinax upgraded is refused. A catalog from 0.9.0 or earlier is adopted
  in place. `pinax db revision` writes a new migration, for developers.
- **`pinax db copy`** moves a catalog into another, empty database, such as SQLite into PostgreSQL: every table in
  one transaction, PostgreSQL's id sequences set past the copied rows, and every count compared.
- **Logs.** One line for each request to the API, with its status, the time taken and the part of it in index
  queries, the person, their address, and a request ID (returned as `X-Request-ID`); slow and failed requests are
  warnings (`PINAX_SLOW_REQUEST_SECONDS`). Every audit event is logged as well, once its change is committed, with
  who made it and from where (from the command line, the account that ran it), and optionally to a file of its own
  (`PINAX_AUDIT_LOG`) for security monitoring. Text for the journal, or JSON lines for a log collector
  (`PINAX_LOG_FORMAT`), to standard error or a file `logrotate` can rotate (`PINAX_LOG_FILE`,
  `deploy/logrotate/pinax`). A line when Pinax starts names its version and catalog. Never a password, token,
  request body, or query string.
- **Prometheus metrics** at `/metrics`, off until `PINAX_METRICS_TOKEN` is set and then only with it: for each
  filesystem, when its newest scan was taken, ingested, and failed, how long they took, its size, files, folders,
  cold data, scan errors, capacity, use, growth, and fill date; automatic ingest's heartbeat; snapshots, indexes,
  searches, people, labs, and sessions; Pinax's own disk; and from the web app, requests by route and status and
  their times, index queries, stopped queries, whole-filesystem query turns, and audit events by action, sign-ins
  among them. Filesystems are named, never labs, people, or paths. `deploy/prometheus/` has a scrape job and alert
  rules to start from, and oauth2-proxy lets Prometheus through to `/metrics`.
- **A website with the whole documentation** (`node docs/site/build.mjs` builds it into `site/`): a product home
  page, and every guide as pages with a menu, previous and next, and *On this page*, in light and dark themes and at
  a phone's width. It is built from the guides in `docs/`, so the two never differ, and checks every link, anchor,
  and screenshot.
- **Screenshots of every page**, 40 scenes in both themes, captured from a demo of their own by
  `node docs/capture/capture.mjs` driving headless Chrome.
- **New guides**: how Pinax sees storage (`docs/CONCEPTS.md`), a user guide (`docs/USER-GUIDE.md`), an
  administration guide (`docs/ADMINISTRATION.md`), every command (`docs/CLI.md`), troubleshooting
  (`docs/TROUBLESHOOTING.md`), and a map of them all (`docs/README.md`), so a new administrator has everything to
  install, configure, and operate Pinax.

### Changed

- **The person's address behind a proxy.** Requests from `PINAX_TRUSTED_PROXIES` are logged and audited, and
  sign-in sessions recorded, with the person's own address from `X-Forwarded-For`, worked out by Pinax rather
  than uvicorn.
- **The roadmap.** Operations comes next as wave 10 (0.10.0), before the production pilot (now wave 11) and reach
  (now wave 12), at the maintainer's request. Reach now plans sign-in with Microsoft Entra ID in Pinax itself, with
  OpenID Connect, rather than behind an authenticating proxy.
- *Storage charges* and *Costs* have icons of their own (a receipt and a banknote) instead of the tag *Tags* has, and
  *Searches* one of its own instead of *Age report*'s clock.

### Fixed

- Two Pinax processes opening a new SQLite catalog at the same moment could fail with "database is locked".
- The age map of a whole filesystem now marks top-level folders that are tagged, or hold tagged folders.
- The demo's *Fast* fills within the year again, before its scheduled expansion (120 TiB rather than 125), as the
  demo guide says; since 0.7.0 its trend had slowed past it.
- The deployment guide ran `pinax db upgrade` and `pinax db copy` without Pinax's settings; they now use the shell
  function from its step 3. It also says that local sign-in behind a proxy records the person's address.

## 0.9.0 (2026-10-29)

Ninth release (wave 9, "action"): totals that count a hard-linked file once, views a person saves and shares with
their labs, and searches of a whole filesystem that run in the background, past a page's time limit. It comes before
the production pilot (now wave 10, 0.10.0), which still waits for production storage. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.8.0: indexes are now version 7; older ones still answer, counting every hard link, so run
`pinax rebuild --outdated` (charges for storage in hard links fall when they are counted once). The catalog gains
`saved_view` and `search_job` tables, created at start-up. New settings: `PINAX_JOB_TIMEOUT` (3600) and
`PINAX_JOB_DAYS` (7); results of searches in the background are kept under `PINAX_VAR_ROOT/jobs`.

### Added

- **Saved views.** *Save view* on any report keeps the page as it is (the report, the folder, and the settings)
  under a name, to oneself or shared with one of one's labs; *My data* and *All data* list them, with who sees each.
  A view is only a page's address, so whoever opens it sees only what they may.
- **Searches in the background.** A search of a whole filesystem on *Find files* can run in the background, past a
  page's time limit: every match is kept, as a table and a CSV, on *Searches* for `PINAX_JOB_DAYS` (7), each search
  within `PINAX_JOB_TIMEOUT` (an hour), at most `PINAX_WIDE_QUERIES` at once. For administrators.

### Changed

- **Totals count a hard-linked file once.** A file with several hard links counts its size at its first link by
  path; its other links are files with no size, in every total and so in charges. The age map's panel says what a
  folder's extra links hold. *Find files* still lists every link. `pinax check` stays equal to `fs-inventory
  rollup`, which it now runs on a copy of a hard-linked scan with the extra links' sizes taken out.
- **Index version 7** keeps each folder's extra hard links. Older indexes still answer, counting every link;
  `pinax rebuild --outdated` counts them once.
- **The roadmap.** Action comes next as wave 9 (0.9.0), before the production pilot (now wave 10) and reach (now
  wave 11), since the pilot is still out of reach.

## 0.8.0 (2026-10-29)

Eighth release (wave 8, "folder tags"): folders described in terms a lab and IT share. Administrators keep a list of
standard tags (a default of nine to start), labs tag their folders with them and with tags of their own, and a tag
applies to everything below its folder. *Collections* finds data by tag across filesystems, with its size, cost,
history, and forecast; *Storage charges* splits a lab's month by grant or project; and *Legal hold* and *Keep until*
keep folders out of cleanup plans. Next is the production pilot (0.9.0), when production storage is reachable. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.7.0: the catalog gains `tag` and `folder_tag` tables, created at start-up, and the default tags are
added then. Indexes are unchanged (version 6). No new settings.

### Added

- **Tags.** *Tags* (for administrators) keeps the standard tags folders can have: each a flag, text, a date, or a
  choice from the site's own list, applied by lab PIs and delegates or by administrators only, with one value or
  more, and some protecting a folder from cleanup plans. A default list is added once: Project, Grant or award, Data
  stage, Source, Data classification, IRB protocol, Shared in a repository, Keep until, and Legal hold. A tag in use
  is retired rather than deleted; every change is audited.
- **Tagging folders.** From a folder's panel on the age map, a lab's PI or delegate tags it (and so everything below
  it), with the standard tags and with tags of the lab's own; the panel shows the tags a folder inherits from the
  folders above it. Tiles that are or hold tagged folders carry a dot, with their tags in the tooltip and the table.
  Administrators tag any folder, and fold a lab's tag into a standard one. `pinax tags import` tags folders in bulk
  from a CSV, as a dry run unless `--apply`.
- **Collections.** Find data by its tags across filesystems: the folders that have every tag asked for (Source is
  cryo-EM and Data stage is raw), on their own or from a folder above, among those the person may see, with their
  size, files, cold share, owner, tags, and monthly cost, their history and forecast, and a CSV. A folder inside
  another that matches is counted with it.
- **Charges by tag.** *Storage charges* splits each lab's month by a tag's values, by grant if its folders have one:
  each value's share of the lab's charge is its folders' share of the lab's average size, a folder inside another
  tagged one counting for its own value, and the rest is shown as not tagged; with a CSV.
- **Protected from cleanup.** A folder on *Legal hold*, or tagged *Keep until* a day not yet past, cannot be added to
  a cleanup plan, nor can anything inside it or any folder that holds it; a folder planned before it was protected
  is flagged, and suggestions leave protected folders out.

## 0.7.0 (2026-10-29)

Seventh release (wave 7, "cleanup plans"): what a lab could free, and what it would save. From a folder's panel on
the age map, a lab's PI or delegate marks folders to delete, move to cheaper storage, or compress, and sees the space
it would free and how much the lab's monthly charge would fall. Pinax suggests folders worth adding, and later scans
show what was done, following a folder that was renamed rather than removed by its inode. Pinax itself deletes,
moves, and compresses nothing. Next are folder tags (0.8.0). See [pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.6.0: indexes are now version 6 (each directory's inode, and workflow working folders); older ones
still answer, but their marked folders are found by path only and they offer no workflow folders, so run
`pinax rebuild --outdated`. The catalog gains `marked_folder`, `marked_folder_stat`, and `cleanup_item` tables,
created at start-up. No new settings.

### Added

- **Marked folders, followed across scans.** Folders marked for a cleanup plan (and, later, a tag) are kept by
  path with their directory's inode. Each scan finds them at their path, or at another path with the same inode
  (a rename or a move, offered to a person to confirm, since inodes are reused), or gone, and records their
  totals, so their history outlasts the snapshots' indexes.
- **Cleanup plans.** From a folder's panel on the age map, a lab's PI or delegate (or an administrator) adds it to
  the lab's cleanup plan: to delete it, move it to another filesystem, or compress it, with a note. *Cleanup plans*
  lists each lab's folders with what to do, their size when added and now, and who added them; a folder that moved
  is offered to confirm. Pinax deletes, moves, and compresses nothing: a plan records what the lab means to do.
- **What a plan saves.** Each plan shows the space it would free and the fall in the lab's monthly charge, at
  today's prices and free tiers, for each folder and filesystem and in all, with the yearly figure. A move is
  charged on the filesystem it goes to; compression is estimated from the types of file in the folder; a lab within
  its free tier is told that freeing storage saves nothing.
- **Progress from scans.** Each scan after a folder was added shows whether it is done (gone, or compressed by
  most of its estimate), partly done (smaller), moved (nothing freed), or still to do. *Cleanup plans* lists what
  is to do and what is done, by which scan, with the space freed so far and what it saves a month, and each plan
  downloads as CSV.
- **Suggestions for a plan.** *Cleanup plans* suggests folders to add, each with what it would free and save a
  month: workflow working folders and package caches (Nextflow `work/`, Snakemake `.snakemake/`, Cromwell
  executions, conda `pkgs/`, Singularity and Apptainer caches, found when the index is built), the largest cold
  folders, and the folders with the most uncompressed sequencing data. *Add* opens the dialog with the suggested
  action chosen.
- **Every lab's plan, for administrators.** *Cleanup plans* without a lab chosen shows what every plan would free
  and save, what is done, totals by filesystem, the largest folders still to do, and each lab's plan, with one CSV
  of every folder for the storage team.

### Changed

- **Index version 6** keeps each directory's device and inode. Older indexes still answer, but their marked folders
  are found by path only; `pinax rebuild --outdated` adds the inodes.

## 0.6.0 (2026-10-28)

Sixth release (wave 6, "where storage is heading"): forecasts. Every history carries a forecast of its size for
the next twelve months, the trend of its last six months of scans with a range and a backtest; administrators see
how much each filesystem holds and the month it fills at its trend; and lab members see what their labs will pay
over the next twelve months. Also in this release: labs and departments managed in the app, guidance for operating
Pinax, and time limits and new and removed files recorded at ingest, for filesystems of two billion files. Next
are cleanup plans (0.7.0). See [pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.5.0: indexes are now version 5; older ones still answer, comparing files when asked, and
`pinax rebuild --outdated` adds the new and removed files to them. The catalog gains a `capacity` table, created at
start-up. `pinax scan` writes `pinax.json` (what the storage reports) beside each new scan's manifest; scans made
before, or with fs-inventory directly, have none, so set capacities on *Capacity*. New settings:
`PINAX_QUERY_TIMEOUT` (180), `PINAX_WIDE_QUERIES` (2), and `PINAX_FILL_WARNING_MONTHS` (12). Behind oauth2-proxy,
set `upstream_timeout` above the query timeout (`deploy/oauth2-proxy/pinax.cfg` has 5 minutes).

### Added

- **Forecasts of size.** Every history comes with where the place is heading over the next twelve months: a
  straight-line trend through the last six months of scans (the median of the slopes between pairs of scans, so
  one odd scan barely moves it), carried forward from the latest scan, with a range and a backtest (what the same
  method forecast three months earlier, against the size now). A step, such as a cleanup, starts the trend again;
  a forecast needs six scans over eight weeks. *History* draws it after the last scan, as a dashed line over
  the shaded range, with *In a year* beside the other figures, a table of the months ahead, and the reason when
  there is none; the history CSV adds the months ahead (`kind` is `scan` or `forecast`). `/api/history` returns it
  as `forecast`.
- **Capacity, and when each filesystem fills.** *Capacity* (for administrators) shows how much each filesystem
  holds, how much is used, its growth per month, and the month it fills at its trend, with the earliest and
  latest within the range. `pinax scan` records what the storage reports for the filesystem (`statvfs`, in
  `pinax.json` beside the scan's manifest), and an administrator can set the capacity from a day on instead,
  including an expansion scheduled ahead (audited). Use is measured by the storage's own figure where scans have
  it, else space on disk. The overview shows each filesystem's share used and when it fills, and flags one that
  fills within `PINAX_FILL_WARNING_MONTHS` (12); a filesystem's *History* draws its capacity and shows *Fills*.
- **What labs will pay.** *Storage charges* shows each lab's charges for the next twelve months, at the trend of
  the folders it owns now on each filesystem, with the prices and free tiers as scheduled (a price change already
  set applies from its day), and a range; a filesystem with no trend yet is counted at the lab's latest size, and
  says why. *Chargeback* adds them up for every lab, after showing the month. `/api/charges` returns them as
  `ahead`, and `/api/admin/costs/ahead` the totals.
- **Labs and departments in the app.** *People and access* adds a lab or department (*Add lab or department*: a
  slug, a name, its kind, division, and research area), and each one's page changes its details, deactivates it
  (its members stop seeing its folders; its members and folders are kept, and its folders are still charged to
  it), and reactivates it, with its members, folders, and recent changes. Every change is audited as the import's
  are (`lab.created`, `lab.updated`, and `lab.deactivated`, `lab.reactivated`), and slugs follow the import's
  rules. Changing a lab's kind asks first, since its free tier for past months changes too.
- **Time limits for requests.** A request stops after `PINAX_QUERY_TIMEOUT` seconds (180 by default) and says
  what to narrow, and stops as soon as the browser leaves the page: the interface cancels a page's reads when
  another page opens, and Pinax interrupts their queries, so an abandoned search of a whole filesystem no longer
  keeps the server busy. At most `PINAX_WIDE_QUERIES` (2) file-level queries of a whole filesystem run at once;
  others wait their turn. `deploy/oauth2-proxy/pinax.cfg` waits five minutes for Pinax (`upstream_timeout`,
  oauth2-proxy 7.3 or later) instead of oauth2-proxy's 30 seconds.
- **New and removed files recorded at ingest.** Each index keeps every file new or removed since the previous
  scan (`file_changes`), so *What changed* lists them from a range of it: 15 ms for a million-file filesystem,
  against 0.4 s to compare the two scans' files. Against an older scan the files are still compared, in batches of
  groups of top-level folders, so memory is bounded by a group rather than the filesystem.
- **Sizing for two billion files** in `docs/DEPLOYMENT.md`: disk, memory, the room a build needs, what stays fast,
  and what to measure on the first production scan.
- **Guides for the demo and for real data.** `docs/DEMO.md` has how to run the demo, who is who, its six months
  and prices, and the walk-through, which used to be in the README; `docs/SETUP.md` is new, on running Pinax on
  your own data. The README is shorter and links to both.

### Changed

- **Index version 5.** Older indexes still answer, comparing files when asked; `pinax rebuild --outdated` adds
  the new and removed files to them.
- ***Find files* shows its results before counting them.** The count of all matches is a second pass over the
  files, so it is asked for separately (`/api/files/count`, or `total=false` on `/api/files`), and only when the
  page is full.
- **`pinax seed` runs only when `PINAX_ENVIRONMENT=demo`.** It deletes the catalog and indexes in
  `PINAX_VAR_ROOT`, and was refused only in `prod`, so a `dev` setup with real data could be wiped by mistake.
  The default environment is `demo`, so the demo is unchanged.
- **Guidance for operating Pinax.** `docs/ARCHITECTURE.md` says what Pinax keeps (the catalog, the indexes, and
  the scans), what each is for, what can be made again, and which to back up, and why the catalog moves to
  PostgreSQL in wave 10 (it said PostgreSQL was the production database; production uses SQLite until then).
  `docs/DEPLOYMENT.md` adds which scans to keep (Pinax never deletes them), disk totals, a safe online backup and
  restore of the catalog, reading the whole audit log, and what support staff need to know about charges and
  statements. The scan-size figure is the measured one, about 40 bytes per entry, everywhere.
- **The roadmap.** Forecasts (0.6.0), cleanup plans (0.7.0), and folder tags (0.8.0) come next, since they need
  no production storage; the production pilot is now wave 9 (0.9.0), and reach, action, and hardening follow it.
  Ideas that need a system Pinax has no access to, such as digests by email, Slack or Teams messages, and quotas
  from the storage system, are kept in a parking lot rather than planned.

## 0.5.0 (2026-10-27)

Fifth release (wave 5, "costs and chargeback"): what storage costs each lab and department. Administrators set a
price per month for each filesystem and free tiers for labs and departments, from a day on; each month is charged
on the time-weighted average of its scans, like a utility bill. Lab members see what their labs pay and how each
charge is worked out, and finance gets a monthly statement as CSV. The demo has prices, so its six months make six
months of charges. Next is the production pilot (0.6.0), when production storage is reachable. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.4.0: the catalog gains `price`, `free_tier`, and `folder_owner` tables, created at start-up, so an
existing catalog keeps working; nothing is charged until a price is set. Ownership history starts with the upgrade:
a folder that changed owner before it is charged to its current owner for past months. `PINAX_CURRENCY` sets the
currency (USD by default). Indexes are unchanged (version 4).

### Added

- **Prices and free tiers (wave 5, slice 1).** *Costs*, for administrators, sets what each filesystem's storage
  costs per month, per GB, GiB, TB, or TiB, from a day on (earlier prices are kept, and future ones scheduled), and
  how much is free: one free tier for every lab and one for every department (which may be none), with exceptions
  for particular labs. Every change is audited. `PINAX_CURRENCY` sets the currency (USD by default).
- **Monthly charges (wave 5, slice 2).** Each lab's and department's charge on each filesystem for a month, from
  folder history: the time-weighted average of its folders' sizes (each scan holds until the next), less its free
  tier, at the price in effect, worked out exactly and rounded to the cent once per lab and filesystem. The month in
  progress is an estimate to its end. Storage no one owns is unbilled. For administrators at
  `/api/admin/costs/charges?month=YYYY-MM`.
- **Storage charges (wave 5, slice 3).** A page for everyone in a lab or department: what each of their labs pays
  for a month, by filesystem and folder, with each charge worked out in words (average size, less the free tier,
  at the price, for the days it applied), and each lab's past months. This month's charge is an estimate to the
  month's end and shows on *My data*. Administrators may look at any lab's.
- **Chargeback (wave 5, slice 4).** For administrators: every lab's and department's charges for a month, totals
  by filesystem with the prices that applied, and the storage no one owns, with a CSV statement for finance (a row
  for each lab or department on each filesystem, marked final or estimate). Monthly charges are faster: about
  25 ms for every lab for a month on a year of weekly scans of 2,000 folders (`bench/bench_charges.py`).
- **Ownership history.** Pinax now records each change of a top-level folder's owner (in the app or by
  `pinax import`), so past months are charged to the owners they had. The new `folder_owner` table is created at
  start-up; folders that have never changed need no history.
- **Demo prices.** `pinax seed` sets prices and free tiers: *Fast* at $25 per TB a month and $22 from the 16th of
  last month, a terabyte free for every lab and none for departments, the Lindqvist Lab's own 5 TB from the 10th of
  last month, and *Secure* at $40 per TiB with nothing free. The README demo script walks through the charges.

## 0.4.0 (2026-10-27)

Fourth release (wave 4, "people and sign-in"): Pinax can be run by a site without single sign-on, and without CSV
files. People are managed in the app, as in Tundra; a site without an identity provider signs people in with
passwords Pinax keeps, and can move to single sign-on later with one setting. The demo is kept as it was. Next are
costs and chargeback (0.5.0); the production pilot follows when production storage is reachable. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.3.0: the catalog gains sign-in columns on `user` and a `login_session` table, both added at
start-up, so an existing catalog keeps working. Pinax now refuses to start with `PINAX_AUTH_MODE=demo` when
`PINAX_ENVIRONMENT=prod`; a production install uses `local` or `header`. Indexes are unchanged (version 4).

### Added

- **People in the app.** *People and access* has a People tab, with views of active people, administrators,
  people with no access, and inactive ones, and search; and a person editor to add someone, change their name,
  email, title, lab memberships, and storage administrator role, and deactivate or reactivate them. Every change is
  audited with its before and after, and the person's page shows their recent changes. People are never deleted; a
  deactivated person cannot sign in and keeps their access, unused, until reactivated. At least one active
  administrator always remains, and nobody can remove their own role or deactivate themselves. `pinax import`
  follows the same rules for usernames and emails. API: `GET`, `POST`, and `PUT /api/admin/people[/{username}]`,
  and `POST /api/admin/people/{username}/deactivate` and `/reactivate`.
- **Signing in without single sign-on.** `PINAX_AUTH_MODE=local`: people sign in with a username and a password
  Pinax keeps (scrypt). Administrators give people temporary passwords, made up by Pinax and shown once, which must
  be changed at the first sign-in; everyone can change their own and sign out. Five failed sign-ins in a row lock
  an account for 15 minutes. Sessions are kept on the server and end on signing out, after 12 hours, on
  deactivation, and when a password is set or changed. Every sign-in, failure, lock, and password change is
  audited. `pinax user add | password | list` makes the first administrator. Settings: `PINAX_SESSION_HOURS`,
  `PINAX_LOGIN_MAX_FAILURES`, `PINAX_LOGIN_LOCKOUT_MINUTES`, `PINAX_PASSWORD_MIN_LENGTH`, `PINAX_COOKIE_SECURE`.

### Changed

- Pinax refuses to start with `PINAX_AUTH_MODE=demo` when `PINAX_ENVIRONMENT=prod`: the demo lets anyone be anyone.
  Demo mode is otherwise unchanged, and remains the default.
- New catalog columns are added at start-up, so an existing catalog keeps working after an upgrade.

## 0.3.0 (2026-10-27)

Third release (wave 3, "change over time"): where the growth comes from and whether data is ageing. Each index
records how every directory changed since the previous scan, checked against `fs-inventory rollup` of both scans;
the demo has six months of scans to show it; and the interface gains history charts, a change map, a report of
what changed, and any kept scan in every report. Age is now shown hot to cold. Built and checked on small and
synthetic data (up to a million files); the production pilot (wave 4) measures it at scale. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.2.0: indexes are now version 4. Indexes built by 0.2.0 still answer, but have no change since the
previous scan, so the change map and What changed for them compare by joining an older kept index, and `pinax
check` cannot check their changes; `pinax rebuild --outdated` builds them again, oldest first. Snapshots ingested
from now on record their filesystem's totals for History; earlier ones are summed from folder history, which is
slower on large catalogs. `/api/history` takes `fs`, `path`, `lab`, `snapshot`, and `at`, instead of `fs` and
`folder`. There is no catalog schema change.

### Added

- **Comparing two scans (wave 3, slice 1).** Each new index records how every directory changed since the
  filesystem's previous scan: both scans' files, folders, bytes, allocated bytes, and files and bytes per age
  bucket, and which folders are new or removed (`changes`, index version 4). `pinax check` compares it with
  `fs-inventory rollup` of both scans, and `pinax rebuild --outdated` adds it to existing snapshots, oldest first.
- **A history to show (wave 3, slice 2).** `pinax seed` takes six scans of each filesystem, dated a month apart,
  with six months of activity between them: a lab that grows, cleanups, a project moved between labs, a lab that
  compresses its FASTQ files, data ageing past the cold threshold, and a lab that joins (the Quintero Lab, with a
  new PI, Valeria Quintero). `bench/synth_scan.py --evolve SCAN --days N` writes a scan as it might look N days
  later, for checking and timing comparisons at any size.
- **History charts (wave 3, slice 3).** *History*, in the sidebar and every report's links, shows how a folder,
  lab or department, filesystem, or a person's home grew and aged over its scans: size by age as stacked
  columns, with files, cold share, and average age as small charts on the same dates, one readout for all four,
  and a table view with CSV. Top-level folders, labs, and filesystems have every scan; deeper folders the
  retained snapshots. `/api/history` takes the same places as the other reports (`fs`, `path`, `lab`,
  `snapshot`) instead of `fs` and `folder`.

- **The change map (wave 3, slice 4).** *Change map*, after the age map, colors the treemap by how much each
  folder grew (teal) or shrank (gold) since an earlier scan: the previous one by default, or any whose index is
  kept. New and removed folders are drawn, and a removed folder can be opened. Size by the larger of then and
  now, size now, or size then; one or two levels; a table view. `/api/changes` serves it.

- **What changed (wave 3, slice 5).** *What changed*, after the change map, lists for any folder and two scans
  where it grew and shrank most, the new and removed folders, and the largest new and removed files, with the
  number and size of each, and a CSV of each list. `/api/changed` serves it.

- **Older snapshots in the interface (wave 3, slice 6).** Every report has a scan picker beside its date: the
  latest scan, or any earlier day whose scan is kept in full; an older scan is marked, with a way back, and links
  keep it. A day kept only as folder totals opens History, which marks it. *Scans* links each snapshot. Every report
  endpoint takes `at` (a day), and `/api/scan-days` lists a place's scan days.

### Changed

- **Age colors, hot to cold.** The age map, age bars, legends, and history now show recent data in red and cold
  data in blue: red from under 90 days (the darkest) to one to two years (the palest), blue from two to three years
  (the palest) to ten years or more (the darkest), split at the default two-year cold threshold. The orange-to-red
  ramp made all data look warm. Both themes have their own validated steps; tiles without files are a lighter gray.

- Ingest records each snapshot's whole-filesystem totals, so a filesystem's history reads one row per scan.
  Snapshots ingested earlier are summed from folder history instead, which is slower on large catalogs (about a
  second for 300,000 folder rows).

## 0.2.0 (2026-10-26)

Second release (wave 2, "ready for real storage"): everything a first production deployment needs, built and
checked without production storage, which the production pilot (wave 4) brings. Every directory is checked
against `fs-inventory rollup`; real-world shapes and 100 million files are handled; new scans are ingested
automatically; labs and people are imported from CSV; and there is an installation guide with systemd units and
oauth2-proxy sign-on. See [pinax-spec/roadmap.md](pinax-spec/roadmap.md).

Upgrading from 0.1.0: indexes are now version 3. Indexes built by 0.1.0 still answer, but they have neither the
precomputed cold folders nor the age-bucket fix below; `pinax rebuild --outdated` builds them again from their
scans. The catalog gains a `heartbeat` table (created at start-up) and a `skipped` snapshot status.

### Added

- **Independent cross-check (wave 2, slice 1).** `pinax check` compares every directory of a snapshot index with
  `fs-inventory rollup`, run on a shadow of the scan with Pinax's age buckets: files, directories, bytes,
  allocated bytes, incomplete directories, oldest and newest modification time, newest access and change time,
  and files and bytes per age bucket. It takes a snapshot ID or a scan directory, lists the directories that
  differ, and exits 1 on any difference. The demo scans and 1- and 10-million-file synthetic scans match on
  every directory; tests run the check on an edge-case scan when fs-inventory is installed.
- **Real-filesystem shapes (wave 2, slice 2).** `synth_scan.py --wide N --deep D` adds a folder of N files, a folder
  of N/10 subfolders, and a deep chain; `bench_index.py` reports a scan's shape and query timings without any path
  or name. `pinax check --age-depth N` bounds rollup's memory on very large scans.
- **Deployment kit (wave 2, slice 6).** `deploy/` holds systemd units for the web app, automatic ingest, and a
  weekly scan per filesystem (run as an unprivileged user, with the scan given only `CAP_DAC_READ_SEARCH`), an
  environment file, and an oauth2-proxy configuration. `docs/DEPLOYMENT.md` is now a step-by-step installation
  guide. `/api/health` needs no sign-in and names nothing: `ok`, `degraded` (a missing index, or automatic ingest
  stopped), or 503. `pinax rebuild SNAPSHOT_ID... | --outdated` builds ready snapshots' indexes again from their
  scans, in place, after an upgrade or a lost index; the web app opens rebuilt indexes without a restart.
  `scripts/sso-check.py` checks header mode behind a real oauth2-proxy with a stand-in identity provider.
- **Bulk onboarding (wave 2, slice 5).** `pinax import` reads labs, people, memberships, and folder ownership from
  up to four CSV files (format in `docs/IMPORT.md`, examples in `examples/import/`). It lists every change first and
  changes nothing without `--apply`; any ambiguous or invalid row (a key listed twice, a username differing only in
  case, a reference to something that doesn't exist, an unknown column) refuses the whole import with its file and
  line. Applied changes are audited one by one with the interface's actions, plus a summary with each file's
  checksum. Running it again makes only the differences.
- **Automatic ingest (wave 2, slice 4).** `pinax ingest --watch [FOLDER]` checks a folder every few minutes
  (`--interval`) and ingests each new complete scan once, after `fs-inventory verify`. Scans still running or
  interrupted are left until finished; incomplete and failed ones are recorded as skipped, with why. Failed and
  skipped scans show on *Scans* with the error and are never retried automatically. Watchers and manual ingests
  share a lock, so any number can run at once without building two indexes together or ingesting a scan twice.
  *Scans* shows whether the watcher is running; `--once` runs one pass for a timer and exits 1 if a scan failed.
- **Build threads fit the memory limit (wave 2, slice 3).** Steps that read the scan use only as many threads as
  fit `PINAX_BUILD_MEMORY_LIMIT`, from the size of the scan's row groups, and halve them and retry if a step still
  runs out of memory. The 8 GB default builds 100 million files in about two minutes on a 10-core laptop; 17 GB
  and all ten threads were no faster.
- **Precomputed cold folders (wave 2, slice 3).** Each index holds, per age threshold, the largest folders in which
  nothing is younger (`cold_units`), so cold-folder reports for a whole filesystem read a range of rows instead
  of joining every directory with its parent. A file exactly on a threshold now counts as old enough, as in the
  age histograms. Indexes are now version 3; older ones still answer, at query time.
- **More file types (wave 2, slice 2).** Camera photo and video formats (HEIC, WebP, camera raw, action-camera
  video), macro-enabled spreadsheets and Access databases, Visio drawings and Windows metafiles,
  executables and libraries, and Apple disk images now have categories; a real disk had 35% of its bytes in
  *other* before and 0.8% after. New snapshots use them.

### Fixed

- **Sign-on headers from anyone (wave 2, slice 6).** In header mode, Pinax believed the username header on any
  request that reached it. It now believes it only from `PINAX_TRUSTED_PROXIES` (this host by default) and
  refuses it from anywhere else.
- **Large scans ran out of memory (wave 2, slice 3).** Building the index of a 100-million-file scan stopped at the
  8 GB limit: fs-inventory writes row groups of about a million entries, each thread reading one decodes all of
  it, and ten threads needed more than 8 GB. See the thread budget above. Files are also staged and sorted in at
  most 64 groups of top-level folders (`files/gNNNNNN/`) instead of one partition per folder, so the staging
  write keeps a bounded number of files open however many top-level folders there are; indexes built before
  still read.
- **Treemaps of wide folders (wave 2, slice 3).** The two-level treemap ranked the children of every subfolder,
  not only of the 60 shown, and ranked all subfolders to total the rest: 310 ms for a root with 2,000 top-level
  folders, now 39 ms.
- **Age buckets at their edges (wave 2, slice 1).** Ages are whole microseconds from the scan's start instead of
  fractional days, whose rounding put a file exactly on a bucket edge in the younger bucket for about one scan
  start time in eleven (one in four at the ten-year edge). Indexes are now version 2.
- **Nanosecond scans (wave 2, slice 2).** Scans made with `--time-unit ns` failed to build; their times are now
  kept as microseconds, truncated toward zero as fs-inventory rollup does.
- **Leftover parts (wave 2, slice 2).** The build reads only the parts a scan's manifest lists, so files left by an
  interrupted run in the scan folder are not counted twice.
- **Odd names in the interface (wave 2, slice 2).** Control characters and bidirectional overrides in names are
  shown as escapes, so a name with a newline no longer looks like one with a space and `report\u202Etxt.exe` no
  longer displays as `reportexe.txt`. Deep folders no longer push the page sideways: long breadcrumb trails
  collapse and long paths are clamped.
- **Revisited directories (wave 2, slice 1).** A directory reached a second time under `--detect-cycles` no
  longer counts as incomplete; its contents are counted where it was first found, as fs-inventory does.

## 0.1.0 (2026-10-26)

First release (wave 1, "see the data"): a working proof of concept. See
[pinax-spec/roadmap.md](pinax-spec/roadmap.md) for what wave 1 contains and what comes next.

- Ingest fs-inventory 1.0.0 Parquet scans into per-snapshot indexes (DuckDB and Parquet) with subtree totals
  for every directory.
- Age map treemap with drill-down, and reports for any folder: ages, file types, cold folders, owners, and
  file search with CSV export.
- Home pages for PIs and lab members and for IT, storage health, scans, and people and access.
- Demo seed, tests, synthetic-scale benchmarks, and documentation.
