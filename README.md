<img width="1366" height="768" alt="Screenshot 2026-12-26 143030" src="https://github.com/user-attachments/assets/224093da-b6f8-47f4-9770-1f60ca0358d0" />
<img width="1366" height="768" alt="Screenshot 2026-12-26 143017" src="https://github.com/user-attachments/assets/a5d0ccbc-8472-43ba-9f4b-d3e5dd5a92cd" />
<img width="1366" height="768" alt="Screenshot 2026-12-26 143003" src="https://github.com/user-attachments/assets/96f811fe-98cf-4d84-8dda-12dd1f0e51b6" />
<img width="1366" height="768" alt="Screenshot 2026-12-26 142920" src="https://github.com/user-attachments/assets/0bdab788-2244-441c-b84c-c6486f04a7ca" />
<img width="1366" height="768" alt="Screenshot 2026-12-26 142907" src="https://github.com/user-attachments/assets/c659ad5f-fad9-4e76-88f0-fb30d2ede100" />
<img width="1366" height="768" alt="Screenshot 2026-12-26 142848" src="https://github.com/user-attachments/assets/2bd2c4cf-8834-4fb7-9e8d-38ca7911a954" />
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
v1.2:both options to go offline or online using streamlit use wep_app.py as a hoster and neon data base
