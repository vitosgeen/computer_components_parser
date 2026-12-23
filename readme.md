# Computer Components Parser

This project is designed to parse and extract information about computer components from various data sources. It can be used to automate the collection, normalization, and analysis of hardware specifications such as CPUs, GPUs, motherboards, and more. The parser is useful for building databases, comparison tools, or inventory systems related to computer hardware.

## Features

- Parses structured and unstructured data about computer components
- Supports multiple component types (CPU, GPU, RAM, etc.)
- Outputs normalized and easy-to-use data formats
- Easily extensible for new data sources or component types

## Use Cases

- Building hardware comparison websites
- Automating inventory management for computer parts
- Data analysis and reporting on hardware trends

## Getting Started

1. Clone the repository.
2. Install dependencies.
3. Run the parser on your data sources.

## Collecting and syncing

```
make run ARGS=msi       # collect MSI into msi.db
make sync ARGS=msi      # bring msi.db into database.db, the database the API serves
make sync               # the same for every manufacturer that has a file
```

- Every manufacturer is collected into its own file, so different manufacturers can be collected
  at the same time, each in its own terminal. Two or three at once is a sensible limit: each one runs Chrome.
- A new file starts with what `database.db` already has for that manufacturer.
- A sync is one transaction. Motherboards are matched by manufacturer and link and keep their `id` in
  `database.db`. Rows that are gone from the manufacturer's file are removed, but a list that is
  empty in the file never erases a stored one, and motherboards are never deleted.

### Graphics cards

```
make run-videocards ARGS=asus               # collect into asus-graphics-cards.db
make run-videocards ARGS="asus --limit 5"   # a trial: five cards of each chip brand
```

`graphics_cards` has one row per card with the fields that matter for picking parts (length, slots, recommended
power supply, power connectors); `graphics_card_specs` keeps the whole spec page. ASUS, MSI and Gigabyte are
supported, each has its own file and they can be collected at the same time. The cards are not copied into
`database.db`; the API reads them from these files, as it does power supplies, cases and coolers.

### Power supplies

```
make run-powersupplies ARGS=asus               # collect into asus-power-supplies.db
make run-powersupplies ARGS="asus --limit 5"   # a trial: the first five
```

`power_supplies` has one row per power supply (power, form factor, length, 80 PLUS, how many connectors of each kind);
`power_supply_specs` keeps the whole spec page. An empty field means that the page does not state it. ASUS, MSI and
Gigabyte are supported and can be collected at the same time.

### Cases

```
make run-cases ARGS=asus               # collect into asus-cases.db
make run-cases ARGS="asus --limit 5"   # a trial: the first five
```

`cases` has one row per case (motherboards that fit, the longest graphics card and power supply, the highest CPU
cooler, radiators); `case_specs` keeps the whole spec page. Where a page gives several limits, the smallest one is
kept. ASUS, MSI and Gigabyte are supported and can be collected at the same time.

### CPU coolers

```
make run-coolers ARGS=asus               # collect into asus-coolers.db
make run-coolers ARGS="asus --limit 5"   # a trial: the first five (MSI: of liquid and of air coolers)
```

`coolers` has one row per cooler (liquid or air, sockets, size of the radiator, height of an air cooler, fans, noise);
`cooler_specs` keeps the whole spec page. Fans, thermal pastes and water blocks for custom loops are left out. ASUS,
MSI and Gigabyte are supported and can be collected at the same time.

After a change in `utils/*_specs.py`, `make recompute-parts` reads the fields of the collected graphics cards, power
supplies, cases and coolers again from their stored spec pages, without loading anything.

## API Documentation

When the API server is running, open `/docs` for interactive Swagger documentation.
The OpenAPI specification is available at `/openapi.json`. The `/motherboards`
endpoint requires a JWT access token, which can be obtained by posting valid
credentials to `/login`.

## Compatible parts (export)

Besides the motherboards, the database keeps every compatible part once, linked to the
motherboards it was validated on. Import these instead of parsing `motherboards_support`.

| Table | Endpoint | One row is |
|---|---|---|
| `motherboards` | `/motherboard-list` | a motherboard: socket, chipset, form factor, memory type, DIMM slots, max memory, image; `id` = `/motherboards` id |
| `cpus` | `/cpus` | a CPU model; `key` = brand + model (`INTEL\|13900K`, `AMD\|PRO 8700G`) |
| `memories` | `/memories` | a memory module or kit; `key` = vendor + part number + size |
| `storage_devices` | `/storage-devices` | an SSD / HDD / USB storage model; `key` = vendor + model |
| `motherboard_cpu` | `/motherboard-cpu` | CPU validated on a board, with stepping and BIOS |
| `motherboard_memory` | `/motherboard-memory` | memory validated on a board, with the speed it ran at and DIMM counts |
| `motherboard_storage_device` | `/motherboard-storage-device` | storage device validated on a board |
| `graphics_cards` | `/graphics-cards` | a graphics card; `link` is the key, there is no `id` |
| `power_supplies` | `/power-supplies` | a power supply, the same |
| `cases` | `/cases` | a case, the same |
| `coolers` | `/coolers` | a CPU cooler, the same |

- `mb_item_id` in the link tables is the motherboard `id` (`/motherboard-list`, same as `/motherboards`).
  `/motherboards` keeps returning the raw scraped data (overview, all techspec rows, support lists) for detail pages.
- `id` of a part stays the same between rebuilds (rows are matched by `key`), so it can be stored
  by the importer; `key` is the stable natural key if the database is ever recreated.
- All list endpoints take `limit` (max 1000) and `offset` and return `{data, total, limit, offset}`.
- `/cpus/{id}/compatible` shows the idea in one call: the CPU, its motherboards, and the memory and
  storage validated on those motherboards.

The tables are rebuilt by every `make sync`, or without crawling with `make build-entities`.

## License

MIT License