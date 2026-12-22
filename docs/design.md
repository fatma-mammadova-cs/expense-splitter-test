# Design – Expense Splitter

## Architecture
```mermaid
flowchart LR
    Client[Client / curl] --> Routes[Flask routes<br/>src/app.py]
    Routes --> Service[ExpenseService<br/>src/services.py]
    Service --> Factory[Split factory<br/>src/factory.py]
    Factory --> Strategies[Split strategies<br/>src/splits.py]
    Service --> Models[Models<br/>src/models.py]
    Service --> Settlement[Settle-up<br/>src/settlement.py]
    Service --> Storage[Singleton storage<br/>src/storage.py]
    Routes --> Auth[Accounts<br/>src/auth.py]
    Auth --> Storage
    Storage --> DB[(Database)]
```

## UML class diagram
```mermaid
classDiagram
    class SplitStrategy {
        <<abstract>>
        +name
        +split(amount, participants, details)
    }
    class EqualSplit
    class PercentageSplit
    class ExactSplit
    SplitStrategy <|-- EqualSplit
    SplitStrategy <|-- PercentageSplit
    SplitStrategy <|-- ExactSplit

    class Factory {
        +get_split_strategy(split_type) SplitStrategy
    }
    Factory ..> SplitStrategy : creates

    class Member {
        +name
    }
    class Group {
        +id
        +name
        +members
        +expenses
    }
    class Expense {
        +id
        +paid_by
        +amount
        +description
        +split_type
        +shares
    }
    Group "1" o-- "*" Member
    Group "1" o-- "*" Expense

    class ExpenseService {
        +create_group(name)
        +add_member(group_id, name)
        +add_expense(...)
        +list_expenses(group_id)
        +get_balance(group_id)
        +settle_up(group_id)
    }
    class Storage {
        <<singleton>>
        +engine
        +clear()
    }
    ExpenseService --> Storage
    ExpenseService --> Group
    ExpenseService ..> Factory : uses
```

## Sequence: adding an expense
```mermaid
sequenceDiagram
    participant C as Client
    participant R as Flask route
    participant S as ExpenseService
    participant F as Factory
    participant T as Split strategy
    C->>R: POST /groups/1/expenses
    R->>S: add_expense(...)
    S->>F: get_split_strategy("equal")
    F-->>S: EqualSplit
    S->>T: split(amount, participants)
    T-->>S: shares
    S-->>R: Expense
    R-->>C: 201 Created + JSON
```

## Design patterns used
| Pattern | Where | Why |
|---------|-------|-----|
| **Strategy** | `src/splits.py` | Equal, percentage and exact splits are interchangeable algorithms behind one interface. A new split type needs a new class only. |
| **Factory** | `src/factory.py` | Turns a string such as `"equal"` into the right strategy, so the service does not depend on concrete classes. |
| **Singleton** | `src/storage.py` | All services share one database engine and its connection pool. |

## Money handling
Amounts use `Decimal` rounded to 2 places, never `float`, so cents are not lost.
Leftover cents (for example 10.00 split by 3) are given one by one to the first
participants, so the shares always add up exactly.
