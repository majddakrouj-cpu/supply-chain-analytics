# Row-Level Security (RLS)

Regional sales managers should only see **their** region's customers, sales and targets.
Supplier, inventory and production pages stay company-wide (those tables are not
connected to `Region`).

Filter flow: `Region` → `Customer` → `Sales`, and `Region` → `Targets`.

## Option A – Static roles (simple, good for a demo)

*Modeling > Manage roles > New*, one role per region, filter on table `Region`:

```dax
// Role: Region - Germany West
[sales_region] = "Germany West"
```

## Option B – Dynamic RLS (one role for everyone, recommended)

Table `RegionAccess` (from `region_access.csv`) maps a user's e-mail to one or more regions.

*Modeling > Manage roles > New role* `Regional Manager`, filter on table `Region`:

```dax
[sales_region]
    IN CALCULATETABLE (
        VALUES ( RegionAccess[sales_region] ),
        RegionAccess[user_email] = USERPRINCIPALNAME ()
    )
```

Hide the `RegionAccess` table. It needs **no** relationship.

## Testing

*Modeling > View as* → tick **Other user** = `manager.west@elbtal-demo.de` and role
`Regional Manager`. Expected:

| User | Sees | 2025 Revenue |
|---|---|---:|
| manager.west@elbtal-demo.de | Germany West | € 31,850,473 |
| manager.export@elbtal-demo.de | Central + Western Europe | € 58,412,047 |
| head.sales@elbtal-demo.de | all 7 regions | € 206,194,064 |

After publishing, assign users to the role in the Power BI service
(*Dataset > Security*).
