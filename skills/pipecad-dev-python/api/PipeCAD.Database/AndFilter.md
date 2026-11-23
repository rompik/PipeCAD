---
title: PipeCAD.Database.AndFilter Class
namespace: PipeCAD.Database
kind: Class
---

# PipeCAD.Database.AndFilter Class

> Combines filters so that an element must satisfy each filter.

## Requirements

Namespace: PipeCAD.Database

Assembly: python/PipeCAD/Database.pyd

The examples assume the PipeCAD database API is imported:

```py
from PipeCAD.Database import *
```

## Properties


## Methods

### `AndFilter(filter1, filter2)`

Constructs a filter that combines two filters.

```py
filter1 = TypeFilter('SPEC')
filter2 = AttributeStringFilter('Purpose', 'PIPING')

combined_filter = AndFilter(filter1, filter2)
```

### `Add(filter)`

Adds the specified filter to this combined filter.

```py
filter1 = TypeFilter('SITE')
filter2 = AttributeStringFilter('Purpose', 'PIPING')

combined_filter = AndFilter()
combined_filter.Add(filter1)
combined_filter.Add(filter2)
```
