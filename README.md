# JSON-LD CRM schemas

**How much new revenue is in a $261,000 renewal opportunity?** In this fictional example, Brightline Health already pays $207,000 a year. The rep is proposing 100 additional seats worth **$54,000 in additional annual revenue**. Counting the entire renewal as expansion would overstate the opportunity by $207,000.

| What to inspect | [During evaluation](salesforce/account-prospect.jsonld) | [As a customer](salesforce/account-customer.jsonld) |
| --- | --- | --- |
| Salesforce account ID | `001Ab00000Q1xYzAAB` | `001Ab00000Q1xYzAAB` |
| Account rating | Hot | Warm |
| Opportunity | $207,000 in new business | $261,000 renewal with upgrade |
| Linked identifiers | Trial workspace | Stripe customer `cus_EXAMPLE123`, workspace and Zendesk organization |

The account keeps its identity. Each deal gets its own ID. The [validation script](scripts/check.py) preserves both snapshots so a later rating change doesn’t rewrite the original evaluation.

## Explore the model

Seven linked examples follow a fictional workforce scheduling company selling to hospital networks. They use [schema.org](https://schema.org) with small extensions for Salesforce, SaaS metrics and sales qualification.

| File | What it models |
|---|---|
| [`salesforce/account-prospect.jsonld`](salesforce/account-prospect.jsonld) | A Salesforce Account that hasn't bought yet: fit, intent and trial signals, the buying committee, and an open Opportunity with full **MEDDPICC** qualification |
| [`salesforce/account-customer.jsonld`](salesforce/account-customer.jsonld) | The same Account as a SaaS customer: subscription, ARR, health, usage, compliance, and a renewal Opportunity |
| [`gtm/ideal-customer-profile.jsonld`](gtm/ideal-customer-profile.jsonld) | The ideal customer profile as a schema.org `BusinessAudience`: weighted fit criteria, disqualifiers, tiers, buyer personas, and a scored assessment of one account |
| [`relationships/warm-paths.jsonld`](relationships/warm-paths.jsonld) | Who knows whom: ranked intro paths to an executive nobody has met, plus a champion's job change that opens a new deal |
| [`deals/win-loss-review.jsonld`](deals/win-loss-review.jsonld) | A lost deal as a schema.org `Review`: ratings by aspect, pros and cons, buyer quotes, a reason taxonomy, and how the MEDDPICC score changed over the deal |
| [`customers/reference-program.jsonld`](customers/reference-program.jsonld) | A customer advocate: per-activity consent with limits, an approved case study and quote, and a log of reference calls tied to deals |
| [`product/feature-demand.jsonld`](product/feature-demand.jsonld) | Feature requests as schema.org `Demand` that accounts `seek`, each linked to a deal or renewal, so the roadmap can be weighed in revenue |
| [`recruiting/candidate-profile.jsonld`](recruiting/candidate-profile.jsonld) | A candidate profile for recruiting: skills, dated work history, credentials, preferences, consent, and an application |

All people, companies and figures in the examples are fictional.

The eighth file is a standalone recruiting example. My essay [Why a Whale Isn’t a Fish, and What That Means for Your Data Model](https://github.com/cajacobs198-lang/Writing/blob/main/why-a-whale-isnt-a-fish-and-what-that-means-for-your-data-model.md) explains why the categories we choose matter.

## One account, two points in time

The checker uses the prospect record for the original fit assessment. Its combined view keeps complementary properties and selects the customer value for explicitly listed changes. Unexpected conflicts fail validation and identify the field and files involved.

Run `python3 -m unittest discover -s scripts` to test both states, reversed file order, conflicting data and mismatched IDs.

## How the CRM examples connect

Follow the buying committee through the linked examples.

- The prospect's MEDDPICC says the **CFO approval has no named contact**. `warm-paths` names the CFO and ranks three routes to an introduction.
- The best backup route runs through a customer advocate, but `reference-program` shows **she has used up this quarter's reference calls**.
- `win-loss-review` shows a deal lost after **its champion left**. `warm-paths` picks her up at her new company, where she opens a new deal.
- That lost deal's main loss reason is a missing feature. `feature-demand` shows **four accounts want it**, across open deals, a renewal and the lost deal.
- `ideal-customer-profile` recalculates the prospect's fit score from its criteria and confirms it matches the account record.

## Design principles

- **schema.org first, used creatively.** A built-in type is used wherever its meaning fits:

  | Concept | schema.org type |
  |---|---|
  | Ideal customer profile | `BusinessAudience` (employees, revenue, years in operation) |
  | Buyer persona | `Audience` |
  | Per-seat pricing, add-ons | `Offer`, `UnitPriceSpecification`, `addOn` |
  | Process steps with status | `ReviewAction`, `VoteAction`, `AuthorizeAction`, `ChooseAction` with `actionStatus` |
  | Win-loss interview | `Review` with one `Rating` per `reviewAspect`, `positiveNotes`, `negativeNotes` |
  | Buyer and customer quotes | `Quotation` with `spokenByCharacter` |
  | Reference calls | `CommunicateAction` |
  | Relationships | `knows` and `colleague`, wrapped in `Role` for context and strength |
  | Intro paths | `ItemList` of people |
  | Feature requests | `Demand`, linked from each account with `seeks` |
  | Roadmap status | `CreativeWork` with `creativeWorkStatus` |
  | Reason codes, tiers, priorities | `DefinedTermSet` |

  All schema.org terms used are from schema.org V30.1.
- **Extensions live in their own namespaces**, so it's always clear what's standard:
  - `sf:` holds fields that only make sense inside Salesforce (Type, Rating, Owner, Opportunity stage).
  - `saas:` holds SaaS business concepts that survive a CRM migration (ARR, subscriptions, ICP, advocacy, feature demand).
  - `meddpicc:` holds the sales-qualification method, independent of any CRM.
  - `rec:` holds recruiting concepts (work authorization, availability, job preferences, consent).
- **Files extend each other.** A file can add properties to a node defined in another file by repeating its `@id`. For example, `feature-demand` adds `seeks` to accounts defined elsewhere.
- **Child records point to their parent**, as Salesforce lookup fields do.
- **People are referenced, not repeated.** Each person is defined once and linked by `@id`.
- **Store inputs, calculate outputs.** Totals, scores, deadlines and usage against limits are left out on purpose; `scripts/check.py` calculates them.
- **Placeholders:** replace `data.yourco.example` and `example.com` with a domain you control, and build each `@id` from the 18-character Salesforce ID.

validator.schema.org will flag the extension terms, and schema.org properties reused on extension types, as unexpected. That's normal for an extension.

## Running the checks

```bash
python3 scripts/check.py
```

It needs only Python's standard library. It loads every file as one graph, fails if any `@id` reference points at nothing or a stored number disagrees with its inputs, and prints what the data implies. Pass `--as-of YYYY-MM-DD` to evaluate quarterly limits on another date. Abridged output:

```
References: 128 checked, 0 unresolved
MEDDPICC
  Brightline Health: Workforce Scheduling (land): 16/24 across 8 of 8 elements
    ! paper process ends 2027-04-13, 13 days after the 2027-03-31 close date
  Lakeshore Regional Health: Workforce Scheduling (land): score went 9 -> 17 -> 12; biggest late drop was champion (3 -> 0)
Ideal customer profile
  Brightline Health: 86/100 = Tier 1; account record says 86 / Tier 1 ok
Reference program
  Priya Shah (Summit Valley Clinics): 2 of 2 reference calls this quarter, AT LIMIT until 2027-01-01
Warm paths
  Customer advocate to CFO (former colleagues): 2 hops, medium, backup
    ! Priya Shah is at the reference-call limit
Feature demand (weighted by priority)
  Union contract rules engine (In development): $253,500 open pipeline, $48,000 renewal ARR, $180,000 already lost
```

## Salesforce Account field mapping

| Salesforce | JSON-LD |
|---|---|
| `Id` | `@id` and `identifier` (plus Stripe, Zendesk and product IDs) |
| `Name`, `Website`, `Phone`, `Description` | `name`, `url`, `telephone`, `description` |
| `NumberOfEmployees` | `numberOfEmployees` (QuantitativeValue) |
| `Industry` / `NaicsCode` | `sf:industry` / `naics` |
| `DunsNumber`, `YearStarted`, `Tradestyle` | `duns`, `foundingDate`, `alternateName` |
| `BillingAddress` / `ShippingAddress` | `contactPoint` → `PostalAddress` with `contactType` billing or shipping (PostalAddress is a subtype of ContactPoint) |
| `ParentId` | `parentOrganization` |
| `OwnerId` | `sf:owner` |
| Account Team, Contact Roles | `sf:accountTeam`, `sf:keyContact`, wrapped in `Role` with `roleName` |
| `Type`, `Rating`, `Ownership`, `AccountSource`, `AnnualRevenue`, `LastActivityDate` | `sf:*` (no schema.org equivalent) |

## MEDDPICC

MEDDPICC sits on the **Opportunity**, because qualification is per deal: one account can have several deals with different buyers.

Every element has the same three fields:

- `meddpicc:score`, from 0 to 3: **0** unknown, **1** our assumption, **2** confirmed by the customer, **3** validated (tested, or in writing)
- `meddpicc:evidence`: what supports the score
- `meddpicc:gap`: what's still missing

| Element | Structure |
|---|---|
| **M**etrics | Each metric has a baseline, a target, and `confirmedBy` (a contact) |
| **E**conomic Buyer | Contact reference, `lastMet`, `budgetStatus` |
| **D**ecision Criteria | Each criterion has a category, a priority, and `ourPosition` (strong / parity / weak) |
| **D**ecision Process | An ordered `ItemList` of schema.org Actions, each with an owner (`agent`), `actionStatus` and a target date |
| **P**aper Process | The same step structure, plus whose contract template is used, the signatory, procurement and legal contacts, and the usual cycle length (ISO 8601 duration) |
| **I**dentify Pain | Each pain has a dollar impact and `feltBy`, plus a dated `compellingEvent` |
| **C**hampion | Contact reference, status (coach / potential / tested), influence, personal win |
| **C**ompetition | Vendors plus "do nothing" and "build in-house", each with status, `theirEdge` and `ourEdge` |

`meddpicc:history` keeps dated snapshots of all eight scores, so a win-loss review can show when a deal turned.

In Salesforce, the single-value parts (economic buyer, champion, scores) fit as Opportunity fields. The list-shaped parts (metrics, criteria, process steps, competitors) work better as related records than as long text fields.

## Recruiting candidate profile

Built for matching candidates to jobs, not for search-engine rich results:

- **Left out on purpose:** gender, birth date and place, nationality, photo and full street address. These are protected characteristics or bias risks. Keep any equal-employment reporting data in a separate store.
- **Skills** are terms from a skills taxonomy, wrapped in `Role` to carry proficiency and a start date.
- **Work history** uses `EmployeeRole` / `OrganizationRole` with start and end dates.
- **Job preferences** reuse `JobPosting` property names (`employmentType`, `jobLocationType`, `baseSalary`), so a candidate and a posting line up field for field.
- **Applications** are separate `ApplyAction` records, because pipeline stage belongs to an application, not to a person.

## A note on relationship data

`warm-paths` records who knows whom. Build that only from sources people agreed to: your CRM, your own team's opt-in network reviews, and contacts' public job changes. Don't scrape private networks. Every relationship carries a `saas:source` so you can tell where it came from.

## License

MIT. See [LICENSE](LICENSE).
