# Noble Embroidery — Production, Thread & Inventory Suite

A desktop management application built with Python and Tkinter for multi-head embroidery factories to track live machine orders, `.dst` / `.dst.zip` stitch counts, thread cone consumption, party cloth inventory, and daily operator performance.

## Key Features

- **Multi-Machine Floor Control:**
  - Supports `.dst` and `.dst.zip` embroidery files with automatic design name and stitch extraction.
  - Calculates repeats automatically based on unit type (**Yards/Gaz** divided by machine yardage size, or **Pieces/Suits** divided by machine heads, including exact decimal repeats).
  - Estimates thread cone requirements and machine run time per order.
  - Automatically deducts issued thread cones and party raw cloth lots when a job starts.
- **Daily Work Log:**
  - Logs daily operator production and automatically subtracts completed quantities and repeats from active machine jobs.
  - Automatically transfers completed work into **Ready-to-Deliver Stock**.
- **Thread & Cloth Inventory:**
  - Tracks thread cone stock by shade code, color, brand, and cone type, including usable cone returns.
  - Separates **Party Raw Cloth Stock** from **Embroidered Ready Stock** with partial or full delivery dispatch.
- **Operator Day-by-Day & Monthly Reports:**
  - Aggregates daily and monthly stitches, repeats, and quantities per operator.
- **Factory Settings:**
  - Add, edit, or delete machines (name, head count, and yard size) and customize dropdown options.

## Project Structure

```text
Nobel_Trades/
├── main.py          # Main Tkinter desktop GUI and business logic
├── config_db.py     # SQLite database initialization, .DST parser, and JSON config handler
├── logo.png         # Window title-bar and taskbar icon
├── logo.ico         # Windows executable icon
└── README.md        # Project documentation
