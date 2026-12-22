# Requirements – Expense Splitter

## Goal
Let a group of friends record shared expenses and see who owes whom.

## User stories
1. As a user, I can **create a group** so that I can track expenses for a trip, a flat or an event.
2. As a user, I can **add members** to a group so that everyone is included.
3. As a user, I can **add an expense** (who paid, how much, what for) so that it is recorded.
4. As a user, I can choose **how an expense is split**: equally, by percentage, or by exact amounts.
5. As a user, I can **list all expenses** of a group to check what was entered.
6. As a user, I can **see each member's balance** to know who is owed money and who owes money.
7. As a user, I get **clear error messages** when I enter invalid data.
8. As a user, I can **see who should pay whom** so that we can settle all debts.

9. As a user, I can **register and log in** so that only I can see my groups.
10. As a user, I can **sign in with my Google account** so that I need no new password.

## Functional requirements
| ID | Requirement |
|----|-------------|
| F1 | Create and list groups; get one group by id |
| F2 | Add a member to a group (names must be unique inside the group) |
| F3 | Add an expense with payer, amount, description, participants and split type |
| F4 | Split types: `equal`, `percentage` (must total 100), `exact` (must total the amount) |
| F5 | Shares always add up exactly to the expense amount (no lost cents) |
| F6 | List the expenses of a group |
| F7 | Compute balances: positive = is owed money, negative = owes money; all balances sum to 0 |
| F8 | `GET /health` returns status ok (used for monitoring) |
| F9 | Suggest payments that bring all balances to zero |

| F10 | Register, log in and log out; a user can access only their own groups |
| F11 | Sign in with Google; the first sign-in creates the account |

## Validation rules
- Group name and member name cannot be empty.
- Amount must be a number greater than zero.
- The payer and all participants must be members of the group.
- Unknown group id returns HTTP 404. Invalid data returns HTTP 400.

## Non-functional requirements
- Runs on `0.0.0.0:5000` (Docker and Render).
- Automated tests run on every push (CI) and the app is built and deployed automatically (CD).
- Data is stored in a database (SQLite locally, PostgreSQL on a server).
- Only password hashes are stored.
