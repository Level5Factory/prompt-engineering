# Lindqvist Lockers: instructions for agents

## Web service

### Database migrations
One migration per pull request, and never together with the code that needs it. Add columns as nullable first, fill them with a Winchline job in batches of 5,000 rows, and set the constraint in a later release. The tables `parcel` and `door_event` hold over 200 million rows, so an index there is built concurrently and only between 01:00 and 04:00. Dropping a column needs a yes from Ingrid, the data lead, because the warehouse reads the same tables.

### Carrier API versions
- Carriers call us under `/carrier/v3` and `/carrier/v4`. v2 is switched off.
- v3 is frozen: fix bugs, add no fields.
- A new field in v4 is optional and appears in the sandbox 30 days before production.
- Never rename or reorder the values of `parcel_state`; two carriers map them by position.
- Removing anything takes six months' notice, which the partner manager sends, not you.

### Background jobs
Winchline runs every job at least once, so a job must survive a second run with the same arguments. Pass ids, never whole objects. A job that takes over 90 seconds is killed and queued again; split long work into chunks of 500 parcels. The queue `doors` is only for opening commands, `mail` is for messages, `slow` takes the rest. A new scheduled job goes into `schedule.toml` with the name of its owner.

### Timeouts for outgoing calls
Calls to carriers: 3 seconds to connect, 8 to read, two retries with a random delay. Calls to a locker go through the `longarm` client, which has its own limits. Do not wrap it in another retry: a repeated open command once emptied eleven compartments. The payment provider gets no retry without an idempotency key. If a carrier fails 20 times in a minute, the breaker opens and its parcels go to the state `awaiting_carrier`.

### Feature flags
Flags live in Dimmerbank and are named `team.purpose.yyyymm`, where the month says when the flag should be gone. They start switched off. Turn a flag on for the four office lockers first, then for 5 % of customers, then for everybody. A flag older than 90 days breaks the build of `hallporter`: remove the dead branch from the code first and the flag second. Fees and door control must never depend on a flag.

### Fees and rounding
Amounts are integers in cents. The late fee starts 72 hours after the delivery message, not after the door closed, and stops at 600. It is calculated only in `fees/ladder.py`; the app and the invoices ask the service and do not repeat the rule. Round once, at the invoice line, half up. A changed price needs the signed tariff sheet from finance in the ticket and a new row in `ladder_cases.csv`.

## Locker firmware

### Memory limits
The controller has 256 KB of RAM; 41 KB were free at the last release.
- No heap allocation after `boot_done()`.
- No exceptions and no `std::string` in `src/core`.
- Stack per task 2 KB, radio task 4 KB.
- Display texts stay in flash, through `FSTR()`.
- If static memory grows by more than 1 KB, paste the difference of the map file into the pull request. Tobias, the firmware lead, decides.

### Door control code
The files under `src/door` decide whether a compartment opens. Two people review every change there, one of them from the hardware group. A solenoid gets current for 400 ms at most and then rests for 2 seconds; longer pulses burnt the coils at 14 sites. Never open two doors at the same time, except in service mode. Believe the door sensor, not the command: a door counts as closed only after three equal readings.

### Watchdog and long work
The watchdog resets the controller after 6 seconds. Feed it in the main loop only, never in a driver or a wait loop, because that hides a hang. Cut work longer than 200 ms into steps with the `Slicer` class. Before a flash write, call `wd_extend(4000)` once. After three resets within ten minutes the locker starts in safe mode: doors still open by code, but no telemetry is sent.

### Board revisions
Three boards are in the field: B (212 lockers), C (540) and D (148). We ship one image for all, so ask `board_rev()` at run time and do not add compile-time switches. B has no radio chip and half the flash. A feature may be missing on B, but the locker must then leave it out of its capability message. Pin 17 on C is wired to the lamp by mistake; do not use it.

### Offline pickup codes
A locker without network for more than 5 minutes checks codes by itself. It holds a signed list of the parcels inside, valid for 48 hours. Offline codes have 8 characters, online codes 6, and letters that look like digits are left out. After 5 wrong tries the keypad locks for 10 minutes. Offline openings are kept in the ring buffer `offline_log` and sent, oldest first, once the network is back.

### Compartment bus protocol
Controller and compartments talk over a two-wire bus at 19,200 baud.
- Frame: address, length, command, up to 24 bytes, checksum.
- Address 0 reaches all compartments and is forbidden for open commands.
- Leave 5 ms between frames; units from our first supplier lose data below that.
- New commands take a free number from 0x60 to 0x7F and are entered in `bus_commands.md`. The supplier owns the lower numbers.

### Building and flashing
1. Build only in the container `doorkeep-build:11`. Local compilers give images that differ from the signed ones.
2. Run `make image REV=all`, then `make sizecheck`.
3. Flash a desk unit with `doorctl flash --desk`. The option `--fleet` belongs to the release manager.
4. Read the boot log for 60 seconds and look for `cfg ok`.

The bootloader is never updated remotely, because a failure there means that a technician must travel.

## Customer app

### Texts and translations
App texts are written in English in `strings/source.yaml`. The translation agency returns Swedish, Finnish and Polish every Thursday. Give each new key a note with its context and its maximum length. Do not translate anything yourself, not even a button; mark it `needs_translation`. "Locker", "compartment" and "pickup code" have fixed translations in `glossary.yaml`. With more than 10 untranslated keys, the release build stops.

### Unlocking by phone
The open button appears only if the phone is within 15 metres by radio signal, or if the customer has scanned the code on the locker. Ask for permission to use the location at that moment, never at the start. After the tap, show the compartment number in large digits before the door opens. If no confirmation arrives within 7 seconds, show the pickup code and the help number. The button then stays grey for 30 seconds.

### Push messages
- Three per parcel at most: delivered, reminder after 48 hours, last day.
- None between 21:00 and 08:00 in the time zone of the locker.
- No name of a shop or sender, since the text shows on a locked screen.
- Marketing uses the separate channel `news`, which is off by default. The marketing lead approves each message.
- As soon as the parcel is collected, `notify/cancel.py` must remove the reminders.

### Accessible screens
Every control needs a label for screen readers and a touch area of 48 points. Text grows to 200 % without cutting off the pickup code. The locker map shows full, free and out of service with shapes, not only with colours. Before a change to the pickup flow goes out, Samira from support tries it with a screen reader; book her a day ahead. Lockers with low compartments carry the field `reachable_seated`, and the filter for it must stay on the first screen.

### Usage events
Describe a new event in `events/catalogue.yaml` before you send it: name, reason, owner, and the date on which it will be removed. Names follow the pattern `pickup_code_shown`. An event never carries a pickup code, a phone number or an exact position; reduce the position to the id of the nearest locker. Without consent, only the four events in the group `necessary` are sent. The app sends events in batches of 30, or when it closes.

## Data warehouse

### Layers of models
`raw` is a copy of the sources and nobody changes it. `clean` renames columns, casts types and removes test lockers. `mart` holds what people read. A model reads only from the layer directly below, and reports read only `mart`. Every model in `mart` needs a description, an owner and a test for its unique key; otherwise the nightly run at 02:30 skips it and complains in the channel `#granary`.

### Duplicate door events
Lockers send door events again after a network break, so about 3 % of `raw.door_event` are duplicates. Recognise them by `locker_id`, `board_serial` and `event_seq`, never by time. The serial number matters because the sequence starts at zero when a technician changes the board. The macro `dedupe_door_events` does all this. Events that arrive more than 7 days late go to `clean_door_event_late` and leave closed months untouched.

### Days and time zones
Stored times are in UTC. A day in a report is the local day of the locker, according to `site.time_zone`, because the Finnish sites are one hour ahead of the others. Use `local_day()` instead of a cast. Weeks start on Monday. On the two days when the clocks change, the hourly report has 23 or 25 rows; that is correct, so do not repair it. Billing months close on the third working day at noon.

### Backfills
1. Estimate rows and cost with `granary plan`. Above 40 euros, ask the data lead.
2. Write into a shadow table with the suffix `_bf`.
3. Compare the monthly sums with the old table and explain every difference above 0.5 %.
4. Swap the tables after 06:00, when the nightly run is over.
5. Keep the old table for 14 days.

Months that finance has closed are not filled again; they get a correction row.

### Occupancy figure
Occupancy is compartment hours used, divided by compartment hours available. Hours out of service do not count as available. It is not the share of full compartments at noon, which the sales team used until last year, so old slides show other numbers. Read it from `mart_occupancy` and name the period and the number of sites beside it. Leave sites younger than 60 days out of averages. Figures of a single shop leave the company only through the partner manager.

### Personal columns
Names, phone numbers and e-mail addresses exist only in the schema `vault`, which agents cannot read. Elsewhere a customer is a `customer_key`. The key changes every 1 January, so it cannot count customers across years. Show groups of fewer than 10 customers as "<10". If a question really needs contact data, prepare the SQL and a reason of one sentence, and the data lead runs the query herself.

## Incidents

### Severity levels
- S1: doors open without permission, or more than 50 lockers are down. Call the duty engineer at any hour.
- S2: one carrier or 10 to 50 lockers affected. Call within 30 minutes, between 07:00 and 22:00.
- S3: all others. Ticket in Notchboard by the next working day.

Between two levels, choose the higher one. Only the duty engineer lowers a level or closes an incident in Bellringer.

### Searching the logs
Sawdust keeps service logs for 30 days and locker logs for 90. Start with the `trace_id` of the parcel, which runs through service, queue and locker. Keep a search within 6 hours of log time, because wider ones slow down the alarms on the same machines. Locker clocks can be wrong by 2 minutes, so sort by `received_at` when you compare both sides. Copy the lines into the incident: links to a search expire after a week.

### Locker shows offline
Check in this order:
1. Gatewarden, tab Power: is there mains current? The battery lasts 4 hours.
2. Neighbours within 20 km on the same mobile network. More than three silent means the network is at fault.
3. Last telemetry. Above 60 °C the fan is blocked.
4. One remote restart with `longarm restart`, but never while a courier is signed in at the locker.

Still silent after 20 minutes: propose a technician.

### Unexplained door opening
Treat it as a possible theft until it is explained. Block the compartment in Gatewarden with the reason `unexplained_open`, secure the log with `longarm hold-logs`, and inform the duty engineer and the head of operations. Do not restart the locker, since that erases its last 4,000 events. Support tells the customer only what text block D-7 says. The most frequent harmless cause is the master card of a technician, so look for a T-1 order on that day.

### Rolling back the service
`ship rollback hallporter` takes about 4 minutes and reaches the last five versions. First check whether a migration has run since then. If the release carries the mark `no-return`, going back breaks the courier login, and only a new version helps. An agent proposes the rollback with its reason; the duty engineer starts it. Announce the start and the end with times in the channel `#support-live`, because couriers are signed out.

### Incident review
Every S1, and every S2 that comes back, gets a review within 5 working days. Use `review.md` from the `incidents` repository: timeline in local time, effect in parcels and customers, what helped, what hindered, actions. Write roles instead of names. Five actions at most, each with an owner and a date. You write the draft; somebody who was not on duty leads the meeting and publishes the final text.

## Releases

### Service release days
`hallporter` goes out Monday to Thursday between 09:30 and 15:00. From 20 November to 6 January only fixes are released, since the number of parcels triples. The release manager of the week, named in the topic of `#ship`, presses the button. Prepare the list of changes, the migrations with their duration, the flags concerned and the way back. Afterwards watch `open_success_rate` for 30 minutes and report at once if it drops below 98.5 %.

### Firmware rollout waves
1. The 4 office lockers, 3 days.
2. 20 shop lockers, at least 5 of each board revision, 7 days.
3. 200 lockers, none in stations, 7 days.
4. All others, stations last.

Updates run from 01:00 to 04:30. A wave stops if more than 1 % of its lockers do not report back within 15 minutes. The hardware lead signs each wave on the rollout sheet; without this signature the next wave stays closed.

### App store submissions
The app is released every second Tuesday, and the branch is cut on the Thursday before, as the stores may need 3 days for their check. Attach the account `store-review` and the video of a pickup, because their testers have no locker. Release to 10 %, after two days to 50 %, after four days to all. Halt if crash-free sessions fall below 99.4 %. Only the product owner has the logins of the stores.

### Release notes
Write three versions from the same list of changes:
- For `#ship`: every change with its ticket number.
- For support, one day ahead: what customers will see or ask, with screenshots.
- For the stores: 400 characters at most, no ticket numbers, and not the phrase "bug fixes and improvements".

For firmware, name the board revisions concerned. Mention a security fix only when the whole fleet has it, in words agreed with the security officer.

### Urgent fixes
A fix outside the release days starts from the tag that is in production, not from `main`. Name the branch `hotfix/<ticket>`, make the smallest possible change, and leave refactoring and library updates out. One reviewer from the group that owns the code is enough; the long test suite may run afterwards. Bring the fix back to `main` on the same day. Firmware has no such path: its shortest rollout takes 48 hours, and the CTO decides on it.

### Fleet settings
Opening hours, volume, light and heating of lockers are settings in Quiltboard, not code. Each change has a scope: one locker, one group, or all. More than 25 lockers need the approval of a second person in the tool. Lockers fetch their settings every 15 minutes, so wait for two rounds before you judge the effect. The limits are in `settings/schema.yaml`; a locker silently refuses a value outside them and keeps the old one.

## Testing

### Locker simulator
`mocklocker run --site small` imitates a site; `--site large` has 60 compartments. Add faults with `--fault jam:12` (door 12 stuck) or `--fault net-loss:300` (seconds). The simulator is good for the protocol and the service. It knows nothing of coil heat, radio range or the display, so door timing is proved on the rig. Recordings in `tapes/` come from real lockers; new ones must pass through `tape-scrub` before they are committed.

### Booking the rig
The rig in the workshop has one locker of each board revision. Book it in the calendar "Rig" for 2 hours at most; the nightly tests own it from 22:00 to 05:00. Agents reach it with `rigctl`, which works only during their booking. Before you finish, close all doors, set the supply to 24 V and put the standard image back. If a door jams, stop and ask the workshop, which is staffed on weekdays from 08:00 to 16:00.

### Carrier contract tests
Each of our six carriers has a folder in `contracts/` with example requests and replies that both sides agreed on. A changed serializer must pass all six. If a test fails, the example is right and the code is wrong, unless the partner manager holds a newer agreement in writing. Tests against a carrier's sandbox reach their real machines: 100 requests a day at most, sender `LQTEST`, never at weekends.

### Load tests
Use the environment `stage-big`. Normal staging shares its database with the training course for couriers. The reference is the Monday before Christmas: 140 open commands per second and 9,000 couriers signed in, with 95 % of the answers under 700 ms. Tell the platform engineer one day ahead. The environment costs 30 euros an hour, so switch it off after the run and check that it is off. Results go to `loadtests/results`, named after the commit.

## Documentation

### Runbooks
One runbook per alarm, with the same file name as the alarm, in `runbooks/`. Fixed order: meaning, first check, commands to copy, when to wake somebody, date of the last exercise. It has 60 lines at most and must be enough for a tired person at three in the morning, without links to follow. Try every command on staging before you write the date. After 6 months without an exercise, the duty report lists the runbook as expired.

### Decision records
A choice that would take more than a week to undo gets a numbered record of one page in `decisions/`: situation, options, decision, price we pay. It starts as `proposed`; only the CTO sets it to `accepted`. An accepted record is never edited. Write a new one and link the two. Read the folder before you suggest a message queue, a second database or another language for the firmware: all three were refused, with reasons.

### Partner API pages
The pages for carriers are generated from `openapi/carrier.yaml`, so change the descriptions there and never the HTML. Every endpoint has an example that works in the sandbox with the parcel numbers `LQ-TEST-001` to `LQ-TEST-050`. For each error code, say what the carrier should do next. The word is "compartment", not "box" or "door". Pages appear on Wednesdays, after the partner manager has approved them, with a dated line in the changelog.

### Installer handbook
The readers are technicians of two outside firms, who use it on a phone, in the cold and with gloves. One action per step, one photo per step, lengths in millimetres, torque in newton metres. A warning stands before the step, not after it. Part numbers come from `parts.csv`. Operations prints two editions a year, in March and September, so collect small changes in `handbook/next.md`. The hardware lead checks every sentence about mains voltage.

## Support questions

### Tracing a parcel
Support asks with a parcel number or the last four digits of a phone number. Open "Parcel trace" in Gatewarden and answer with state, locker, last event and next step.
- `in_transit` for over 48 hours: the carrier is responsible, support sends form C-2.
- `stored`, but no code arrived: send it again, twice at most.
- `returned`: the courier took it after 7 days, and nobody can call it back.

### Refunds and goodwill
Support staff may refund up to 15 euros, the support lead up to 100, finance above that. An agent prepares the refund in Gatewarden as a draft with a reason code from R1 to R9 and never books it. The late fee is returned in full if the locker was offline for more than 2 hours during the pickup period; `longarm uptime` shows this. Damaged contents are a matter for the carrier, so promise nothing.

### Proof of identity
Before support gives out a pickup code, the customer names the parcel number and repeats a one-time code sent to the stored phone number. If the number has changed, the sender must correct it; we cannot. For a remote opening, the customer stands at the locker and reads out the four digits on its display. Never ask for a photo of an identity card, as we may not store it. Requests from the police go unanswered to the office of the CEO.

### Questions from shops
The 610 lockers in shops belong to 480 host partners, whose tickets in Helphatch have the category `host`. They are paid on the 10th, according to the occupancy of the month before; the calculation is in `mart_host_payment`. Only our technicians may move a locker, even by one metre. Shops change their opening hours themselves in the host portal, with effect from the next day. Anything about the contract goes to the partner manager.

### Reply drafts
Agents write drafts in Helphatch, and a person sends them. The first sentence is the answer, the second says what the customer can do now. 120 words at most, in the customer's language if it is English, Swedish, Finnish or Polish, otherwise in English. Leave out internal words such as "longarm" or "S2". Apologise once. If a text block from A to F fits, change only the fields in brackets. Mark threats and letters from lawyers with `lead`.

### Sending a technician
Order with form T-1 in Gatewarden: locker, compartment, fault code, what was tried, hours of access. Priority 1 comes within 4 hours and costs 280 euros; it is only for a parcel locked in or a door that does not close. Everything else waits for the weekly round. The northern region has one technician, on Tuesdays and Fridays. Put all open faults of a site into one order. Cancelling after 17:00 on the day before costs the full price.

## Security and privacy

### Keys and certificates
Secrets are kept in Keywell under `team/system/name`. Agents get tokens for staging only, valid for 60 minutes. Locker certificates last 2 years and renew themselves from day 640; a locker that was switched off during that time must be enrolled again on site. Changing the signing key of the pickup codes takes 72 hours, with both keys valid. If a secret reaches a commit, tell the security officer at once: rewriting the history does not help.

### Locker camera pictures
The 290 lockers in stations have a camera. Pictures are deleted after 72 hours, unless operations sets a hold. Agents do not open, describe or compare them. When support asks who took a parcel, give the time of the opening and explain how the customer reports it to the police. Changes under `camera/` need a review by the privacy officer. Face detection is forbidden by the contract with the railway, even for counting people.

### Customer deletion requests
The law gives us 30 days; we aim for 10.
1. Look for open parcels or unpaid fees. If there are any, wait and tell the customer.
2. Prepare `forget-customer` in Gatewarden with the request number. The privacy officer starts it, and it clears service, app and vault.
3. Helphatch is not included; the support lead deletes the tickets by hand.
4. Invoices stay for 7 years.
5. Confirm with text block P-3.

### Dependency updates
The robot `bumpwren` proposes updates every Monday. Any developer may merge a patch version with green tests; a minor version waits for the next sprint, a major one needs its own ticket. A new library needs a licence from `licences.allow`, a release within the past 12 months and more than one maintainer. Copyleft licences are excluded in the firmware and the app. Code copied into `third_party/` gets a file `ORIGIN` with its version and our changes.

## Sites and carriers

### Opening a site
- Survey form L-4, signed by operations, with photos of floor and wall.
- Mobile signal of at least -95 dBm, measured with the shop door closed.
- A socket with its own 10 A fuse.
- Create the site in Gatewarden as `planned`. The id is three letters of the town and a number, such as `NOR-014`.
- Set it to `live` after 5 test parcels.

Carriers learn the address from the Friday file, 10 days ahead.

### Work in railway stations
Stations have rules of their own. Work on site is possible from 22:00 to 05:00 with a permit, form J-9, which must be requested 15 working days ahead. The loudspeaker stays at level 4 or lower. When the station gives the evacuation signal, the lockers refuse all openings and show an arrow to the exit; no update may change that. Only the head of operations talks to the railway, so send her your questions in one list.

### Adding a carrier
Plan 10 weeks: contract by the partner manager, sandbox keys, examples in the contract folder, training of the couriers, pilot with 10 lockers for 3 weeks, opening. The carrier code has three capital letters and is never used again, even after a carrier leaves. Couriers get personal cards, not shared ones. Set `max_share`, the part of a locker that one carrier may fill, to 35 %. The pilot ends only after 20 parcels have gone through the return process.

### Closing a site
Hosts and carriers hear of it 8 weeks ahead. Set `accepting=false` 10 days before the last day, so that all pickup periods run out in time. Parcels that are left go to the nearest locker with form M-3. The technician erases the controller with `doorctl wipe`, and the certificate is revoked on the same day. Never delete the site: set it to `retired`, because invoices and the warehouse refer to its id for years.
