---
name: Data Visualization
description: Invoke when the user requests a chart or when visualizing data would add clear value
---

# Data Visualization Skill

## When to produce a visualization
- User explicitly asks: "show me a chart", "plot", "visualize", "graph"
- Time-series data: always offer a line or area chart
- Rankings (top N): bar chart is almost always the right call
- Proportions / shares: pie or donut (max 7 slices — group the rest as "Other")
- Two numeric dimensions with many points: scatter
- Revenue + a rate on the same axes: composed (bar + line)

## Output format
Embed a fenced code block with language `visualization` in your response:

````
```visualization
{
  "type": "line",
  "title": "Monthly Revenue",
  "data": [{"month": "2024-01", "revenue": 42300}, ...],
  "xKey": "month",
  "yKey": "revenue",
  "yLabel": "Revenue (USD)"
}
```
````

The frontend renders this as an interactive Recharts chart with tooltips.

## Chart type reference

| type | required fields | notes |
|------|----------------|-------|
| `bar` | xKey, yKey | horizontal labels on X axis |
| `bar_stacked` | xKey, yKeys[] | multiple series stacked |
| `line` | xKey, yKey | smooth by default |
| `area` | xKey, yKey | filled area below line |
| `area_stacked` | xKey, yKeys[] | stacked filled areas |
| `pie` | nameKey, valueKey | max 7 slices |
| `donut` | nameKey, valueKey | same as pie |
| `scatter` | xKey, yKey | optional nameKey for hover label |
| `composed` | xKey, yKeys[], lineKeys[] | bars + lines on same axes |
| `radar` | nameKey, valueKey or yKeys[] | polygon per series |
| `funnel` | nameKey, valueKey | top-to-bottom stages |
| `treemap` | nameKey, valueKey | nested rectangles |

## Data preparation tips
- Sort data before passing (the chart renders in array order)
- Truncate long labels to ≤20 characters to avoid overflow
- For currency: pass raw numbers (the chart formats on hover)
- For dates: use ISO string `"2024-01"` or `"2024-01-15"` — displayed as-is on axis
