---
name: MongoDB Analytics
description: Invoke when querying MongoDB collections
tools: find, aggregate, count, listCollections (MCP mongodb tools)
---

# MongoDB Analytics Skill

## Tools
- `listCollections` — `{}` — lists all collection names
- `find` — `{"collection": "...", "filter": {...}, "projection": {...}, "limit": N}`
- `aggregate` — `{"collection": "...", "pipeline": [...]}`
- `count` — `{"collection": "...", "filter": {...}}`

Always call `listCollections` first if you are unsure of collection names.

## Common aggregation patterns

### Group and average
```json
{
  "collection": "<name>",
  "pipeline": [
    {"$group": {"_id": "$<field>", "avg_value": {"$avg": "$<numeric_field>"}, "count": {"$sum": 1}}},
    {"$sort": {"avg_value": -1}},
    {"$limit": 20}
  ]
}
```

### Filter then group
```json
{
  "collection": "<name>",
  "pipeline": [
    {"$match": {"<field>": "<value>"}},
    {"$group": {"_id": "$<group_field>", "total": {"$sum": "$<numeric_field>"}}}
  ]
}
```

### Unwind an array field
```json
{
  "collection": "<name>",
  "pipeline": [
    {"$unwind": "$<array_field>"},
    {"$group": {"_id": "$<array_field>", "count": {"$sum": 1}}},
    {"$sort": {"count": -1}}
  ]
}
```

## Rules
- IDs that reference PostgreSQL rows are integers — do not quote them in filters
- Use `$limit` at the end of pipelines to cap result size
- String matching: use `{"$regex": "pattern", "$options": "i"}` for case-insensitive
