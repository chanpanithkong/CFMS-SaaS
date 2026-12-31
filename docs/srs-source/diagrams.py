from api_spec import B
D = {}
for k in ('order_state', 'ticket_state', 'check_state'): D[k] = tuple(B['mmd'][k])
D['posting'] = ('From order to receipt', B['mmd']['posting'][1])
D['context'] = ('System context', '''flowchart TB
  subgraph CL["Client companies (each fully separate)"]
    A["Cashier, server, kitchen and bar"]
    O["Tenant owner and managers"]
  end
  subgraph OP["Platform operator team"]
    P["Administrator, support, billing, operations"]
  end
  S["FBPOS SaaS platform"]
  A --> S
  O --> S
  P --> S
  S --> G["Payment and KHQR providers"]
  S --> D["Delivery partners"]
  S --> M["E-mail and messaging"]
  S --> F["Client accounting export"]
  S --> H["Printers, drawers and displays"]''')
D['modules'] = ('Modules', '''flowchart TB
  subgraph CP["Control plane"]
    TEN["M17 Tenants"] --> PLN["M18 Plans"]
    PLN --> SUB["M19 Billing"]
    PAD["M21 Platform administration"]
    DGV["M23 Data governance"]
  end
  subgraph SH["Shared foundation"]
    AUT["M20 Workspace sign-in"] --> IAM["M01 Outlets, users, grants"]
  end
  subgraph TP["POS modules in each workspace"]
    MNU["M02–M03 Menu and prices"] --> ORD["M04–M06 Service and kitchen"]
    ORD --> BIL["M07–M08 Checks and payments"]
    ORD --> INV["M09–M12 Recipes and stock"]
    BIL --> FIN["M13–M16 Loyalty, delivery, close, reports"]
  end
  TEN --> AUT
  PLN --> IAM
  IAM --> MNU
  OFF["M22 Offline continuity"] --> ORD
  DEV["M24 Public API"] --> ORD''')
D['three_tier'] = ('Tiers', '''flowchart TB
  B["Tenant web app and registers<br/>client.pos.example"] --> GW["Gateway: TLS, workspace lookup, rate limits"]
  K["Platform console<br/>separate address"] --> GW
  GW --> API["FastAPI modular monolith<br/>tenant plane and control plane"]
  API --> CTX["Transaction with tenant context"]
  CTX --> DB[("PostgreSQL with forced row security")]
  API --> R[("Redis, keys by tenant")]
  API --> ST[("Private files, paths by tenant")]
  DB --> W["Workers: outbox, billing, sync, exports"]
  W --> EX["Payment, message and webhook adapters"]''')
D['deploy'] = ('Deployment', '''flowchart TB
  N["Internet"] --> LB["Load balancer and firewall"]
  LB --> W1["Web × 2"]
  LB --> A1["API × 2 or more"]
  A1 --> PB["PgBouncer transaction pool"]
  PB --> P1[("PostgreSQL primary")]
  P1 --> P2[("Standby in another zone")]
  A1 --> RD[("Redis")]
  A1 --> OS[("Object storage")]
  WK["Workers × 2"] --> PB
  P1 --> BK[("Encrypted backups, separate account")]
  SP["Status page on separate hosting"]
  OUT["Outlet: registers, printers, local bridge"] --> LB''')
D['auth'] = ('Auth', '''sequenceDiagram
  participant U as Staff user
  participant W as Workspace address
  participant A as API
  participant D as PostgreSQL
  U->>W: Open client.pos.example
  W->>A: Look up workspace
  A-->>U: Company name and sign-in methods
  U->>A: Login name and password
  A->>D: Set tenant context, find user in this tenant only
  D-->>A: User and grants
  A-->>U: Second factor request
  U->>A: Code
  A-->>U: Token with tenant and realm
  U->>A: Business request with token
  A->>A: Token tenant equals address tenant
  A->>D: Set tenant context and run query
  D-->>A: Rows of this tenant only''')
D['tenant_life'] = ('Client company lifecycle', '''flowchart TB
  A["Request or order form"] --> B["Provisioning"]
  B --> C["Trial, 14 days"]
  C --> D["Active"]
  D --> E{"Invoice paid?"}
  E -->|"Yes"| D
  E -->|"No"| F["Past due, restricted, suspended"]
  F -->|"Paid"| D
  F -->|"90 days overdue"| G["Closed"]
  D -->|"Client cancels"| G
  G --> H["Export available for 90 days"]
  H --> I["Erased with certificate"]''')
D['provision'] = ('Workspace provisioning', '''flowchart TB
  S["Start with operation key"] --> A["1 Tenant and address"]
  A --> B["2 Roles"]
  B --> C["3 Outlet"]
  C --> D["4 Terminal"]
  D --> E["5 Owner invitation"]
  E --> F["6 Trial subscription"]
  F --> G["7 Finish and open"]
  C -.->|"Failure: keep completed steps"| R["Retry from failed step"]
  R -.-> C''')
D['overdue'] = ('Overdue schedule for a due date of 8 March 2027', '''flowchart TB
  A["8 March: due"] --> B["9, 11 and 15 March: reminders"]
  B --> C["23 March: restricted<br/>selling continues"]
  C --> D["7 April: suspended<br/>from trading cutoff"]
  D --> E["6 June: closed"]
  E --> F["4 September: may be erased"]
  B --> P["Payment confirmed: active within 5 minutes"]
  C --> P
  D --> P''')
D['support'] = ('Client-approved support access', '''sequenceDiagram
  participant S as Support agent
  participant P as Platform
  participant O as Tenant owner
  S->>P: Request access with ticket and reason
  P->>O: Show agent, reason and end time
  O->>P: Approve
  P-->>S: Read-only access, at most 4 hours
  S->>P: Open pages, contact details masked
  P->>P: Record each page
  P-->>O: Access history
  Note over S,P: Access ends by agent, client or time limit''')
D['offline'] = ('Offline sale and synchronization', '''sequenceDiagram
  participant T as Terminal T1
  participant K as Local printer
  participant S as Platform
  participant V as Supervisor
  S-->>T: Lease, price snapshot, receipts 1001 to 1200
  Note over T,S: Internet connection lost
  T->>T: Sell for cash, store encrypted event
  T->>K: Receipt and station slip
  Note over T,S: Connection returns
  T->>S: Upload events in device order
  S->>S: Post each event once at snapshot price
  S-->>T: Confirm last sequence
  S->>V: Conflict, shortage 15 g
  V->>S: Resolve
  T->>S: Close shift''')
D['signin'] = ('Workspace sign-in decision', '''flowchart TB
  A["Open workspace address"] --> B{"Address known and verified?"}
  B -->|"No"| X["Neutral message"]
  B -->|"Yes"| C["Search user in this company only"]
  C --> D{"Password correct?"}
  D -->|"No"| X
  D -->|"Yes"| E{"Privileged role?"}
  E -->|"Yes"| F["Second factor"]
  E -->|"No"| G["Token for this company"]
  F --> G''')
D['st_tenant'] = ('Tenant lifecycle', '''stateDiagram-v2
  provisioning --> trial
  provisioning --> active
  trial --> active
  trial --> suspended
  active --> past_due
  past_due --> active
  past_due --> restricted
  restricted --> active
  restricted --> suspended
  suspended --> active
  suspended --> closed
  active --> closing
  closing --> active
  closing --> closed
  closed --> erased''')
D['st_inv'] = ('Platform invoice lifecycle', '''stateDiagram-v2
  draft --> issued
  draft --> voided
  issued --> partially_paid
  issued --> paid
  issued --> overdue
  partially_paid --> paid
  partially_paid --> overdue
  overdue --> paid
  issued --> voided''')
D['st_grant'] = ('Support access lifecycle', '''stateDiagram-v2
  requested --> approved
  requested --> rejected
  requested --> expired
  approved --> active
  approved --> expired
  active --> ended
  active --> revoked
  active --> expired''')
