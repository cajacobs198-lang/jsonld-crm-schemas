# JSON-LD CRM schemas

Example JSON-LD schemas for go-to-market data, built on [schema.org](https://schema.org) with small, clearly marked extensions:

| File | What it models |
|---|---|
| [`salesforce/account-prospect.jsonld`](salesforce/account-prospect.jsonld) | A Salesforce Account that hasn't bought yet: fit, intent and trial signals, the buying committee, and an open Opportunity with full **MEDDPICC** qualification |
| [`salesforce/account-customer.jsonld`](salesforce/account-customer.jsonld) | The same Account as a SaaS customer: subscription, ARR, health, usage, compliance, and a renewal Opportunity |
| [`recruiting/candidate-profile.jsonld`](recruiting/candidate-profile.jsonld) | A candidate profile for recruiting: skills, dated work history, credentials, preferences, consent, and an application |

All people, companies and figures in the examples are fictional.

## Design principles

- **schema.org first.** A built-in property is used wherever its meaning fits: `Organization`, `Offer` with `UnitPriceSpecification` for per-seat pricing, `Role` for team and contact roles, `Action` types with `actionStatus` for process steps, `InteractionCounter` for usage. Every schema.org term was checked against schema.org V30.1.
- **Extensions live in their own namespaces**, so it's always clear what's standard:
  - `sf:` holds fields that only make sense inside Salesforce (Type, Rating, Owner, Opportunity stage).
  - `saas:` holds SaaS business concepts that survive a CRM migration (ARR, subscriptions, health, trial signals).
  - `meddpicc:` holds the sales-qualification method, independent of any CRM.
  - `rec:` holds recruiting concepts (work authorization, availability, job preferences, consent).
- **Child records point to their parent**, as Salesforce lookup fields do: Subscriptions and Opportunities reference the Account by `@id`.
- **People are referenced, not repeated.** MEDDPICC fields link to the Account's contacts by `@id`, so each person is defined once.
- **Store inputs, calculate outputs.** MRR, seat utilization, the MEDDPICC total and notice deadlines are left out on purpose; calculate them so they never drift.
- **Placeholders:** replace `data.yourco.example` and `example.com` with a domain you control, and build each `@id` from the 18-character Salesforce ID.

validator.schema.org will flag the extension terms, and schema.org properties reused on extension types, as unexpected. That's normal for an extension.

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
| **D**ecision Process | An ordered `ItemList` of schema.org Actions (`ReviewAction`, `VoteAction`, `AuthorizeAction`, `ChooseAction`), each with an owner (`agent`), `actionStatus` and a target date |
| **P**aper Process | The same step structure, plus whose contract template is used, the signatory, procurement and legal contacts, and the usual cycle length (ISO 8601 duration) |
| **I**dentify Pain | Each pain has a dollar impact and `feltBy`, plus a dated `compellingEvent` |
| **C**hampion | Contact reference, status (coach / potential / tested), influence, personal win |
| **C**ompetition | Vendors plus "do nothing" and "build in-house", each with status, `theirEdge` and `ourEdge` |

Because dates and durations are fields rather than notes, risks can be checked automatically. In the prospect example, the planned verbal commit (2027-02-27) plus procurement's 45-day cycle lands on 2027-04-13, 13 days after the Opportunity's close date.

In Salesforce, the single-value parts (economic buyer, champion, scores) fit as Opportunity fields. The list-shaped parts (metrics, criteria, process steps, competitors) work better as related records than as long text fields.

## Recruiting candidate profile

Built for matching candidates to jobs, not for search-engine rich results:

- **Left out on purpose:** gender, birth date and place, nationality, photo and full street address. These are protected characteristics or bias risks. Keep any equal-employment reporting data in a separate store.
- **Skills** are terms from a skills taxonomy, wrapped in `Role` to carry proficiency and a start date.
- **Work history** uses `EmployeeRole` / `OrganizationRole` with start and end dates.
- **Job preferences** reuse `JobPosting` property names (`employmentType`, `jobLocationType`, `baseSalary`), so a candidate and a posting line up field for field.
- **Applications** are separate `ApplyAction` records, because pipeline stage belongs to an application, not to a person.
